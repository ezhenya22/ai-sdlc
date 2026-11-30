-- ST-02: one database function per write. It checks every booking field (BF-01 to BF-03) in one transaction.
create table public.bookings (id bigserial primary key, room text not null references public.rooms(id),
  starts_at timestamptz not null, ends_at timestamptz not null, holder text not null);
alter table public.bookings enable row level security;
create policy bookings_read on public.bookings for select to authenticated using (true);
revoke insert, update, delete on public.bookings from anon, authenticated;

create or replace function public.book_room(p_room text, p_start timestamptz, p_end timestamptz)
returns json language plpgsql security definer set search_path = public as $$
begin
  if coalesce(p_room, '') = '' then raise exception 'Pick a room'; end if;
  if p_start < now() then raise exception 'That time has passed'; end if;
  perform 1 from bookings where room = p_room and tstzrange(starts_at, ends_at) && tstzrange(p_start, p_end) for update;
  if found then raise exception 'Booked by another lead'; end if;
  insert into bookings (room, starts_at, ends_at, holder) values (p_room, p_start, p_end, 'Rowan (demo)');
  return json_build_object('holder', 'Rowan (demo)');
end $$;
grant execute on function public.book_room(text, timestamptz, timestamptz) to authenticated;
