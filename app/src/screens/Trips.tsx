import { useEffect, useState, type ReactNode } from 'react';
import type { Seat } from '../lib/session';
import { CLASSES, EVENT, fieldErrors, money, myTrips, orgTime, STATUS, submitTrip, tripWithHistory,
  type FieldErrors, type Flag, type Trip, type TripEvent, type TripInput } from '../lib/trips';
import { SeatLine } from './Room';

// ST-01 screens: My trips (prototype #st01-submitted), New trip (#st01-form, #st01-errors, #st01-toolong) and the trip
// with its history (#st01-trip). Every write goes through submit_trip; reads name this window's seat.

export function RuleLine({ seat }: { seat: Seat }) {
  const rule = seat.org_rule === 'notice_only' ? 'notice only' : 'approval required';
  return <p className="ruleline">Org rule: {rule} · SAMPLE: configurable, not Walmart policy</p>;
}

export function MyTrips({ seat, justSeated, onNew, onOpen }: { seat: Seat; justSeated: boolean; onNew: () => void; onOpen: (id: string) => void }) {
  const [trips, setTrips] = useState<Trip[] | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => { myTrips(seat.seat_id).then(setTrips, () => setFailed(true)); }, [seat.seat_id]);
  return (
    <section aria-labelledby="h-mine">
      <h2 id="h-mine">My trips</h2>
      <SeatLine seat={seat} />
      {justSeated && <p className="msg" role="status">You are {seat.persona}, Traveler.</p>}
      <RuleLine seat={seat} />
      <button className="btn" onClick={onNew}>New trip</button>
      {failed && <p className="msg bad" role="alert">Your trips couldn't be loaded. Check your connection and try again.</p>}
      {trips && trips.length === 0 && <p className="msg">No trips yet.</p>}
      {trips && trips.length > 0 && <>
        <p className="sec">My trips ({trips.length})</p>
        <ul className="list">
          {trips.map((t) => (
            <li key={t.id}>
              <a className="row" data-testid="trip-row" href={`#trip/${t.id}`} onClick={(e) => { e.preventDefault(); onOpen(t.id); }}>
                <span>{t.destination} · {t.start_date} to {t.end_date}</span><span className="tag">{STATUS[t.status]}</span>
              </a>
            </li>
          ))}
        </ul>
      </>}
    </section>
  );
}

const EMPTY: TripInput = { destination: '', start_date: '', end_date: '', business_reason: '', estimated_cost: null,
  travel_class: '', longest_segment_hours: null, cost_saving: null, gov_official: null };

function Err({ field, errors }: { field: keyof TripInput; errors: FieldErrors }) {
  return errors[field] ? <div className="err" role="alert" data-testid={`err-${field}`}>{errors[field]}</div> : null;
}

function Field({ id, label, children, help }: { id: string; label: string; children: ReactNode; help?: boolean }) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children}
      {help && <div className="help">Demo: don't enter real personal data</div>}
    </div>
  );
}

function YesNo({ name, legend, value, onChange, error }: { name: string; legend: string; value: boolean | null; onChange: (v: boolean) => void; error: ReactNode }) {
  return (
    <fieldset className="field">
      <legend>{legend}</legend>
      <label className="row"><input type="radio" name={name} checked={value === true} onChange={() => onChange(true)} /> Yes</label>
      <label className="row"><input type="radio" name={name} checked={value === false} onChange={() => onChange(false)} /> No</label>
      {error}
    </fieldset>
  );
}

const num = (v: string) => (v.trim() === '' ? null : Number(v));

