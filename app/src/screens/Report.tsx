import { useEffect, useState } from 'react';
import { supabase } from '../lib/supabase';
import { useRoomSignal } from '../lib/live';
import type { Seat } from '../lib/session';
import { SeatLine } from './Room';

// ST-09: the org report (prototype #st09-report, #st09-live, #st09-end). Totals only, computed in the database by
// org_report for the org-leader seat (PM-12); this screen shows what it returns and re-reads on every room change.
type Measure = { shown: string; live: number; decisions?: number; booked?: number; cleared_first?: number; finished?: number; recorded?: number };
type Report = { m01: Measure; m02: Measure; m03: Measure; waiting: { count: number; live: number };
  by_status: Record<string, number>; by_status_live: Record<string, number>; seeded: boolean };

const STATUS_ROWS: [string, string][] = [['waiting', 'Waiting for manager'], ['cleared', 'Cleared to book'], ['declined', 'Declined'], ['booked', 'Booked'], ['cancelled', 'Cancelled']];
/** CR-04: each number carries a plain name and one line that says what it counts. The ids M-01 to M-03 are the
 *  requirements' names for them (PRD, "Goals and measures"); the screen names them once, under the three cards. */
const NAME = { m01: 'Time to a decision', m02: 'Cleared before booking', m03: 'Finished trips with an outcome' };
const WHAT = {
  m01: "The median wait from a request to the manager's decision: the middle one when all the waits are lined up.",
  m02: 'Booked trips that were cleared to book on or before the day they were booked.',
  m03: 'Cleared trips whose start date has passed and that ended here as Booked or Cancelled.',
};
/** Whether a measure meets its target (PRD: 1 business day or less · 100% · 90%); null when there is nothing to
 *  measure yet. Each one is judged on the number the card shows, so the verdict can't disagree with the number. */
function meets(id: 'm01' | 'm02' | 'm03', m: Measure): boolean | null {
  const n = parseFloat(m.shown);
  if (!Number.isFinite(n)) return null;                       // "No wait to measure", "No booked trips yet", ...
  return id === 'm01' ? n <= 1 : id === 'm02' ? n >= 100 : n >= 90;
}
/** "Demo data", or "Demo data + N live" once live requests are counted (AC-09.1, AC-09.2). */
const label = (live: number) => (live ? `Demo data + ${live} live` : 'Demo data');

export function OrgReport({ seat, onBack }: { seat: Seat; onBack: () => void }) {
  const [r, setR] = useState<Report | null>(null);
  const [failed, setFailed] = useState(false);
  const tick = useRoomSignal(seat.room_id);
  useEffect(() => {
    supabase().rpc('org_report', { p_seat: seat.seat_id }).then(({ data, error }) => {
      if (error) setFailed(true); else { setR(data as Report); setFailed(false); }
    });
  }, [seat.seat_id, tick]);
  const value = (id: 'm01' | 'm02' | 'm03', m: Measure, v: string, sub: string) => {
    const met = meets(id, m);
    return (
      <div className="card" data-testid={id}>
        <p className="row-head"><strong>{NAME[id]}</strong> <span className="tag" data-testid={`${id}-label`}>{label(m.live)}</span></p>
        <p className="big" data-testid={`${id}-value`}>{v}</p>
        <p className="hint what" data-testid={`${id}-what`}>{WHAT[id]}</p>
        <p className="hint target"><span data-testid={`${id}-from`}>{sub}</span>
          {met != null && <strong data-testid={`${id}-met`}>{met ? 'Meets the target' : 'Misses the target'}</strong>}</p>
      </div>
    );
  };
  return (
    <section aria-labelledby="h-report">
      <p><a href="#" onClick={(e) => { e.preventDefault(); onBack(); }}>‹ Org</a></p>
      <h2 id="h-report">Org report</h2>
      <SeatLine seat={seat} />
      {failed && <p className="msg bad" role="alert">The org report couldn't be loaded. Check your connection and try again.</p>}
      {r && <>
        {value('m01', r.m01, r.m01.decisions ? `${r.m01.shown} business days` : r.m01.shown,
          `Target: 1 business day or less · from ${r.m01.decisions ?? 0} decisions`)}
        {value('m02', r.m02, r.m02.shown, r.m02.booked ? `Target: 100% · ${r.m02.cleared_first} of ${r.m02.booked} booked trips` : 'Target: 100%')}
        {value('m03', r.m03, r.m03.shown, r.m03.finished ? `Target: 90% · ${r.m03.recorded} of ${r.m03.finished} finished trips` : 'Target: 90%')}
        <p className="hint" data-testid="targets-note">The three targets are the product owner's, set in the requirements as M-01, M-02 and M-03. They aren't Walmart figures.</p>
        <p className="card" data-testid="waiting">Requests waiting {r.waiting.count} · {label(r.waiting.live)}</p>
        <p className="sec">Trips by status</p>
        <ul className="list">
          {STATUS_ROWS.map(([k, name]) => (
            <li key={k} className="row" data-testid={`status-${k}`}>{name} {r.by_status[k] ?? 0} · {label(r.by_status_live[k] ?? 0)}</li>
          ))}
        </ul>
        <p className="hint">End of report. Totals only: the report names no trip, destination, business reason or cost, and no count opens a list of trips.</p>
      </>}
    </section>
  );
}
