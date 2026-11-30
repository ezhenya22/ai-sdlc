-- ST-01: rooms are read through row-level security; no guest writes a table directly.
create table public.rooms (id text primary key, name text not null, held boolean not null default false);
alter table public.rooms enable row level security;
create policy rooms_read on public.rooms for select to authenticated using (true);
revoke insert, update, delete on public.rooms from anon, authenticated;
