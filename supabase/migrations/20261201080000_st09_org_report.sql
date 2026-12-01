-- ST-09: see my org's numbers. M-01, M-02 and M-03 are computed in the database from the trips' history, exactly as the
-- PRD's "How each is computed" says; each measure is a pure function of a list of trips and their events, so every
-- worked example (WE-01 to WE-11) feeds the same function with its own data. org_report returns totals only, to the
-- org-leader seat only (PM-12), never a trip, a destination, a reason or a cost (AC-09.4).

-- Monday-to-Friday hours between two moments, in the org's time zone (a business day is 24 of them; no holidays).
create function public.business_hours(p_from timestamptz, p_to timestamptz, p_tz text) returns numeric
language sql immutable set search_path = public as $$
  select coalesce(sum(extract(epoch from (least(p_to, d_end) - greatest(p_from, d_start))) / 3600), 0)::numeric
    from (select d::date as day,
                 (d::date)::timestamp at time zone p_tz as d_start,
                 ((d::date) + 1)::timestamp at time zone p_tz as d_end
            from generate_series((p_from at time zone p_tz)::date, (p_to at time zone p_tz)::date, interval '1 day') d) days
   where extract(isodow from day) < 6 and least(p_to, d_end) > greatest(p_from, d_start);
$$;

-- M-01: every submission (first submit or resubmit) that received a decision; the wait runs from the submission to the
-- decision; the median of the unrounded waits, shown in business days to one decimal, half up.
-- p_trips: [{seeded?, events: [{kind, at}]}] in order.
create function public.m01_events(p_trips jsonb, p_tz text) returns jsonb
language plpgsql immutable set search_path = public as $$
declare
  trip jsonb; e jsonb; started timestamptz; waits numeric[] := '{}'; live int := 0; n int; med numeric;
begin
  for trip in select * from jsonb_array_elements(coalesce(p_trips, '[]'::jsonb)) loop
    started := null;
    for e in select * from jsonb_array_elements(coalesce(trip -> 'events', '[]'::jsonb)) loop
      if e ->> 'kind' in ('submitted', 'resubmitted') then
        started := (e ->> 'at')::timestamptz;
      elsif e ->> 'kind' in ('approved', 'declined') and started is not null then
        waits := waits || public.business_hours(started, (e ->> 'at')::timestamptz, p_tz);
        if coalesce((trip ->> 'seeded')::boolean, false) is false then live := live + 1; end if;
        started := null;
      end if;
    end loop;
  end loop;
  n := coalesce(array_length(waits, 1), 0);
  if n = 0 then return jsonb_build_object('value', null, 'shown', 'No wait to measure', 'decisions', 0, 'live', 0); end if;
  select case when n % 2 = 1 then w[(n + 1) / 2] else (w[n / 2] + w[n / 2 + 1]) / 2 end into med
    from (select array_agg(x order by x) w from unnest(waits) x) s;
  return jsonb_build_object('value', med / 24, 'shown', round(med / 24, 1)::text, 'decisions', n, 'live', live);
end $$;

-- M-02: Booked trips whose latest cleared date is on or before their latest booked date, over all Booked trips; a
-- cancelled trip is not counted. Whole percent, half up. p_trips: [{seeded?, events: [{kind, at, booked_date?}]}].
create function public.m02_events(p_trips jsonb, p_tz text) returns jsonb
language plpgsql immutable set search_path = public as $$
declare
  trip jsonb; e jsonb; cleared date; booked date; cancelled_after boolean; n int := 0; ok int := 0; live int := 0;
begin
  for trip in select * from jsonb_array_elements(coalesce(p_trips, '[]'::jsonb)) loop
    cleared := null; booked := null; cancelled_after := false;
    for e in select * from jsonb_array_elements(coalesce(trip -> 'events', '[]'::jsonb)) loop
      if e ->> 'kind' in ('approved', 'notice_sent') then cleared := ((e ->> 'at')::timestamptz at time zone p_tz)::date;
      elsif e ->> 'kind' = 'booked' then booked := (e ->> 'booked_date')::date; cancelled_after := false;
      elsif e ->> 'kind' = 'cancelled' then cancelled_after := true;
      end if;
    end loop;
    if booked is not null and not cancelled_after then
      n := n + 1;
      if cleared is not null and cleared <= booked then ok := ok + 1; end if;
      if coalesce((trip ->> 'seeded')::boolean, false) is false then live := live + 1; end if;
    end if;
  end loop;
  if n = 0 then return jsonb_build_object('shown', 'No booked trips yet', 'booked', 0, 'cleared_first', 0, 'live', 0); end if;
  return jsonb_build_object('shown', round(100.0 * ok / n)::text || '%', 'booked', n, 'cleared_first', ok, 'live', live);
