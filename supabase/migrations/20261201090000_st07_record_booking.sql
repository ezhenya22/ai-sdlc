-- ST-07: record the agency's confirmation. record_booking is the one write (ADR-009): in one transaction it checks the
-- seat (the trip's own Traveler seat, held by this sign-in), the status ("Cleared to book" only, AC-07.4) and the
-- fields (CF-01 to CF-04, AC-07.2), writes once per request key, moves the trip to "Booked" and adds the "Booked"
-- history entry with the reference, the booked date, the total and whether it was booked before it was cleared
-- (AC-07.3; M-02 reads the booked date from this entry). demo_agency_reply returns a sample and writes nothing (AC-07.5).

-- The confirmation fields' errors, one message per field (CF-01 to CF-04; NL-16 for the reference).
create function public.booking_field_errors(p jsonb, p_today date) returns jsonb
language plpgsql immutable set search_path = public as $$
declare
  e jsonb := '{}'::jsonb;
  ref text := public.trim_space(coalesce(p ->> 'reference', ''));
  bd date; total numeric;
begin
  if char_length(coalesce(p ->> 'reference', '')) > 500 then e := e || '{"reference": "Use 500 characters or fewer"}';
  elsif ref = '' then e := e || '{"reference": "Add the booking reference"}';                                 -- CF-01
  end if;
  begin bd := (p ->> 'booked_date')::date; exception when others then bd := null; end;
  if bd is null then e := e || '{"booked_date": "Add the booked date"}';                                       -- CF-02
  elsif bd > p_today then e := e || jsonb_build_object('booked_date', 'The booked date can''t be in the future'); -- CF-03
  end if;
  begin total := round((p ->> 'total')::numeric, 2); exception when others then total := null; end;
  if total is not null and (total = 'NaN'::numeric or total in ('Infinity'::numeric, '-Infinity'::numeric)) then total := null; end if;
  if total is null or total <= 0 then e := e || '{"total": "Enter a total above 0"}'; end if;                  -- CF-04
  return e;
end $$;
revoke all on function public.booking_field_errors(jsonb, date) from public, anon, authenticated;

-- The date the trip was last cleared, in the org's time zone: its latest "Approved" or "Notice sent to manager".
create function public.cleared_date(p_trip uuid, p_tz text) returns date
language sql stable set search_path = public as $$
  select (at at time zone p_tz)::date from public.trip_events
   where trip_id = p_trip and kind in ('approved', 'notice_sent') order by at desc, id desc limit 1
$$;
revoke all on function public.cleared_date(uuid, text) from public, anon, authenticated;

create function public.record_booking(p_seat uuid, p_trip uuid, p_request uuid, p_values jsonb) returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  uid uuid := auth.uid();
  s public.seats; r public.rooms; t public.trips; prior public.trip_events;
  errs jsonb; bd date; cd date;
begin
  if uid is null then raise exception 'not_signed_in' using errcode = 'P0001'; end if;
  if p_request is null then raise exception 'request_key_missing' using errcode = 'P0001'; end if;
  perform public.close_expired_rooms();
  select * into s from public.seats where id = p_seat and user_id = uid and role = 'traveler';
  if not found then raise exception 'seat_refused' using errcode = 'P0001'; end if;
  select * into t from public.trips where id = p_trip and seat_id = s.id for update;          -- my own trip only
  if not found then raise exception 'seat_refused' using errcode = 'P0001'; end if;
  select * into prior from public.trip_events where trip_id = t.id and request_key = p_request;
  if found then return jsonb_build_object('trip_id', t.id, 'status', t.status); end if;        -- a retry: one record
  if t.status <> 'cleared' then
    raise exception 'not_cleared' using errcode = 'P0001', detail = jsonb_build_object('status', t.status)::text;   -- AC-07.4
  end if;
  select * into r from public.rooms where id = t.room_id;
  errs := public.booking_field_errors(coalesce(p_values, '{}'::jsonb), (now() at time zone r.org_time_zone)::date);
  if errs <> '{}'::jsonb then raise exception 'invalid_fields' using errcode = 'P0001', detail = errs::text; end if;
  bd := (p_values ->> 'booked_date')::date;
  cd := public.cleared_date(t.id, r.org_time_zone);
  update public.trips set status = 'booked' where id = t.id returning * into t;
  insert into public.trip_events (trip_id, room_id, kind, persona, at, reason, details, request_key)
  values (t.id, t.room_id, 'booked', s.persona, now(), null, jsonb_build_object(
            'reference', public.trim_space(p_values ->> 'reference'), 'booked_date', bd,
            'total', round((p_values ->> 'total')::numeric, 2), 'before_cleared', cd is not null and bd < cd), p_request);
  return jsonb_build_object('trip_id', t.id, 'status', t.status);
end $$;
revoke all on function public.record_booking(uuid, uuid, uuid, jsonb) from public, anon;
grant execute on function public.record_booking(uuid, uuid, uuid, jsonb) to authenticated;

-- AC-07.5: a sample confirmation for my own cleared trip, labeled; nothing is written.
create function public.demo_agency_reply(p_seat uuid, p_trip uuid) returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  uid uuid := auth.uid(); s public.seats; r public.rooms; t public.trips;
  alphabet text := 'ABCDEFGHJKMNPQRSTVWXYZ0123456789'; ref text := 'DEMO-';
begin
  if uid is null then raise exception 'not_signed_in' using errcode = 'P0001'; end if;
  select * into s from public.seats where id = p_seat and user_id = uid and role = 'traveler';
  if not found then raise exception 'seat_refused' using errcode = 'P0001'; end if;
  select * into t from public.trips where id = p_trip and seat_id = s.id;
  if not found then raise exception 'seat_refused' using errcode = 'P0001'; end if;
  if t.status <> 'cleared' then raise exception 'not_cleared' using errcode = 'P0001'; end if;
  select * into r from public.rooms where id = t.room_id;
  for i in 1..6 loop ref := ref || substr(alphabet, 1 + floor(random() * 32)::int, 1); end loop;
  return jsonb_build_object('label', 'Demo data: not a real booking', 'reference', ref,
                            'booked_date', (now() at time zone r.org_time_zone)::date, 'total', t.estimated_cost);
end $$;
revoke all on function public.demo_agency_reply(uuid, uuid) from public, anon;
grant execute on function public.demo_agency_reply(uuid, uuid) to authenticated;
