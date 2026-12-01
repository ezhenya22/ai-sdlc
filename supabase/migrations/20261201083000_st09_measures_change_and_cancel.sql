-- ST-09, review round 1 (J5, J2). M-03 counts a trip only when its latest submission was cleared: a cancel or a booking
-- recorded while the latest submission waits (CC-01) or after a change put it back to waiting (CC-04) does not make it
-- finished. M-01 starts a new clock at a change to a cleared or booked trip (CC-02, CC-04: a new submission) and keeps
-- the clock running through a change while the trip waits. org_report labels each status with its own live count.

create or replace function public.m01_events(p_trips jsonb, p_tz text) returns jsonb
language plpgsql immutable set search_path = public as $$
declare
  trip jsonb; e jsonb; started timestamptz; waiting boolean; waits numeric[] := '{}'; live int := 0; n int; med numeric;
begin
  for trip in select * from jsonb_array_elements(coalesce(p_trips, '[]'::jsonb)) loop
    started := null; waiting := false;
    for e in select * from jsonb_array_elements(coalesce(trip -> 'events', '[]'::jsonb)) loop
      if e ->> 'kind' in ('submitted', 'resubmitted') then
        started := (e ->> 'at')::timestamptz; waiting := true;
      elsif e ->> 'kind' = 'changed' then
        if not waiting then started := (e ->> 'at')::timestamptz; waiting := true; end if;   -- a new submission
      elsif e ->> 'kind' in ('approved', 'declined') and started is not null then
        waits := waits || public.business_hours(started, (e ->> 'at')::timestamptz, p_tz);
        if coalesce((trip ->> 'seeded')::boolean, false) is false then live := live + 1; end if;
        started := null; waiting := false;
      elsif e ->> 'kind' in ('notice_sent', 'cancelled') then
        started := null; waiting := false;                                                     -- no decision to measure
      end if;
    end loop;
  end loop;
  n := coalesce(array_length(waits, 1), 0);
  if n = 0 then return jsonb_build_object('value', null, 'shown', 'No wait to measure', 'decisions', 0, 'live', 0); end if;
  select case when n % 2 = 1 then w[(n + 1) / 2] else (w[n / 2] + w[n / 2 + 1]) / 2 end into med
    from (select array_agg(x order by x) w from unnest(waits) x) s;
  return jsonb_build_object('value', med / 24, 'shown', round(med / 24, 1)::text, 'decisions', n, 'live', live);
end $$;

create or replace function public.m03_events(p_trips jsonb, p_today date, p_tz text) returns jsonb
language plpgsql immutable set search_path = public as $$
declare
  trip jsonb; i int; j int; kinds text[]; cleared boolean; recorded boolean; n int := 0; ok int := 0; live int := 0;
begin
  for trip in select * from jsonb_array_elements(coalesce(p_trips, '[]'::jsonb)) loop
    select coalesce(array_agg(x ->> 'kind' order by ord), '{}') into kinds
      from jsonb_array_elements(coalesce(trip -> 'events', '[]'::jsonb)) with ordinality as t(x, ord);
    for i in reverse coalesce(array_length(kinds, 1), 0) .. 1 loop                 -- set aside each declined change
      if kinds[i] = 'change_declined' then
        kinds := kinds[1:i - 1] || kinds[i + 1:];
        for j in reverse i - 1 .. 1 loop
          if kinds[j] = 'changed' then kinds := kinds[1:j - 1] || kinds[j + 1:]; exit; end if;
        end loop;
      end if;
    end loop;
    cleared := false; recorded := false;                                         -- the latest submission's outcome
    for i in 1 .. coalesce(array_length(kinds, 1), 0) loop
      if kinds[i] in ('submitted', 'resubmitted', 'changed') then cleared := false; recorded := false;
      elsif kinds[i] in ('approved', 'notice_sent') then cleared := true;
      elsif kinds[i] = 'declined' then cleared := false;
      elsif kinds[i] in ('booked', 'cancelled') then recorded := true;               -- recorded in the app, even before clearing (M-02 catches that)
      end if;
    end loop;
    if cleared and (trip ->> 'start_date')::date < p_today then
      n := n + 1;
      if recorded then ok := ok + 1; end if;
      if coalesce((trip ->> 'seeded')::boolean, false) is false then live := live + 1; end if;
    end if;
  end loop;
  if n = 0 then return jsonb_build_object('shown', 'No finished trips yet', 'finished', 0, 'recorded', 0, 'live', 0); end if;
  return jsonb_build_object('shown', round(100.0 * ok / n)::text || '%', 'finished', n, 'recorded', ok, 'live', live);
end $$;
revoke all on function public.m01_events(jsonb, text) from public, anon, authenticated;
revoke all on function public.m03_events(jsonb, date, text) from public, anon, authenticated;

create or replace function public.org_report(p_seat uuid) returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare
  uid uuid := auth.uid();
  s public.seats;
  r public.rooms;
  h jsonb;
begin
  if uid is null then raise exception 'not_signed_in' using errcode = 'P0001'; end if;
  select * into s from public.seats where id = p_seat and user_id = uid and role = 'org_leader';   -- PM-12
  if not found then raise exception 'seat_refused' using errcode = 'P0001'; end if;
  select * into r from public.rooms where id = s.room_id;
  h := public.room_trip_history(r.id);
  return jsonb_build_object(
    'm01', public.m01_events(h, r.org_time_zone),
    'm02', public.m02_events(h, r.org_time_zone),
    'm03', public.m03_events(h, (now() at time zone r.org_time_zone)::date, r.org_time_zone),
    'waiting', (select jsonb_build_object('count', count(*), 'live', count(*) filter (where not seeded))
                  from public.trips where room_id = r.id and status = 'waiting'),
    'by_status', (select jsonb_object_agg(st, (select count(*) from public.trips t where t.room_id = r.id and t.status = st))
                    from unnest(array['waiting', 'cleared', 'declined', 'booked', 'cancelled']) st),
    'by_status_live', (select jsonb_object_agg(st, (select count(*) from public.trips t where t.room_id = r.id and t.status = st and not t.seeded))
                         from unnest(array['waiting', 'cleared', 'declined', 'booked', 'cancelled']) st),
    'seeded', exists (select 1 from public.trips where room_id = r.id and seeded));
end $$;
revoke all on function public.org_report(uuid) from public, anon;
grant execute on function public.org_report(uuid) to authenticated;
