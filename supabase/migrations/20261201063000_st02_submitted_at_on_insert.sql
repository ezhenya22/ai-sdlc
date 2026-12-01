-- ST-02: a trip's first submission time is its own created_at. The column default (now()) gave the seeded history the
-- moment the room opened instead of each seeded trip's October or November submit time, which would move M-01 (ST-09)
-- and shuffled Team trips. Found by reading ST-02's Team trips screenshot before review.
create function public.trips_first_submission() returns trigger
language plpgsql set search_path = public as $$
begin
  NEW.submitted_at := NEW.created_at;
  return NEW;
end $$;
revoke all on function public.trips_first_submission() from public, anon, authenticated;
create trigger trips_first_submission before insert on public.trips
  for each row execute function public.trips_first_submission();
update public.trips set submitted_at = created_at
 where not exists (select 1 from public.trip_events e where e.trip_id = trips.id and e.kind = 'resubmitted');
