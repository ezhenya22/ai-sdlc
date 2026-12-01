# Run report · build-story · ST-07 built: record the agency's confirmation, merged on Ready 0 Fix

Stage 5 Build · 2026-12-01

## Yours to do

- [ ] Deploy word for the live project (migration 20261201090000 is on the test project only).

## Decisions

- **How Booked before it was cleared is decided** Recommendation: Server compares the booked date with the latest clearing date in the org's time zone, stored on the Booked entry; M-02 reads the same entry (To reverse: n/a)

## Produced

| Artifact | State |
|---|---|
| `supabase/migrations/20261201090000_st07_record_booking.sql` | applied to the test project |
| `Record the agency's confirmation form, demo agency reply, Booked history` | merged |

## Findings

- Self-check B02 caught the AC-07.2 row tests named at run time; unrolled to literal names.

## What I did NOT do

- Screen tests were written after the screen code (server tests first).
- Paste the agency's reply (ST-15) is out of the slice.
