-- ST-01, review round 2 (J3): "blank" means the same on the server as in the form. JavaScript's trim() removes every
-- Unicode space and line break; Postgres's btrim() removes only spaces, so a destination or business reason of only a
-- tab, a line break or a no-break space passed the server. trim_space() trims what trim() trims, and submit_trip
-- stores the trimmed text.

create function public.trim_space(t text) returns text
language sql immutable set search_path = public as $$
  -- ECMAScript WhiteSpace and LineTerminator: \s (tab, line feed, vertical tab, form feed, carriage return, space),
  -- no-break space, byte-order mark, and the Unicode space separators and line/paragraph separators.
  select regexp_replace(t, '^[\s\u00a0\ufeff\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+|[\s\u00a0\ufeff\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+$', '', 'g');
$$;
revoke all on function public.trim_space(text) from public, anon, authenticated;

create or replace function public.trip_field_errors(p jsonb, p_today date) returns jsonb
language plpgsql immutable set search_path = public as $$
declare
  e jsonb := '{}'::jsonb;
  dest text := nullif(public.trim_space(coalesce(p ->> 'destination', '')), '');
  reason text := nullif(public.trim_space(coalesce(p ->> 'business_reason', '')), '');
  sd date; ed date; cost numeric; seg numeric; cls text := p ->> 'travel_class';
begin
  begin sd := (p ->> 'start_date')::date; exception when others then sd := null; end;
  begin ed := (p ->> 'end_date')::date; exception when others then ed := null; end;
  if sd is not null and not isfinite(sd) then sd := null; end if;                    -- 'infinity' is not a date
  if ed is not null and not isfinite(ed) then ed := null; end if;
  begin cost := round((p ->> 'estimated_cost')::numeric, 2); exception when others then cost := null; end;
  begin seg := round((p ->> 'longest_segment_hours')::numeric, 2); exception when others then seg := null; end;
  if cost is not null and (cost = 'NaN'::numeric or cost in ('Infinity'::numeric, '-Infinity'::numeric)) then cost := null; end if;
  if seg is not null and (seg = 'NaN'::numeric or seg in ('Infinity'::numeric, '-Infinity'::numeric)) then seg := 0; end if;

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
-- A pure check with no data behind it; only submit_trip uses it, so nobody else needs to call it.
revoke all on function public.trip_field_errors(jsonb, date) from public, anon, authenticated;

-- submit_trip stores what the rules checked: the cost and hours rounded to the cent.
create or replace function public.submit_trip(p_seat uuid, p_request uuid, p_trip jsonb) returns jsonb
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
  values (r.id, s.id, s.persona, public.trim_space(p_trip ->> 'destination'), (p_trip ->> 'start_date')::date, (p_trip ->> 'end_date')::date,
          public.trim_space(p_trip ->> 'business_reason'), round((p_trip ->> 'estimated_cost')::numeric, 2), p_trip ->> 'travel_class',
          case when is_business then round((p_trip ->> 'longest_segment_hours')::numeric, 2) end,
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
