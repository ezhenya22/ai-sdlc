-- ST-11: open a room and invite others (ADR-002, ADR-007, ADR-008, ADR-009).
-- Reads go through row-level security. Every write is one database function; no table grants insert, update or
-- delete to anon or authenticated, and no policy allows one.

-- ── Tables ─────────────────────────────────────────────────────────────────────────────────────────────────────
create table public.rooms (
  id            uuid primary key default gen_random_uuid(),
  code          text not null unique check (code ~ '^[0-9A-HJKMNP-TV-Z]{16}$'),   -- ADR-007: 80 bits
  opened_at     timestamptz not null default now(),
  opened_by     uuid not null,                                                    -- the opener's sign-in
  org_rule      text not null default 'approval_required' check (org_rule in ('approval_required', 'notice_only')),
  org_time_zone text not null default 'America/Chicago'                           -- sample setting (PRD Terms)
);

create table public.seats (
  id        uuid primary key default gen_random_uuid(),
  room_id   uuid not null references public.rooms (id) on delete cascade,
  user_id   uuid not null,                                                        -- the guest's sign-in
  role      text not null check (role in ('traveler', 'manager', 'org_leader')),
  persona   text not null,
  taken_at  timestamptz not null default now(),
  unique (room_id, persona)
);
create unique index seats_one_org_leader on public.seats (room_id) where role = 'org_leader';
create index seats_user on public.seats (user_id);

-- Trips and their history. ST-11 writes only the seeded rows; ST-01 and later stories add their actions.
create table public.trips (
  id                    uuid primary key default gen_random_uuid(),
  room_id               uuid not null references public.rooms (id) on delete cascade,
  seat_id               uuid references public.seats (id) on delete set null,     -- null for a seeded trip
  traveler_persona      text not null,
  seeded                boolean not null default false,
  destination           text not null,
  start_date            date not null,
  end_date              date not null,
  business_reason       text not null,
  estimated_cost        numeric(12, 2) not null check (estimated_cost > 0),
  travel_class          text not null check (travel_class in ('Economy', 'Premium economy', 'Business')),
  longest_segment_hours numeric(5, 2),
  cost_saving           boolean,
  gov_official          boolean not null,
  status                text not null check (status in ('waiting', 'cleared', 'declined', 'booked', 'cancelled')),
  created_at            timestamptz not null default now()
);
create index trips_room on public.trips (room_id);

create table public.trip_events (
  id       bigint generated always as identity primary key,
  trip_id  uuid not null references public.trips (id) on delete cascade,
  room_id  uuid not null references public.rooms (id) on delete cascade,
  kind     text not null check (kind in ('submitted', 'resubmitted', 'approved', 'declined', 'notice_sent', 'booked', 'cancelled')),
  persona  text not null,
  at       timestamptz not null,
  reason   text,
  details  jsonb not null default '{}'::jsonb
);
create index trip_events_trip on public.trip_events (trip_id);

-- ── Who may read what: row-level security, no direct writes ───────────────────────────────────────────────────
alter table public.rooms enable row level security;
alter table public.seats enable row level security;
alter table public.trips enable row level security;
alter table public.trip_events enable row level security;
revoke insert, update, delete, truncate on public.rooms, public.seats, public.trips, public.trip_events from anon, authenticated;
revoke all on public.rooms, public.seats, public.trips, public.trip_events from anon;
grant select on public.rooms, public.seats to authenticated;

-- A sign-in holds up to 3 seats in a room (ADR-007), one per window. Membership is by sign-in.
create function public.my_room_ids() returns setof uuid
language sql stable security definer set search_path = public as $$
  select room_id from public.seats where user_id = auth.uid();
$$;
revoke all on function public.my_room_ids() from public, anon;
grant execute on function public.my_room_ids() to authenticated;

create policy rooms_read_own on public.rooms for select to authenticated
  using (id in (select public.my_room_ids()));
create policy seats_read_own on public.seats for select to authenticated
  using (user_id = auth.uid());
-- trips and trip_events: no read policy yet. Who may read a trip (PM rows) arrives with the stories that show trips.

-- ── Values ────────────────────────────────────────────────────────────────────────────────────────────────────
-- 24 invented persona names for guests (ADR-007: 24 seats a room). Seeded trips use other names, so a guest never
-- shares a name with the seeded history.
create function public.guest_personas() returns text[]
language sql immutable set search_path = public as $$
  select array['Avery','Jordan','Riley','Casey','Taylor','Morgan','Quinn','Rowan','Sam','Lee','Kai','Drew',
               'Jamie','Alex','Cameron','Dakota','Emery','Hayden','Jesse','Kendall','Logan','Parker','Reese','Sage'];
$$;