export function NewTrip({ seat, onBack, onDone }: { seat: Seat; onBack: () => void; onDone: () => void }) {
  const [t, setT] = useState<TripInput>(EMPTY);
  const [errors, setErrors] = useState<FieldErrors>({});
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState('');
  const set = <K extends keyof TripInput>(k: K, v: TripInput[K]) => setT((x) => ({ ...x, [k]: v }));
  const business = t.travel_class === 'Business';

  const submit = async () => {
    const input = { ...t, ...(business ? {} : { longest_segment_hours: null, cost_saving: null }) };
    const mine = fieldErrors(input);
    setErrors(mine);
    setFailed('');
    if (Object.keys(mine).length) return;                       // nothing is sent while a field breaks a rule
    setBusy(true);
    try {
      const r = await submitTrip(seat.seat_id, input);
      if (r.ok) return onDone();
      setErrors(r.errors);                                      // the server's own words, if it disagrees with the form
    } catch (e) {
      // A seat the server refuses (its room closed, or the sign-in no longer holds it) can't succeed on a retry.
      const code = (e as Error).message;
      setFailed(code === 'seat_refused' || code === 'not_signed_in' ? "Your seat can't do this"
        : 'Your trip was not sent. Check your connection and submit again.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <section aria-labelledby="h-new">
      <p><a href="#" onClick={(e) => { e.preventDefault(); onBack(); }}>‹ My trips</a></p>
      <h2 id="h-new">New trip</h2>
      <SeatLine seat={seat} />
      <RuleLine seat={seat} />
      <form noValidate onSubmit={(e) => { e.preventDefault(); void submit(); }}>
        <Field id="f-dest" label="Destination" help>
          <input id="f-dest" value={t.destination ?? ''} onChange={(e) => set('destination', e.target.value)} />
          <Err field="destination" errors={errors} />
        </Field>
        <Field id="f-start" label="Start date">
          <input id="f-start" type="date" value={t.start_date ?? ''} onChange={(e) => set('start_date', e.target.value)} />
          <Err field="start_date" errors={errors} />
        </Field>
        <Field id="f-end" label="End date">
          <input id="f-end" type="date" value={t.end_date ?? ''} onChange={(e) => set('end_date', e.target.value)} />
          <Err field="end_date" errors={errors} />
        </Field>
        <Field id="f-reason" label="Business reason" help>
          <textarea id="f-reason" rows={3} value={t.business_reason ?? ''} onChange={(e) => set('business_reason', e.target.value)} />
          <Err field="business_reason" errors={errors} />
        </Field>
        <Field id="f-cost" label="Estimated cost, in US dollars">
          <input id="f-cost" type="number" inputMode="decimal" min="0" step="0.01" value={t.estimated_cost ?? ''}
            onChange={(e) => set('estimated_cost', num(e.target.value))} />
          <Err field="estimated_cost" errors={errors} />
        </Field>
        <Field id="f-class" label="Travel class">
          <select id="f-class" value={t.travel_class ?? ''} onChange={(e) => set('travel_class', e.target.value)}>
            <option value="">Choose a class</option>
            {CLASSES.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <Err field="travel_class" errors={errors} />
        </Field>
        {business && <>
          <Field id="f-seg" label="Longest flight segment, in hours">
            <input id="f-seg" type="number" inputMode="decimal" min="0" step="0.5" value={t.longest_segment_hours ?? ''}
              onChange={(e) => set('longest_segment_hours', num(e.target.value))} />
            <Err field="longest_segment_hours" errors={errors} />
          </Field>
          <YesNo name="f-saving" legend="Is there a cost saving?" value={t.cost_saving} onChange={(v) => set('cost_saving', v)}
            error={<Err field="cost_saving" errors={errors} />} />
        </>}
        <YesNo name="f-gov" legend="Travel or lodging for a non-US government official?" value={t.gov_official}
          onChange={(v) => set('gov_official', v)} error={<Err field="gov_official" errors={errors} />} />
        {failed && <p className="msg bad" role="alert">{failed}</p>}
        <button className="btn" type="submit" disabled={busy}>Submit request</button>
      </form>
    </section>
  );
}

/** The trip's policy flags, word for word as the server kept them (AC-04.1), or "No policy flags" (AC-04.2). */
export function Flags({ flags }: { flags: Flag[] }) {
  return (
    <>
      <p className="sec">Policy flags{flags.length ? ` (${flags.length})` : ''}</p>
      {flags.length === 0 && <p className="noflags" role="note">No policy flags</p>}
      {flags.map((f) => (
        <div className="flag" role="note" key={f.id} data-testid="flag">
          <b data-testid="flag-title">⚑ {f.title}</b>
          {f.lines.map((l, i) => <span className="ln" key={i} data-testid="flag-line">{l}</span>)}
          <q data-testid="flag-quote">{f.quote}</q>
          {(f.after ?? []).map((l, i) => <span className="ln" key={`a${i}`} data-testid="flag-after">{l}</span>)}
          <span className="src" data-testid="flag-source">{f.source}</span>
        </div>
      ))}
    </>
  );
}

export function TripView({ seat, id, onBack }: { seat: Seat; id: string; onBack: () => void }) {
  const [data, setData] = useState<{ trip: Trip; events: TripEvent[] } | null | undefined>(undefined);
  const [failed, setFailed] = useState(false);
  useEffect(() => { tripWithHistory(seat.seat_id, id).then(setData, () => setFailed(true)); }, [seat.seat_id, id]);
  const back = <p><a href="#" onClick={(e) => { e.preventDefault(); onBack(); }}>{seat.role === 'manager' ? '‹ Team trips' : '‹ My trips'}</a></p>;
  if (failed) return <section>{back}<p className="msg bad" role="alert">This trip couldn't be loaded. Check your connection and try again.</p></section>;
  if (data === undefined) return <section>{back}<p className="hint" role="status">Loading the trip…</p></section>;
  if (data === null) return <section>{back}<p className="msg bad" role="alert">You can't open this trip</p></section>;
  const { trip, events } = data;
  return (
    <section aria-labelledby="h-trip">
      {back}
      <h2 id="h-trip">{trip.destination} <span className="status">{STATUS[trip.status]}</span></h2>
      <SeatLine seat={seat} />
      <RuleLine seat={seat} />
      <div className="card">
        {seat.role === 'manager' && <div className="kv"><span>Traveler</span><span>{trip.traveler_persona}</span></div>}
        <div className="kv"><span>Destination</span><span>{trip.destination}</span></div>
        <div className="kv"><span>Dates</span><span>{trip.start_date} to {trip.end_date}</span></div>
        <div className="kv"><span>Business reason</span><span>{trip.business_reason}</span></div>
        <div className="kv"><span>Travel class</span><span>{trip.travel_class}{trip.travel_class === 'Business' && trip.longest_segment_hours != null ? ` · longest segment ${trip.longest_segment_hours} h` : ''}</span></div>
        {trip.travel_class === 'Business' && <div className="kv"><span>Cost saving stated</span><span>{trip.cost_saving ? 'Yes' : 'No'}</span></div>}
        <div className="kv"><span>Non-US government official</span><span>{trip.gov_official ? 'Yes' : 'No'}</span></div>
        <div className="kv"><span>Estimated cost, in US dollars</span><span>{money(trip.estimated_cost)}</span></div>
      </div>
      <Flags flags={trip.flags ?? []} />
      <p className="sec">History</p>
      <ol className="hist" data-testid="history">
        {events.map((e, i) => <li key={i}>{EVENT[e.kind] ?? e.kind} · {e.persona} · {orgTime(e.at)}</li>)}
      </ol>
    </section>
  );
}
