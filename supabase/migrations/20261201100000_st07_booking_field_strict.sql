-- ST-07 carried review Check J5: booking_field_errors accepted Postgres date words ('-infinity', 'epoch', 'today' in
-- the session's UTC) as a booked date, and a non-text booking reference. A booked date is now taken only from a JSON
-- string shaped YYYY-MM-DD; a reference must be a JSON string. The messages are the pack's CF-01 / CF-02 words.
create or replace function public.booking_field_errors(p jsonb, p_today date) returns jsonb
language plpgsql immutable set search_path = public as $$
declare
  e jsonb := '{}'::jsonb;
  ref_ok boolean := jsonb_typeof(p -> 'reference') = 'string';
  ref text := case when ref_ok then public.trim_space(p ->> 'reference') else '' end;
  bd date; total numeric;
begin
  if ref_ok and char_length(p ->> 'reference') > 500 then e := e || '{"reference": "Use 500 characters or fewer"}';
  elsif ref = '' then e := e || '{"reference": "Add the booking reference"}';                                 -- CF-01
  end if;
  bd := null;
  if jsonb_typeof(p -> 'booked_date') = 'string' and (p ->> 'booked_date') ~ '^[0-9]{4,}-[0-9]{2}-[0-9]{2}$' then
    begin bd := (p ->> 'booked_date')::date; exception when others then bd := null; end;
  end if;
  if bd is null then e := e || '{"booked_date": "Add the booked date"}';                                       -- CF-02
  elsif bd > p_today then e := e || jsonb_build_object('booked_date', 'The booked date can''t be in the future'); -- CF-03
  end if;
  begin total := round((p ->> 'total')::numeric, 2); exception when others then total := null; end;
  if total is not null and (total = 'NaN'::numeric or total in ('Infinity'::numeric, '-Infinity'::numeric)) then total := null; end if;
  if total is null or total <= 0 then e := e || '{"total": "Enter a total above 0"}'; end if;                  -- CF-04
  return e;
end $$;
revoke all on function public.booking_field_errors(jsonb, date) from public, anon, authenticated;