create function public.new_room_code() returns text
language plpgsql volatile set search_path = public as $$
declare
  alphabet constant text := '0123456789ABCDEFGHJKMNPQRSTVWXYZ';                   -- 32 letters, no I, L, O, U
  b bytea := extensions.gen_random_bytes(16);
  out text := '';
begin
  for i in 0..15 loop
    out := out || substr(alphabet, (get_byte(b, i) % 32) + 1, 1);                 -- 256 = 8 × 32: no bias
  end loop;
  return out;
end $$;
revoke all on function public.new_room_code() from public, anon, authenticated;

create function public.free_persona(p_room uuid) returns text
language sql volatile set search_path = public as $$
  select n || ' (demo)' from unnest(public.guest_personas()) as n
   where n || ' (demo)' not in (select persona from public.seats where room_id = p_room)
   order by random() limit 1;
$$;
revoke all on function public.free_persona(uuid) from public, anon, authenticated;

-- ── The seeded demo history (PRD Dependencies; G1 condition C1) ───────────────────────────────────────────────
-- Fixed calendar dates in the org's time zone (US Central), every request decided, every start date passed, every
-- row labeled seeded ("Demo data" on screen). The M-01, M-02 and M-03 values it gives are worked out by hand and
-- checked by someone other than the builder (DEP-12, ST-09), not here.
create function public.seed_room(p_room uuid) returns void
language plpgsql volatile set search_path = public as $$
declare
  t record;
  trip uuid;
  mgr constant text := 'Marlowe (demo)';
begin
  for t in select * from (values
    -- persona,          destination,  start,        end,          reason,                    cost,    class,      seg,  saving, gov,   status,     submitted,          decided,            decision,   booked_on,    reason_text
    ('Harper (demo)',    'Chicago',    '2026-10-19', '2026-10-21', 'Customer visit',          850.00,  'Economy',  null, null,   false, 'booked',   '2026-10-05 09:00', '2026-10-05 15:00', 'approved', '2026-10-06', null),
    ('Blake (demo)',     'Denver',     '2026-10-26', '2026-10-28', 'Training',                1100.00, 'Economy',  null, null,   false, 'booked',   '2026-10-06 10:00', '2026-10-07 10:00', 'approved', '2026-10-08', null),
    ('Ellis (demo)',     'Toronto',    '2026-11-02', '2026-11-04', 'Supplier review',         1350.00, 'Economy',  null, null,   false, 'booked',   '2026-10-09 15:00', '2026-10-12 15:00', 'approved', '2026-10-13', null),
    ('Remy (demo)',      'Atlanta',    '2026-10-27', '2026-10-28', 'Store opening',           700.00,  'Economy',  null, null,   false, 'declined', '2026-10-14 11:00', '2026-10-14 16:00', 'declined', null,         'Combine it with the November visit'),
    ('Harper (demo)',    'Dallas',     '2026-10-28', '2026-10-29', 'Customer visit',          640.00,  'Economy',  null, null,   false, 'booked',   '2026-10-15 09:00', '2026-10-16 13:00', 'approved', '2026-10-15', null),
    ('Blake (demo)',     'Seattle',    '2026-11-09', '2026-11-11', 'Team planning',           980.00,  'Premium economy', null, null, false, 'cleared', '2026-10-19 08:00', '2026-10-20 17:00', 'approved', null, null),
    ('Ellis (demo)',     'London',     '2026-11-16', '2026-11-20', 'Supplier review',         4200.00, 'Business', 8.00, false,  false, 'booked',   '2026-10-20 13:00', '2026-10-22 09:00', 'approved', '2026-10-23', null),
    ('Remy (demo)',      'Phoenix',    '2026-11-12', '2026-11-13', 'Conference',              760.00,  'Economy',  null, null,   false, 'cancelled','2026-10-26 10:00', '2026-10-26 14:00', 'approved', null,         null),
    ('Harper (demo)',    'Boston',     '2026-11-18', '2026-11-19', 'Customer visit',          920.00,  'Economy',  null, null,   false, 'booked',   '2026-10-28 09:00', '2026-10-28 12:00', 'approved', '2026-10-29', null),
    ('Blake (demo)',     'New York',   '2026-11-23', '2026-11-24', 'Training',                1180.00, 'Economy',  null, null,   false, 'booked',   '2026-11-02 09:00', '2026-11-03 09:00', 'approved', '2026-11-04', null)
  ) as s(persona, destination, start_d, end_d, reason, cost, class, seg, saving, gov, status, submitted, decided, decision, booked_on, reason_text)
  loop
    insert into public.trips (room_id, traveler_persona, seeded, destination, start_date, end_date, business_reason,
                              estimated_cost, travel_class, longest_segment_hours, cost_saving, gov_official, status, created_at)
    values (p_room, t.persona, true, t.destination, t.start_d::date, t.end_d::date, t.reason, t.cost, t.class,
            t.seg, t.saving, t.gov, t.status, (t.submitted || ' America/Chicago')::timestamptz)
    returning id into trip;
    insert into public.trip_events (trip_id, room_id, kind, persona, at)
    values (trip, p_room, 'submitted', t.persona, (t.submitted || ' America/Chicago')::timestamptz);
    insert into public.trip_events (trip_id, room_id, kind, persona, at, reason)
    values (trip, p_room, t.decision, mgr, (t.decided || ' America/Chicago')::timestamptz, t.reason_text);
    if t.booked_on is not null then
      insert into public.trip_events (trip_id, room_id, kind, persona, at, details)
      values (trip, p_room, 'booked', t.persona, (t.booked_on || ' 12:00 America/Chicago')::timestamptz,
              jsonb_build_object('booked_date', t.booked_on, 'total', t.cost));
    end if;
    if t.status = 'cancelled' then
      insert into public.trip_events (trip_id, room_id, kind, persona, at, reason)
      values (trip, p_room, 'cancelled', t.persona, '2026-10-28 10:00 America/Chicago'::timestamptz, 'Conference moved online');
    end if;
  end loop;
