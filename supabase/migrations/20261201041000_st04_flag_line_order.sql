-- ST-04: a flag's lines can come after the guideline's exact words (PF-04: "This app flags it and does not decide it"
-- follows the quote, as the PRD row and the prototype order it). policy_rules gets after_lines; compute_flags emits it.
alter table public.policy_rules add column after_lines jsonb not null default '[]'::jsonb;

create or replace function public.compute_flags(p_class text, p_seg numeric, p_saving boolean, p_gov boolean,
                                                p_start date, p_submitted date) returns jsonb
language sql stable security definer set search_path = public as $$
  select coalesce(jsonb_agg(jsonb_build_object(
           'id', r.id, 'title', r.title, 'lines', r.lines, 'quote', r.quote, 'after', r.after_lines,
           'source', 'Source: Guidelines, section "' || r.section || '"') order by r.ord), '[]'::jsonb)
    from public.policy_rules r
   where r.shows and case r.id
     when 'PF-01' then p_class = 'Business' and p_seg <= r.threshold_hours and p_saving is false
     when 'PF-02' then p_class = 'Business' and p_seg <= r.threshold_hours and p_saving is true
     when 'PF-04' then p_gov is true
     when 'PF-05' then p_start - p_submitted < r.threshold_days
     else false end;
$$;
revoke all on function public.compute_flags(text, numeric, boolean, boolean, date, date) from public, anon, authenticated;
