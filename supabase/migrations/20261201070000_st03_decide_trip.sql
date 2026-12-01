-- ST-03: decide a request. decide_trip is the one write for Approve and Decline (ADR-009): in one transaction it
-- checks the seat (a Manager seat in the trip's room, held by this sign-in), the trip's status, the version the screen
-- saw and the start date, writes once per request key, and keeps the flags shown at the decision (AC-04.3).

-- Every change to a trip moves its version; a screen sends the version it read (AC-03.7).
alter table public.trips add column version int not null default 1;
create function public.trips_next_version() returns trigger
language plpgsql set search_path = public as $$
begin
  NEW.version := OLD.version + 1;
  return NEW;
end $$;
revoke all on function public.trips_next_version() from public, anon, authenticated;
create trigger trips_next_version before update on public.trips
  for each row execute function public.trips_next_version();

-- A decision remembers its request key, so a retry returns the first answer.
alter table public.trip_events add column request_key uuid;
create unique index trip_events_request_key on public.trip_events (trip_id, request_key) where request_key is not null;

create function public.decide_trip(p_seat uuid, p_trip uuid, p_decision text, p_reason text, p_version int, p_request uuid)
returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  uid uuid := auth.uid();
  s public.seats;
  r public.rooms;
  t public.trips;
  last public.trip_events;
  why text := nullif(public.trim_space(coalesce(p_reason, '')), '');
begin
  if uid is null then raise exception 'not_signed_in' using errcode = 'P0001'; end if;
  if p_request is null then raise exception 'request_key_missing' using errcode = 'P0001'; end if;
  if p_decision is distinct from 'approve' and p_decision is distinct from 'decline' then
    raise exception 'unknown_decision' using errcode = 'P0001';
  end if;
  perform public.close_expired_rooms();
  -- PM: only a Manager seat decides, on a trip of its room, and only the sign-in that holds the seat uses it.
  select * into s from public.seats where id = p_seat and user_id = uid and role = 'manager';
  if not found then raise exception 'seat_refused' using errcode = 'P0001'; end if;
  select * into t from public.trips where id = p_trip and room_id = s.room_id for update;   -- first decision stands
  if not found then raise exception 'seat_refused' using errcode = 'P0001'; end if;

  select * into last from public.trip_events where trip_id = t.id and request_key = p_request;
  if found then return jsonb_build_object('trip_id', t.id, 'status', t.status); end if;      -- a retry: the first answer

  if t.status <> 'waiting' then
    select * into last from public.trip_events where trip_id = t.id and kind in ('approved', 'declined')
     order by at desc, id desc limit 1;
    if found and t.status in ('cleared', 'declined')
       and not exists (select 1 from public.trip_events e where e.trip_id = t.id and e.kind = 'resubmitted' and e.at > last.at) then
      raise exception 'already_decided' using errcode = 'P0001',
        detail = jsonb_build_object('decision', last.kind, 'persona', last.persona, 'at', last.at)::text;      -- AC-03.4
    end if;
    raise exception 'not_waiting' using errcode = 'P0001', detail = jsonb_build_object('status', t.status)::text;   -- AC-03.5
  end if;
  if p_version is distinct from t.version then                                                  -- AC-03.7
    raise exception 'trip_changed' using errcode = 'P0001', detail = jsonb_build_object(
      'status', t.status, 'destination', t.destination, 'start_date', t.start_date, 'end_date', t.end_date,
      'estimated_cost', t.estimated_cost, 'travel_class', t.travel_class, 'version', t.version)::text;
  end if;
  if why is not null and char_length(why) > 500 then raise exception 'reason_too_long' using errcode = 'P0001'; end if;   -- NL-16
  select * into r from public.rooms where id = t.room_id;
  if p_decision = 'decline' and why is null then raise exception 'reason_required' using errcode = 'P0001'; end if;  -- AC-03.3
  if p_decision = 'approve' and t.start_date < (now() at time zone r.org_time_zone)::date then                       -- AC-03.6
    raise exception 'start_passed' using errcode = 'P0001';
  end if;

  update public.trips set status = case when p_decision = 'approve' then 'cleared' else 'declined' end
   where id = t.id returning * into t;
  insert into public.trip_events (trip_id, room_id, kind, persona, at, reason, details, request_key)
  values (t.id, t.room_id, case when p_decision = 'approve' then 'approved' else 'declined' end, s.persona, now(), why,
          jsonb_build_object('flags', t.flags), p_request);                                    -- the flags shown (AC-04.3)
  return jsonb_build_object('trip_id', t.id, 'status', t.status);
end $$;
revoke all on function public.decide_trip(uuid, uuid, text, text, int, uuid) from public, anon;
grant execute on function public.decide_trip(uuid, uuid, text, text, int, uuid) to authenticated;

-- Carried from ST-02's review (J5): a resubmit's request key counts as a retry only while that resubmission still
-- stands. After another decline, the same key (a lost reply's key, kept in the window) starts a new submission.
create or replace function public.resubmit_trip(p_seat uuid, p_trip uuid, p_request uuid, p_values jsonb) returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  uid uuid := auth.uid();
  s public.seats;
  r public.rooms;
  t public.trips;
  errs jsonb;
  is_business boolean;
  today date;
  new_flags jsonb;
begin
  if uid is null then raise exception 'not_signed_in' using errcode = 'P0001'; end if;
  if p_request is null then raise exception 'request_key_missing' using errcode = 'P0001'; end if;
  perform public.close_expired_rooms();
  select * into s from public.seats where id = p_seat and user_id = uid and role = 'traveler';
  if not found then raise exception 'seat_refused' using errcode = 'P0001'; end if;
  select * into t from public.trips where id = p_trip and seat_id = s.id for update;
  if not found then raise exception 'seat_refused' using errcode = 'P0001'; end if;
  if t.request_key = p_request and t.status <> 'declined' then
    return jsonb_build_object('trip_id', t.id, 'status', t.status);                             -- a retry
  end if;
  if t.status <> 'declined' then raise exception 'not_declined' using errcode = 'P0001'; end if;

  select * into r from public.rooms where id = s.room_id;
  today := (now() at time zone r.org_time_zone)::date;
  errs := public.trip_field_errors(coalesce(p_values, '{}'::jsonb), today);
  if errs <> '{}'::jsonb then
    raise exception 'invalid_fields' using errcode = 'P0001', detail = errs::text;
  end if;

  is_business := p_values ->> 'travel_class' = 'Business';
  new_flags := public.compute_flags(p_values ->> 'travel_class',
                                    case when is_business then round((p_values ->> 'longest_segment_hours')::numeric, 2) end,
                                    case when is_business then (p_values ->> 'cost_saving')::boolean end,
                                    (p_values ->> 'gov_official')::boolean, (p_values ->> 'start_date')::date, today);
  update public.trips set
    destination = public.trim_space(p_values ->> 'destination'),
    start_date = (p_values ->> 'start_date')::date,
    end_date = (p_values ->> 'end_date')::date,
    business_reason = public.trim_space(p_values ->> 'business_reason'),
    estimated_cost = round((p_values ->> 'estimated_cost')::numeric, 2),
    travel_class = p_values ->> 'travel_class',
    longest_segment_hours = case when is_business then round((p_values ->> 'longest_segment_hours')::numeric, 2) end,
    cost_saving = case when is_business then (p_values ->> 'cost_saving')::boolean end,
    gov_official = (p_values ->> 'gov_official')::boolean,
    status = case when r.org_rule = 'notice_only' then 'cleared' else 'waiting' end,
    submitted_at = now(),
    flags = new_flags,
    request_key = p_request
  where id = t.id
  returning * into t;
  insert into public.trip_events (trip_id, room_id, kind, persona, at, details)
  values (t.id, r.id, 'resubmitted', s.persona, now(), jsonb_build_object('flags', new_flags));
  if r.org_rule = 'notice_only' then
    insert into public.trip_events (trip_id, room_id, kind, persona, at) values (t.id, r.id, 'notice_sent', s.persona, now());
  end if;
  return jsonb_build_object('trip_id', t.id, 'status', t.status);
end $$;
revoke all on function public.resubmit_trip(uuid, uuid, uuid, jsonb) from public, anon;
grant execute on function public.resubmit_trip(uuid, uuid, uuid, jsonb) to authenticated;