end $$;
revoke all on function public.seed_room(uuid) from public, anon, authenticated;

-- ── Closing (NL-09: 30 days after it opened) ──────────────────────────────────────────────────────────────────
-- A room older than 30 days is deleted with everything in it (cascade), and the guests' anonymous sign-ins that held
-- a seat only there are deleted too (Supabase does not remove anonymous users on its own, ADR-002).
create function public.close_expired_rooms() returns integer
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
     and not exists (select 1 from public.seats s where s.user_id = u.id);
  return n;
end $$;
revoke all on function public.close_expired_rooms() from public, anon, authenticated;

-- The daily keep-alive (migration 1) now also closes rooms that reached 30 days.
create or replace function public.keepalive() returns timestamptz
language plpgsql security definer set search_path = public as $$
declare t timestamptz;
begin
  perform public.close_expired_rooms();
  update public.ops_heartbeat set last_ping = now(), pings = pings + 1 where id = 1 returning last_ping into t;
  return t;
end $$;
revoke all on function public.keepalive() from public, anon, authenticated;
grant execute on function public.keepalive() to anon;

-- ── Actions: one function each ────────────────────────────────────────────────────────────────────────────────
-- open_room: AC-11.1. A new room, its own seeded history, and the org-leader seat for the caller.
create function public.open_room() returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  uid uuid := auth.uid();
  r public.rooms;
  s public.seats;
begin
  if uid is null then raise exception 'not_signed_in' using errcode = 'P0001'; end if;
  loop
    begin
      insert into public.rooms (code, opened_by) values (public.new_room_code(), uid) returning * into r;
      exit;
    exception when unique_violation then null;                                    -- 80 bits: never in practice
    end;
  end loop;
  perform public.seed_room(r.id);
  insert into public.seats (room_id, user_id, role, persona)
  values (r.id, uid, 'org_leader', public.free_persona(r.id)) returning * into s;
  return jsonb_build_object('code', r.code, 'seat_id', s.id, 'role', s.role, 'persona', s.persona, 'org_rule', r.org_rule);
end $$;
revoke all on function public.open_room() from public, anon;
grant execute on function public.open_room() to authenticated;

-- room_status: AC-11.4. 'open', or 'closed' for a room that reached 30 days (deleted on the spot) or never existed.
create function public.room_status(p_code text) returns text
language plpgsql volatile security definer set search_path = public as $$
begin
  perform public.close_expired_rooms();
  return case when exists (select 1 from public.rooms where code = upper(p_code)) then 'open' else 'closed' end;
end $$;
revoke all on function public.room_status(text) from public, anon;
grant execute on function public.room_status(text) to authenticated;

-- take_seat: AC-11.3. A guest who joined by link takes a Traveler or Manager seat; the org-leader seat is never
-- offered (PM rows: it belongs to the opener). ST-10 adds the caps (24 a room, 3 a browser) and their messages.
create function public.take_seat(p_code text, p_role text) returns jsonb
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
  perform public.close_expired_rooms();
  select * into r from public.rooms where code = upper(p_code) for update;
  if not found then raise exception 'room_closed' using errcode = 'P0001'; end if;
  name := public.free_persona(r.id);
  if name is null then raise exception 'room_full' using errcode = 'P0001'; end if;
  insert into public.seats (room_id, user_id, role, persona) values (r.id, uid, p_role, name) returning * into s;
  return jsonb_build_object('code', r.code, 'seat_id', s.id, 'role', s.role, 'persona', s.persona);
end $$;
revoke all on function public.take_seat(text, text) from public, anon;
grant execute on function public.take_seat(text, text) to authenticated;
