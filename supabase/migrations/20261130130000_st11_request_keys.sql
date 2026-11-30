-- ST-11, review round 1 (J4): every action writes once per request key (ADR-009, PRD Reliability).
-- The same request sent twice, by a double tap, a retry after a lost reply or a reload before the reply was stored,
-- returns the first result and writes nothing new.

alter table public.rooms add column request_key uuid;
alter table public.seats add column request_key uuid;
create unique index rooms_request_key on public.rooms (opened_by, request_key) where request_key is not null;
create unique index seats_request_key on public.seats (user_id, request_key) where request_key is not null;

drop function public.open_room();
drop function public.take_seat(text, text);

create function public.open_room(p_request uuid) returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  uid uuid := auth.uid();
  r public.rooms;
  s public.seats;
begin
  if uid is null then raise exception 'not_signed_in' using errcode = 'P0001'; end if;
  if p_request is null then raise exception 'request_key_missing' using errcode = 'P0001'; end if;
  -- one request at a time per sign-in and key, so two copies of the same request can't both pass the check below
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
    exception when unique_violation then null;                                    -- 80 bits: never in practice
    end;
  end loop;
  perform public.seed_room(r.id);
  insert into public.seats (room_id, user_id, role, persona)
  values (r.id, uid, 'org_leader', public.free_persona(r.id)) returning * into s;
  return jsonb_build_object('code', r.code, 'seat_id', s.id, 'role', s.role, 'persona', s.persona, 'org_rule', r.org_rule);
end $$;
revoke all on function public.open_room(uuid) from public, anon;
grant execute on function public.open_room(uuid) to authenticated;

create function public.take_seat(p_code text, p_role text, p_request uuid) returns jsonb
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
  select * into r from public.rooms where code = upper(p_code) for update;
  if not found then raise exception 'room_closed' using errcode = 'P0001'; end if;
  select * into s from public.seats where user_id = uid and request_key = p_request;
  if found then
    return jsonb_build_object('code', r.code, 'seat_id', s.id, 'role', s.role, 'persona', s.persona);
  end if;
  name := public.free_persona(r.id);
  if name is null then raise exception 'room_full' using errcode = 'P0001'; end if;
  insert into public.seats (room_id, user_id, role, persona, request_key)
  values (r.id, uid, p_role, name, p_request) returning * into s;
  return jsonb_build_object('code', r.code, 'seat_id', s.id, 'role', s.role, 'persona', s.persona);
end $$;
revoke all on function public.take_seat(text, text, uuid) from public, anon;
grant execute on function public.take_seat(text, text, uuid) to authenticated;
