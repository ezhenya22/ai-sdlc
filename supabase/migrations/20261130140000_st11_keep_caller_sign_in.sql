-- ST-11, review round 2 (J5): closing a room never deletes the sign-in of the guest whose call closed it, so a
-- returning opener who opens the closed link (or the app with no link) keeps the sign-in their new room belongs to.
-- The daily keepalive() runs with no sign-in, so it still removes every guest whose only seats were in closed rooms.
-- room_status also says when THIS call closed the room ('expired'), so the screen can say why (prototype #st11-closed);
-- a later visit reads 'closed', as for a room that never existed (prototype #st10-closed).

create or replace function public.close_expired_rooms() returns integer
language plpgsql volatile security definer set search_path = public as $$
declare
  n integer;
  users uuid[];
begin
  select coalesce(array_agg(distinct s.user_id), '{}') into users
    from public.seats s join public.rooms r on r.id = s.room_id
   where r.opened_at <= now() - interval '30 days';
  delete from public.rooms where opened_at <= now() - interval '30 days';
  get diagnostics n = row_count;
  delete from auth.users u
   where u.id = any(users) and u.is_anonymous
     and u.id is distinct from auth.uid()
     and not exists (select 1 from public.seats s where s.user_id = u.id);
  return n;
end $$;
revoke all on function public.close_expired_rooms() from public, anon, authenticated;

create or replace function public.room_status(p_code text) returns text
language plpgsql volatile security definer set search_path = public as $$
declare
  expiring boolean;
begin
  select opened_at <= now() - interval '30 days' into expiring from public.rooms where code = upper(p_code);
  perform public.close_expired_rooms();
  if expiring then return 'expired'; end if;
  return case when exists (select 1 from public.rooms where code = upper(p_code)) then 'open' else 'closed' end;
end $$;
revoke all on function public.room_status(text) from public, anon;
grant execute on function public.room_status(text) to authenticated;
