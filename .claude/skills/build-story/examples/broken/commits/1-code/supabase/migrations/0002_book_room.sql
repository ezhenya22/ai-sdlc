-- Defects on purpose: guests may write the table (B05); book_room is created but the record names cancel_booking (B06).
create table public.bookings (id bigserial primary key, room text not null, starts_at timestamptz, ends_at timestamptz);
alter table public.bookings enable row level security;
grant select, insert, update on table public.bookings to authenticated;
create policy bookings_write on public.bookings for insert to authenticated with check (true);
create function public.book_room(p_room text) returns void language sql as $$ select 1 $$;
