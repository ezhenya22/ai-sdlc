-- ST-02: know whether I wait or can book. Live updates per ADR-011: a private "something changed in this room" signal
-- with no trip data, joinable only by a sign-in that holds a seat in the room; each window then re-reads through its
-- own seat. resubmit_trip starts a new submission of a declined trip (AC-02.4, AC-02.5).

-- The latest submission's time: the M-01 clock starts here (AC-02.4).
alter table public.trips add column submitted_at timestamptz not null default now();
update public.trips set submitted_at = created_at;

-- ── The room signal (ADR-011) ────────────────────────────────────────────────────────────────────────────────────
create function public.room_signal() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  perform realtime.send(jsonb_build_object('kind', TG_TABLE_NAME, 'at', now()), 'changed', 'room:' || NEW.room_id::text, true);
  return null;
end $$;
revoke all on function public.room_signal() from public, anon, authenticated;

create trigger trips_room_signal after insert or update on public.trips
  for each row execute function public.room_signal();
create trigger trip_events_room_signal after insert on public.trip_events
  for each row execute function public.room_signal();

-- Who may listen: a sign-in that holds a seat in the room the topic names. Nobody may send on these topics.
create policy room_signal_listen on realtime.messages for select to authenticated
  using (
    realtime.messages.extension = 'broadcast'
    and realtime.topic() ~ '^room:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
    and exists (select 1 from public.seats s
                 where s.user_id = auth.uid() and s.room_id = substring(realtime.topic() from 6)::uuid)
  );

-- ── Resubmit a declined trip (AC-02.4, AC-02.5): one database function, once per request key ───────────────────
create function public.resubmit_trip(p_seat uuid, p_trip uuid, p_request uuid, p_values jsonb) returns jsonb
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
  -- PM-02: resubmitting is the Traveler seat's own action, on its own trip, by the sign-in that holds the seat.
  select * into s from public.seats where id = p_seat and user_id = uid and role = 'traveler';
  if not found then raise exception 'seat_refused' using errcode = 'P0001'; end if;
  select * into t from public.trips where id = p_trip and seat_id = s.id for update;
  if not found then raise exception 'seat_refused' using errcode = 'P0001'; end if;
  if t.request_key = p_request then return jsonb_build_object('trip_id', t.id, 'status', t.status); end if;   -- a retry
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
