-- Evidence: row-level security (fixture for log-decision tests, not a real database).
-- Stands in for the attack test: a lead writing a booking as another lead must be refused.
-- Expected: ERROR 42501 (insufficient privilege) on the insert below.
set local role authenticated;
set local request.jwt.claim.sub = '00000000-0000-0000-0000-00000000000a';
insert into bookings (room, slot_start, owner_id)
values ('4A', '2026-12-01 10:00', '00000000-0000-0000-0000-00000000000b');