end $$;

-- M-03: trips whose latest submission was cleared and whose start date has passed; the share Booked or Cancelled in the
-- app. A declined change is set aside first (a 'changed' answered by 'change_declined'). Whole percent, half up.
-- p_trips: [{seeded?, start_date, events: [{kind, at}]}].
create function public.m03_events(p_trips jsonb, p_today date, p_tz text) returns jsonb
language plpgsql immutable set search_path = public as $$
declare
  trip jsonb; evs jsonb; e jsonb; i int; kinds text[]; cleared boolean; recorded boolean; n int := 0; ok int := 0; live int := 0;
begin
  for trip in select * from jsonb_array_elements(coalesce(p_trips, '[]'::jsonb)) loop
    -- set aside each declined change (the change and the decline that answered it)
    select coalesce(array_agg(x ->> 'kind' order by ord), '{}') into kinds
      from jsonb_array_elements(coalesce(trip -> 'events', '[]'::jsonb)) with ordinality as t(x, ord);
    for i in reverse coalesce(array_length(kinds, 1), 0) .. 1 loop
      if kinds[i] = 'change_declined' then
        kinds := kinds[1:i - 1] || kinds[i + 1:];
        for j in reverse i - 1 .. 1 loop
          if kinds[j] = 'changed' then kinds := kinds[1:j - 1] || kinds[j + 1:]; exit; end if;
        end loop;
      end if;
    end loop;
    cleared := false; recorded := false;
    for i in 1 .. coalesce(array_length(kinds, 1), 0) loop
      if kinds[i] in ('submitted', 'resubmitted', 'changed') then cleared := false;
      elsif kinds[i] in ('approved', 'notice_sent') then cleared := true;
      elsif kinds[i] = 'declined' then cleared := false;
      elsif kinds[i] in ('booked', 'cancelled') then recorded := true;
      end if;
    end loop;
    if (cleared or recorded) and (trip ->> 'start_date')::date < p_today then
      n := n + 1;
      if recorded then ok := ok + 1; end if;
      if coalesce((trip ->> 'seeded')::boolean, false) is false then live := live + 1; end if;
    end if;
  end loop;
  if n = 0 then return jsonb_build_object('shown', 'No finished trips yet', 'finished', 0, 'recorded', 0, 'live', 0); end if;
  return jsonb_build_object('shown', round(100.0 * ok / n)::text || '%', 'finished', n, 'recorded', ok, 'live', live);
end $$;
revoke all on function public.business_hours(timestamptz, timestamptz, text) from public, anon, authenticated;
revoke all on function public.m01_events(jsonb, text) from public, anon, authenticated;
revoke all on function public.m02_events(jsonb, text) from public, anon, authenticated;
revoke all on function public.m03_events(jsonb, date, text) from public, anon, authenticated;

-- The room's trips as the measure functions read them: totals are computed here, nothing of a trip leaves.
create function public.room_trip_history(p_room uuid) returns jsonb
language sql stable security definer set search_path = public as $$
  select coalesce(jsonb_agg(jsonb_build_object(
           'seeded', t.seeded, 'start_date', t.start_date, 'status', t.status,
           'events', (select coalesce(jsonb_agg(jsonb_build_object('kind', e.kind, 'at', e.at, 'booked_date', e.details ->> 'booked_date')
                                                order by e.at, e.id), '[]'::jsonb)
                        from public.trip_events e where e.trip_id = t.id))), '[]'::jsonb)
    from public.trips t where t.room_id = p_room;
$$;
revoke all on function public.room_trip_history(uuid) from public, anon, authenticated;

create function public.org_report(p_seat uuid) returns jsonb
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
    'by_status', (select jsonb_build_object(
                    'waiting', count(*) filter (where status = 'waiting'), 'cleared', count(*) filter (where status = 'cleared'),
                    'declined', count(*) filter (where status = 'declined'), 'booked', count(*) filter (where status = 'booked'),
                    'cancelled', count(*) filter (where status = 'cancelled'))
                    from public.trips where room_id = r.id),
    'by_status_live', (select count(*) from public.trips where room_id = r.id and not seeded),
    'seeded', exists (select 1 from public.trips where room_id = r.id and seeded));
end $$;
revoke all on function public.org_report(uuid) from public, anon;
grant execute on function public.org_report(uuid) to authenticated;
