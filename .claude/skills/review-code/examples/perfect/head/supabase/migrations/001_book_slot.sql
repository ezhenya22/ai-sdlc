-- ST-01: one database function per write (ADR-001). Guests may not write the table directly.
create table bookings (
  id bigint generated always as identity primary key,
  room text not null,
  starts_at timestamptz not null,
  ends_at timestamptz not null,
  persona text not null,
  request_key uuid not null unique
);
alter table bookings enable row level security;
revoke insert, update, delete on bookings from anon, authenticated;

create or replace function book_slot(p_room text, p_start timestamptz, p_end timestamptz, p_key uuid)
returns bookings language plpgsql security definer as $$
declare b bookings;
begin
  if p_room is null or p_room = '' then raise exception 'Pick a room'; end if;
  if p_start < now() then raise exception 'That time has passed'; end if;
  if p_end <= p_start then raise exception 'End is before the start'; end if;
  insert into bookings (room, starts_at, ends_at, persona, request_key)
    values (p_room, p_start, p_end, auth.jwt() ->> 'persona', p_key)
    on conflict (request_key) do nothing
    returning * into b;
  return b;
end $$;
grant execute on function book_slot(text, timestamptz, timestamptz, uuid) to authenticated;
