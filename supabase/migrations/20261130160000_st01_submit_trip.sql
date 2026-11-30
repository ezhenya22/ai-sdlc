-- ST-01: request a trip. One database function writes it (ADR-009): submit_trip checks the seat, every rule of
-- "Request fields" (RF-01 to RF-12) and the free-text limit (NL-16), sets the status the org's rule gives it, and
-- records "Submitted" in the history, once per request key. Golden thread: ST-04 attaches the policy flags here
-- (compute_flags() inside this function, kept with the submission, ADR-006).

alter table public.trips add column request_key uuid;
create unique index trips_request_key on public.trips (seat_id, request_key) where request_key is not null;

-- Which seat a read speaks for. A sign-in can hold an org-leader, a Traveler and a Manager seat in different windows
-- (ADR-007), so a read names its window's seat in the `x-seat` request header; the seat counts only when this
-- sign-in holds it. No header, a malformed one or someone else's seat: no seat, and the policies below return nothing.
create function public.acting_seat() returns uuid
language plpgsql stable security definer set search_path = public as $$
declare
  raw text := current_setting('request.headers', true)::json ->> 'x-seat';
  sid uuid;
begin
  if raw is null or raw !~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$' then return null; end if;
  select id into sid from public.seats where id = raw::uuid and user_id = auth.uid();
  return sid;
end $$;
revoke all on function public.acting_seat() from public, anon;
grant execute on function public.acting_seat() to authenticated;

grant select on public.trips, public.trip_events to authenticated;
-- A Traveler seat reads the trips it submitted and their history (PM "own"). The team view (Manager) comes with the
-- stories that decide trips; the org leader reads no trip (PM-01, PM-12).
create policy trips_read_own on public.trips for select to authenticated
  using (seat_id is not null and seat_id = public.acting_seat());
create policy trip_events_read_own on public.trip_events for select to authenticated
  using (exists (select 1 from public.trips t where t.id = trip_id and t.seat_id is not null and t.seat_id = public.acting_seat()));

-- The rules of "Request fields", one message per field, in the PRD's own words. Returns {} when every field meets
-- its rules. `p_today` is today in the org's time zone (RF-03).
create function public.trip_field_errors(p jsonb, p_today date) returns jsonb
language plpgsql immutable set search_path = public as $$
declare
  e jsonb := '{}'::jsonb;
  dest text := nullif(btrim(coalesce(p ->> 'destination', '')), '');
  reason text := nullif(btrim(coalesce(p ->> 'business_reason', '')), '');
  sd date; ed date; cost numeric; seg numeric; cls text := p ->> 'travel_class';
begin
  begin sd := (p ->> 'start_date')::date; exception when others then sd := null; end;
  begin ed := (p ->> 'end_date')::date; exception when others then ed := null; end;
  begin cost := (p ->> 'estimated_cost')::numeric; exception when others then cost := null; end;
  begin seg := (p ->> 'longest_segment_hours')::numeric; exception when others then seg := null; end;

  -- NL-16: 500 characters, counted as Unicode characters (char_length), the same way as the app.
  if char_length(coalesce(p ->> 'destination', '')) > 500 then e := e || '{"destination": "Use 500 characters or fewer"}';
  elsif dest is null then e := e || '{"destination": "Needed to submit"}'; end if;                              -- RF-01
  if sd is null then e := e || '{"start_date": "Needed to submit"}';                                                -- RF-02
  elsif sd < p_today then e := e || '{"start_date": "Start date has passed"}'; end if;                             -- RF-03
  if ed is null then e := e || '{"end_date": "Needed to submit"}';                                                  -- RF-04
  elsif sd is not null and ed < sd then e := e || '{"end_date": "End date is before the start date"}'; end if;     -- RF-05
  if char_length(coalesce(p ->> 'business_reason', '')) > 500 then e := e || '{"business_reason": "Use 500 characters or fewer"}';
  elsif reason is null then e := e || '{"business_reason": "Add the business reason"}'; end if;                   -- RF-06
  if cost is null or cost <= 0 then e := e || '{"estimated_cost": "Enter a cost above 0"}'; end if;               -- RF-07
  if cls is null or cls not in ('Economy', 'Premium economy', 'Business') then
    e := e || '{"travel_class": "Needed to submit"}'; end if;                                                        -- RF-08
  if cls = 'Business' and (p ->> 'longest_segment_hours') is null then
    e := e || '{"longest_segment_hours": "Needed for Business class"}';                                             -- RF-09
  elsif (p ->> 'longest_segment_hours') is not null and (seg is null or seg <= 0) then
    e := e || '{"longest_segment_hours": "Enter hours above 0"}'; end if;                                           -- RF-10
  if cls = 'Business' and jsonb_typeof(p -> 'cost_saving') is distinct from 'boolean' then
    e := e || '{"cost_saving": "Needed for Business class"}'; end if;                                                -- RF-11
  if jsonb_typeof(p -> 'gov_official') is distinct from 'boolean' then
    e := e || '{"gov_official": "Needed to submit"}'; end if;                                                        -- RF-12
  return e;
