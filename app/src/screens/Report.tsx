import { useEffect, useState } from 'react';
import { supabase } from '../lib/supabase';
import { useRoomSignal } from '../lib/live';
import type { Seat } from '../lib/session';
import { SeatLine } from './Room';

// ST-09: the org report (prototype #st09-report, #st09-live, #st09-end). Totals only, computed in the database by
// org_report for the org-leader seat (PM-12); this screen shows what it returns and re-reads on every room change.
type Measure = { shown: string; live: number; decisions?: number };
type Report = { m01: Measure; m02: Measure; m03: Measure; waiting: { count: number; live: number };
  by_status: Record<string, number>; by_status_live: Record<string, number>; seeded: boolean };

const STATUS_ROWS: [string, string][] = [['waiting', 'Waiting for manager'], ['cleared', 'Cleared to book'], ['declined', 'Declined'], ['booked', 'Booked'], ['cancelled', 'Cancelled']];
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
  const value = (id: string, title: string, v: string, sub: string, live: number) => (
    <div className="card" data-testid={id}>
      <p className="row-head"><strong>{title}</strong> <span className="tag" data-testid={`${id}-label`}>{label(live)}</span></p>
      <p className="big" data-testid={`${id}-value`}>{v}</p>
      <p className="hint" data-testid={`${id}-from`}>{sub}</p>
    </div>
  );
  return (
    <section aria-labelledby="h-report">
      <p><a href="#" onClick={(e) => { e.preventDefault(); onBack(); }}>‹ Org</a></p>
      <h2 id="h-report">Org report</h2>
      <SeatLine seat={seat} />
      {failed && <p className="msg bad" role="alert">The org report couldn't be loaded. Check your connection and try again.</p>}
      {r && <>
        {value('m01', 'M-01 · median time to decision', r.m01.decisions ? `${r.m01.shown} business days` : r.m01.shown,
          `Target: 1 business day or less · from ${r.m01.decisions ?? 0} decisions`, r.m01.live)}
        {value('m02', 'M-02 · Booked trips cleared first', r.m02.shown, 'Target: 100%', r.m02.live)}
        {value('m03', 'M-03 · Finished trips recorded', r.m03.shown, 'Target: 90%', r.m03.live)}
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
