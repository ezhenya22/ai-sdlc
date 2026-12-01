-- ST-04: see policy flags with their source (ADR-006). The rules live in policy_rules (written by the generated
-- migration from policy/rules.yaml); compute_flags() decides which fire; submit_trip keeps them with the submission;
-- the screens only read them. Golden thread: this file and the trip screen are the "code" stop.

create table public.policy_rules (
  id text primary key check (id ~ '^PF-\d{2}$'),
  ord int not null,
  title text not null,
  shows boolean not null,
  lines jsonb not null default '[]'::jsonb,
  quote text not null,
  section text not null,
  source_url text,
  label text,
  threshold_hours numeric,
  threshold_days int,
  check (source_url is not null or label = 'SAMPLE: configurable, not Walmart policy')
);
alter table public.policy_rules enable row level security;
revoke all on public.policy_rules from anon, authenticated;

alter table public.trips add column flags jsonb not null default '[]'::jsonb;

-- Which rows of "Policy flags" fire for a trip's values, in the table's order, each as the trip shows it.
-- p_submitted is the date of the trip's latest submission in the org's time zone (PF-05).
create function public.compute_flags(p_class text, p_seg numeric, p_saving boolean, p_gov boolean,
                                     p_start date, p_submitted date) returns jsonb
language sql stable security definer set search_path = public as $$
  select coalesce(jsonb_agg(jsonb_build_object(
           'id', r.id, 'title', r.title, 'lines', r.lines, 'quote', r.quote,
           'source', 'Source: Guidelines, section "' || r.section || '"') order by r.ord), '[]'::jsonb)
    from public.policy_rules r
   where r.shows and case r.id
     when 'PF-01' then p_class = 'Business' and p_seg <= r.threshold_hours and p_saving is false
     when 'PF-02' then p_class = 'Business' and p_seg <= r.threshold_hours and p_saving is true
     when 'PF-04' then p_gov is true
     when 'PF-05' then p_start - p_submitted < r.threshold_days
     else false end;
$$;
revoke all on function public.compute_flags(text, numeric, boolean, boolean, date, date) from public, anon, authenticated;

-- A Manager seat reads every trip of its room and their history: "team" (PM rows; PM-13 for the seeded trips).
create policy trips_read_team on public.trips for select to authenticated
  using (exists (select 1 from public.seats s where s.id = public.acting_seat() and s.role = 'manager' and s.room_id = trips.room_id));
create policy trip_events_read_team on public.trip_events for select to authenticated
  using (exists (select 1 from public.seats s where s.id = public.acting_seat() and s.role = 'manager' and s.room_id = trip_events.room_id));

-- submit_trip, now with the flags (the line ST-01 marked): computed in the same transaction, kept on the trip and
-- in the "Submitted" history entry, so the screens show what the server decided and no seat can change it.
create or replace function public.submit_trip(p_seat uuid, p_request uuid, p_trip jsonb) returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  uid uuid := auth.uid();
  s public.seats;
  r public.rooms;
  t public.trips;
  errs jsonb;
  is_business boolean;
  today date;
  flags jsonb;
