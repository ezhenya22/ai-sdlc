-- ST-10: join from my own device. The seat caps of ADR-007, decided on the server:
--   NL-17: 24 seats a room (the org-leader seat and 23 Traveler or Manager seats);
--   NL-18: 3 seats a browser (one guest sign-in) in a room, one per window.
-- room_status also answers 'full', so the link shows "This room is full…" before anyone taps a seat (AC-10.7).

create or replace function public.room_status(p_code text) returns text
language plpgsql volatile security definer set search_path = public as $$
declare
  expiring boolean;
  rid uuid;
begin
  select opened_at <= now() - interval '30 days' into expiring from public.rooms where code = upper(p_code);
  perform public.close_expired_rooms();
  if expiring then return 'expired'; end if;
  select id into rid from public.rooms where code = upper(p_code);
  if rid is null then return 'closed'; end if;
  if (select count(*) from public.seats where room_id = rid) >= 24 then return 'full'; end if;
  return 'open';
end $$;
revoke all on function public.room_status(text) from public, anon;
grant execute on function public.room_status(text) to authenticated;

create or replace function public.take_seat(p_code text, p_role text, p_request uuid) returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  uid uuid := auth.uid();
  r public.rooms;
  s public.seats;
  name text;
begin
  if uid is null then raise exception 'not_signed_in' using errcode = 'P0001'; end if;
  if p_role is distinct from 'traveler' and p_role is distinct from 'manager' then
    raise exception 'seat_not_offered' using errcode = 'P0001';
  end if;
  if p_request is null then raise exception 'request_key_missing' using errcode = 'P0001'; end if;
  perform public.close_expired_rooms();
  select * into r from public.rooms where code = upper(p_code) for update;          -- one seat decision at a time
  if not found then raise exception 'room_closed' using errcode = 'P0001'; end if;
  select * into s from public.seats where user_id = uid and request_key = p_request;
  if found then
    return jsonb_build_object('code', r.code, 'seat_id', s.id, 'role', s.role, 'persona', s.persona);
  end if;
  if (select count(*) from public.seats where room_id = r.id) >= 24 then              -- NL-17
    raise exception 'room_full' using errcode = 'P0001';
  end if;
  if (select count(*) from public.seats where room_id = r.id and user_id = uid) >= 3 then   -- NL-18
    raise exception 'seat_limit' using errcode = 'P0001';
  end if;
  name := public.free_persona(r.id);
  if name is null then raise exception 'room_full' using errcode = 'P0001'; end if;
  insert into public.seats (room_id, user_id, role, persona, request_key)
  values (r.id, uid, p_role, name, p_request) returning * into s;
  return jsonb_build_object('code', r.code, 'seat_id', s.id, 'role', s.role, 'persona', s.persona);
end $$;
revoke all on function public.take_seat(text, text, uuid) from public, anon;
grant execute on function public.take_seat(text, text, uuid) to authenticated;