end $$;
revoke all on function public.trip_field_errors(jsonb, date) from public, anon;
grant execute on function public.trip_field_errors(jsonb, date) to authenticated;

create function public.submit_trip(p_seat uuid, p_request uuid, p_trip jsonb) returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  uid uuid := auth.uid();
  s public.seats;
  r public.rooms;
  t public.trips;
  errs jsonb;
  is_business boolean;
begin
  if uid is null then raise exception 'not_signed_in' using errcode = 'P0001'; end if;
  if p_request is null then raise exception 'request_key_missing' using errcode = 'P0001'; end if;
  perform public.close_expired_rooms();
  -- PM-02: submit is the Traveler seat's own action, and only the sign-in that holds the seat may use it.
  select * into s from public.seats where id = p_seat and user_id = uid and role = 'traveler';
  if not found then raise exception 'seat_refused' using errcode = 'P0001'; end if;
  perform pg_advisory_xact_lock(hashtextextended(p_seat::text || p_request::text, 0));
  select * into t from public.trips where seat_id = p_seat and request_key = p_request;
  if found then return jsonb_build_object('trip_id', t.id, 'status', t.status); end if;   -- a retry: the first answer

  select * into r from public.rooms where id = s.room_id;
  errs := public.trip_field_errors(coalesce(p_trip, '{}'::jsonb), (now() at time zone r.org_time_zone)::date);
  if errs <> '{}'::jsonb then
    raise exception 'invalid_fields' using errcode = 'P0001', detail = errs::text;
  end if;

  is_business := p_trip ->> 'travel_class' = 'Business';
  insert into public.trips (room_id, seat_id, traveler_persona, destination, start_date, end_date, business_reason,
                            estimated_cost, travel_class, longest_segment_hours, cost_saving, gov_official, status, request_key)
  values (r.id, s.id, s.persona, btrim(p_trip ->> 'destination'), (p_trip ->> 'start_date')::date, (p_trip ->> 'end_date')::date,
          btrim(p_trip ->> 'business_reason'), (p_trip ->> 'estimated_cost')::numeric, p_trip ->> 'travel_class',
          case when is_business then (p_trip ->> 'longest_segment_hours')::numeric end,
          case when is_business then (p_trip ->> 'cost_saving')::boolean end,
          (p_trip ->> 'gov_official')::boolean,
          case when r.org_rule = 'notice_only' then 'cleared' else 'waiting' end, p_request)
  returning * into t;
  insert into public.trip_events (trip_id, room_id, kind, persona, at) values (t.id, r.id, 'submitted', s.persona, now());
  if r.org_rule = 'notice_only' then
    insert into public.trip_events (trip_id, room_id, kind, persona, at) values (t.id, r.id, 'notice_sent', s.persona, now());
  end if;
  -- ST-04 (golden thread): compute_flags(t) runs here and its flags are kept with this submission.
  return jsonb_build_object('trip_id', t.id, 'status', t.status);
end $$;
revoke all on function public.submit_trip(uuid, uuid, jsonb) from public, anon;
grant execute on function public.submit_trip(uuid, uuid, jsonb) to authenticated;