begin
  if uid is null then raise exception 'not_signed_in' using errcode = 'P0001'; end if;
  if p_request is null then raise exception 'request_key_missing' using errcode = 'P0001'; end if;
  perform public.close_expired_rooms();
  select * into s from public.seats where id = p_seat and user_id = uid and role = 'traveler';
  if not found then raise exception 'seat_refused' using errcode = 'P0001'; end if;
  perform pg_advisory_xact_lock(hashtextextended(p_seat::text || p_request::text, 0));
  select * into t from public.trips where seat_id = p_seat and request_key = p_request;
  if found then return jsonb_build_object('trip_id', t.id, 'status', t.status); end if;

  select * into r from public.rooms where id = s.room_id;
  today := (now() at time zone r.org_time_zone)::date;
  errs := public.trip_field_errors(coalesce(p_trip, '{}'::jsonb), today);
  if errs <> '{}'::jsonb then
    raise exception 'invalid_fields' using errcode = 'P0001', detail = errs::text;
  end if;

  is_business := p_trip ->> 'travel_class' = 'Business';
  flags := public.compute_flags(p_trip ->> 'travel_class',
                                case when is_business then round((p_trip ->> 'longest_segment_hours')::numeric, 2) end,
                                case when is_business then (p_trip ->> 'cost_saving')::boolean end,
                                (p_trip ->> 'gov_official')::boolean, (p_trip ->> 'start_date')::date, today);
  insert into public.trips (room_id, seat_id, traveler_persona, destination, start_date, end_date, business_reason,
                            estimated_cost, travel_class, longest_segment_hours, cost_saving, gov_official, status,
                            request_key, flags)
  values (r.id, s.id, s.persona, public.trim_space(p_trip ->> 'destination'), (p_trip ->> 'start_date')::date,
          (p_trip ->> 'end_date')::date, public.trim_space(p_trip ->> 'business_reason'),
          round((p_trip ->> 'estimated_cost')::numeric, 2), p_trip ->> 'travel_class',
          case when is_business then round((p_trip ->> 'longest_segment_hours')::numeric, 2) end,
          case when is_business then (p_trip ->> 'cost_saving')::boolean end,
          (p_trip ->> 'gov_official')::boolean,
          case when r.org_rule = 'notice_only' then 'cleared' else 'waiting' end, p_request, flags)
  returning * into t;
  insert into public.trip_events (trip_id, room_id, kind, persona, at, details)
  values (t.id, r.id, 'submitted', s.persona, now(), jsonb_build_object('flags', flags));
  if r.org_rule = 'notice_only' then
    insert into public.trip_events (trip_id, room_id, kind, persona, at) values (t.id, r.id, 'notice_sent', s.persona, now());
  end if;
  return jsonb_build_object('trip_id', t.id, 'status', t.status);
end $$;
revoke all on function public.submit_trip(uuid, uuid, jsonb) from public, anon;
grant execute on function public.submit_trip(uuid, uuid, jsonb) to authenticated;

-- The seeded history gets its flags too, computed the same way on each seeded trip's own submit date.
create or replace function public.flag_seeded(p_room uuid) returns void
language sql volatile security definer set search_path = public as $$
  update public.trips t set flags = public.compute_flags(t.travel_class, t.longest_segment_hours, t.cost_saving, t.gov_official,
                                                         t.start_date, (t.created_at at time zone 'America/Chicago')::date)
   where t.room_id = p_room and t.seeded;
$$;
revoke all on function public.flag_seeded(uuid) from public, anon, authenticated;

create or replace function public.open_room(p_request uuid) returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  uid uuid := auth.uid();
  r public.rooms;
  s public.seats;
begin
  if uid is null then raise exception 'not_signed_in' using errcode = 'P0001'; end if;
  if p_request is null then raise exception 'request_key_missing' using errcode = 'P0001'; end if;
  perform pg_advisory_xact_lock(hashtextextended(uid::text || p_request::text, 0));
  select * into r from public.rooms where opened_by = uid and request_key = p_request;
  if found then
    select * into s from public.seats where room_id = r.id and role = 'org_leader';
    return jsonb_build_object('code', r.code, 'seat_id', s.id, 'role', s.role, 'persona', s.persona, 'org_rule', r.org_rule);
  end if;
  loop
    begin
      insert into public.rooms (code, opened_by, request_key) values (public.new_room_code(), uid, p_request) returning * into r;
      exit;
    exception when unique_violation then null;
    end;
  end loop;
  perform public.seed_room(r.id);
  perform public.flag_seeded(r.id);
  insert into public.seats (room_id, user_id, role, persona)
  values (r.id, uid, 'org_leader', public.free_persona(r.id)) returning * into s;
  return jsonb_build_object('code', r.code, 'seat_id', s.id, 'role', s.role, 'persona', s.persona, 'org_rule', r.org_rule);
end $$;
revoke all on function public.open_room(uuid) from public, anon;
grant execute on function public.open_room(uuid) to authenticated;
