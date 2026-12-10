import { useEffect, useRef, useState, type ReactNode } from 'react';
import type { Seat } from '../lib/session';
import { CLASSES, decideTrip, fieldErrors, money, myTrips, orgTime, resubmitTrip, STATUS, submitTrip, teamTrips, today, tripWithHistory,
  type FieldErrors, type Flag, type TeamTrip, type Trip, type TripEvent, type TripInput } from '../lib/trips';
import { useRoomSignal } from '../lib/live';
import { handoff, type Handoff } from '../lib/handoff';
import { bookingErrors, clearedDay, demoAgencyReply, lastBooking, recordBooking, type BookingErrors, type DemoReply } from '../lib/booking';
import { InstallOffer, SeatLine } from './Room';
import { historyLine } from '../lib/history';

// ST-01 screens: My trips (prototype #st01-submitted), New trip (#st01-form, #st01-errors, #st01-toolong) and the trip
// with its history (#st01-trip). Every write goes through submit_trip; reads name this window's seat.

export function RuleLine({ seat }: { seat: Seat }) {
  const rule = seat.org_rule === 'notice_only' ? 'notice only' : 'approval required';
  return <p className="ruleline">Org rule: {rule} · SAMPLE: configurable, not Walmart policy</p>;
}

export function MyTrips({ seat, justSeated, onNew, onOpen }: { seat: Seat; justSeated: boolean; onNew: () => void; onOpen: (id: string) => void }) {
  const [trips, setTrips] = useState<Trip[] | null>(null);
  const [failed, setFailed] = useState(false);
  const tick = useRoomSignal(seat.room_id);
  useEffect(() => { myTrips(seat.seat_id).then((x) => { setTrips(x); setFailed(false); }, () => setFailed(true)); }, [seat.seat_id, tick]);
  return (
    <section aria-labelledby="h-mine">
      <h2 id="h-mine">My trips</h2>
      <SeatLine seat={seat} />
      {justSeated && <p className="msg" role="status">You are {seat.persona}, Traveler.</p>}
      <RuleLine seat={seat} />
      <InstallOffer />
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

/** New trip (ST-01), or Revise a declined trip and submit it again (ST-02, prototype #st02-revise): the same form. */
export function NewTrip({ seat, onBack, onDone, revise }: { seat: Seat; onBack: () => void; onDone: () => void; revise?: Trip }) {
  const [t, setT] = useState<TripInput>(revise ? {
    destination: revise.destination, start_date: revise.start_date, end_date: revise.end_date, business_reason: revise.business_reason,
    estimated_cost: Number(revise.estimated_cost), travel_class: revise.travel_class,
    longest_segment_hours: revise.longest_segment_hours == null ? null : Number(revise.longest_segment_hours),
    cost_saving: revise.cost_saving, gov_official: revise.gov_official } : EMPTY);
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
      const r = revise ? await resubmitTrip(seat.seat_id, revise.id, input) : await submitTrip(seat.seat_id, input);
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
      <p><a href="#" onClick={(e) => { e.preventDefault(); onBack(); }}>{revise ? `‹ ${revise.destination}` : '‹ My trips'}</a></p>
      <h2 id="h-new">{revise ? <>Revise {revise.destination} <span className="status">{STATUS[revise.status]}</span></> : 'New trip'}</h2>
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
          {!business && <div className="help" data-testid="class-help">Business class adds two questions: the longest flight segment and whether there is a cost saving.</div>}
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
        <button className="btn" type="submit" disabled={busy}>{revise ? 'Submit again' : 'Submit request'}</button>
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

export function TripView({ seat, id, onBack, onRevise }: { seat: Seat; id: string; onBack: () => void; onRevise?: () => void }) {
  const [data, setData] = useState<{ trip: Trip; events: TripEvent[] } | null | undefined>(undefined);
  const [failed, setFailed] = useState(false);
  const [reread, setReread] = useState(0);
  const [recording, setRecording] = useState(false);
  const tick = useRoomSignal(seat.room_id);
  useEffect(() => { tripWithHistory(seat.seat_id, id).then((x) => { setData(x); setFailed(false); }, () => setFailed(true)); }, [seat.seat_id, id, tick, reread]);
  const back = <p><a href="#" onClick={(e) => { e.preventDefault(); onBack(); }}>{seat.role === 'manager' ? '‹ Team trips' : '‹ My trips'}</a></p>;
  if (failed) return <section>{back}<p className="msg bad" role="alert">This trip couldn't be loaded. Check your connection and try again.</p></section>;
  if (data === undefined) return <section>{back}<p className="hint" role="status">Loading the trip…</p></section>;
  if (data === null) return <NotYours seat={seat} onBack={onBack} />;
  const { trip, events } = data;
  const h = seat.role === 'traveler' ? handoff(trip, events) : null;   // PM-17: the traveler's own trip only (AC-06.5: null unless cleared or booked)
  if (recording && seat.role === 'traveler' && trip.status === 'cleared')
    return <RecordBooking seat={seat} trip={trip} h={h} clearedOn={clearedDay(events)} onBack={() => setRecording(false)} onDone={() => { setRecording(false); setReread((n) => n + 1); }} />;
  const booking = trip.status === 'booked' ? lastBooking(events) : null;   // AC-07.3: the latest booking, for its label
  const clearedOn = clearedDay(events);
  // The server writes before_cleared with every recorded booking; a seeded demo booking has none, so the same rule is
  // applied to its two dates (the org report counts it the same way).
  const bookedEarly = !!booking && (booking.before_cleared ?? (!!clearedOn && !!booking.booked_date && booking.booked_date < clearedOn));
  return (
    <section aria-labelledby="h-trip">
      {back}
      <h2 id="h-trip">{trip.destination} <span className="status">{STATUS[trip.status]}</span></h2>
      {trip.seeded && <p className="hint"><span className="tag">Demo data</span></p>}
      <SeatLine seat={seat} />
      <RuleLine seat={seat} />
      {seat.role === 'traveler' && trip.status === 'waiting' && <p className="msg">Waiting for your manager</p>}
      {seat.role === 'traveler' && trip.status === 'declined' && (() => {
        const d = [...events].reverse().find((e) => e.kind === 'declined');
        return d ? <p className="msg">Declined by {d.persona} · {orgTime(d.at)}{d.reason && <><br />Reason: {d.reason}</>}</p> : null;
      })()}
      {/* CR-04: a booked trip opens with its booking, and the early label gives its two dates and what it affects. */}
      {booking && <>
        <p className="sec">Booking</p>
        <div className="card" data-testid="booking">
          {booking.reference && <div className="kv"><span>Booking reference</span><span>{booking.reference}</span></div>}
          {booking.booked_date && <div className="kv"><span>Booked date</span><span>{booking.booked_date}</span></div>}
          {booking.total != null && <div className="kv"><span>Total</span><span>{money(Number(booking.total))}</span></div>}
        </div>
      </>}
      {bookedEarly && <div className="msg">
        <span data-testid="booked-early">Booked before it was cleared</span>
        <span className="ln" data-testid="booked-early-why">Booked date {booking!.booked_date}{clearedOn ? `, cleared ${clearedOn}` : ''}. This trip counts against "Cleared before booking" in the org report.</span>
      </div>}
      {/* CR-03: five short rows. The destination is the heading, the cost-saving answer rides on the class row, and the
          government-official row shows only when the answer is Yes (its flag, PF-04, shows then too). */}
      {h ? <HandOff h={h} /> : <><div className="card">
        {seat.role === 'manager' && <div className="kv"><span>Traveler</span><span>{trip.traveler_persona}</span></div>}
        <div className="kv"><span>Dates</span><span>{trip.start_date} to {trip.end_date}</span></div>
        <div className="kv"><span>Business reason</span><span>{trip.business_reason}</span></div>
        <div className="kv"><span>Travel class</span><span>{trip.travel_class}{trip.travel_class === 'Business' && trip.longest_segment_hours != null ? ` · longest segment ${trip.longest_segment_hours} h` : ''}{trip.travel_class === 'Business' ? (trip.cost_saving ? ' · cost saving stated' : ' · no cost saving') : ''}</span></div>
        <div className="kv"><span>Estimated cost</span><span>{money(trip.estimated_cost)}</span></div>
        {trip.gov_official && <div className="kv"><span>Non-US government official</span><span>Yes</span></div>}
      </div>
      <Flags flags={trip.flags ?? []} /></>}
      {seat.role === 'manager' && <Decide seat={seat} trip={trip} onDecided={() => setReread((n) => n + 1)} />}
      <p className="sec">History</p>
      <ol className="hist" data-testid="history">
        {events.map((e, i) => (
          <li key={i}>{historyLine(e)}
            {(e.kind === 'approved' || e.kind === 'declined') && (e.details?.flags?.length ?? 0) > 0 &&
              <span className="ln" data-testid="decision-flags"><br />Flags shown at the decision: {e.details!.flags!.map((f) => f.title).join(' · ')}</span>}
          </li>
        ))}
      </ol>
      {seat.role === 'traveler' && trip.status === 'cleared' && <button className="btn" onClick={() => setRecording(true)}>Record the agency's confirmation</button>}
      {seat.role === 'traveler' && trip.status === 'declined' && onRevise && <button className="btn" onClick={onRevise}>Revise and submit again</button>}
    </section>
  );
}

/** The hand-off summary (prototype #st06-handoff) and Copy summary (AC-06.3, AC-06.4). The copy is the summary's own
 *  text as the screen renders it, so the clipboard and the screen can't disagree. */
function HandOff({ h }: { h: Handoff }) {
  const box = useRef<HTMLDivElement>(null);
  const [copy, setCopy] = useState<'idle' | 'ok' | 'failed'>('idle');
  const [flash, setFlash] = useState(false);
  const timer = useRef<number | undefined>(undefined);
  const doCopy = async () => {
    try {
      setCopy('idle');                                    // empty the live region first, so every copy is announced again
      if (!navigator.clipboard?.writeText || !box.current) throw new Error('no clipboard');
      await navigator.clipboard.writeText(box.current.innerText);
      setCopy('ok');
      setFlash(true); window.clearTimeout(timer.current); timer.current = window.setTimeout(() => setFlash(false), 2000);   // CR-04: the button itself confirms, for 2 seconds
    } catch { setCopy('failed'); }
  };
  return (
    <>
      <div data-testid="handoff" ref={box}>
        <p className="sec">Hand-off summary</p>
        <div className="card">
          {h.rows.map(([k, v]) => <div className="kv" key={k} data-testid="handoff-row"><span>{k}</span><span>{v}</span></div>)}
        </div>
        <Flags flags={h.flags} />
        {h.lines.map((l) => <p className="msg" key={l}>{l}</p>)}
      </div>
      <button className="btn" onClick={doCopy}>{flash ? 'Copied ✓' : 'Copy summary'}</button>
      {/* CR-04: the confirmation sits under the button that was pressed, not above the summary. */}
      <p className={copy === 'ok' ? 'hint' : undefined} role="status" data-testid="copy-status">{copy === 'ok' ? 'Copied' : ''}</p>
      {copy === 'failed' && <p className="msg bad" role="alert">Couldn't copy. Select the text and copy it by hand.</p>}
    </>
  );
}

/** Record the agency's confirmation (prototype #st07-form, #st07-errors, #st07-demo): every save is record_booking. */
function RecordBooking({ seat, trip, h, clearedOn, onBack, onDone }: { seat: Seat; trip: Trip; h: Handoff | null; clearedOn: string | null; onBack: () => void; onDone: () => void }) {
  const [reference, setReference] = useState('');
  const [bookedDate, setBookedDate] = useState('');
  const [total, setTotal] = useState('');
  const [errors, setErrors] = useState<BookingErrors>({});
  const [demo, setDemo] = useState<DemoReply | null>(null);
  const [alert, setAlert] = useState('');
  const [busy, setBusy] = useState(false);
  const cleared = h?.rows.find(([k]) => k === 'Cleared')?.[1];
  const early = !!clearedOn && !!bookedDate && bookedDate < clearedOn;   // CR-04: a warning before the save, never a block
  const getDemo = async () => {
    try {
      const d = await demoAgencyReply(seat.seat_id, trip.id);
      setDemo(d); setReference(d.reference); setBookedDate(d.booked_date); setTotal(String(d.total)); setErrors({});
    } catch { setAlert("The demo reply couldn't be loaded. Type the confirmation instead."); }
  };
  const save = async (ev: React.FormEvent) => {
    ev.preventDefault();
    const b = { reference, booked_date: bookedDate, total: total.trim() === '' ? null : Number(total) };
    const e = bookingErrors(b);
    setErrors(e); setAlert('');
    if (Object.keys(e).length) return;
    setBusy(true);
    try {
      const r = await recordBooking(seat.seat_id, trip.id, b);
      if (r.ok) return onDone();
      if (Object.keys(r.errors).length) setErrors(r.errors);
      else setAlert(r.code === 'not_cleared' ? 'This trip is no longer "Cleared to book". Nothing was recorded.' : 'The confirmation could not be recorded. Try again.');
    } catch { setAlert('The confirmation could not be recorded. Check your connection and try again.'); }
    finally { setBusy(false); }
  };
  return (
    <section aria-labelledby="h-book">
      <p><a href="#" onClick={(e) => { e.preventDefault(); onBack(); }}>‹ Trip</a></p>
      <h2 id="h-book">{trip.destination} <span className="status">{STATUS[trip.status]}</span></h2>
      <SeatLine seat={seat} />
      <RuleLine seat={seat} />
      <div className="card">
        <div className="kv"><span>Destination</span><span>{trip.destination}</span></div>
        <div className="kv"><span>Dates</span><span>{trip.start_date} to {trip.end_date}</span></div>
        <div className="kv"><span>Estimated cost, in US dollars</span><span>{money(trip.estimated_cost)}</span></div>
        {cleared && <div className="kv"><span>Cleared</span><span>{cleared}</span></div>}
      </div>
      {h && <button type="button" className="btn secondary" onClick={onBack}>Hand-off summary</button>}
      <p className="sec">Agency confirmation</p>
      {/* CR-04: say where these three come from. The app records them; it never books (brief, Constraints). */}
      <p className="hint" data-testid="agency-note">The agency sends these three after it books your trip. This app doesn't book.</p>
      {alert && <p className="msg bad" role="alert">{alert}</p>}
      {demo ? (
        <div className="card" data-testid="demo-reply">
          <p className="tag">{demo.label}</p>
          <div className="kv"><span>Reference</span><span>{demo.reference}</span></div>
          <div className="kv"><span>Booked date</span><span>{demo.booked_date} (today)</span></div>
          <div className="kv"><span>Total, in US dollars</span><span>{money(demo.total)} (the estimated cost)</span></div>
        </div>
      ) : <button type="button" className="btn secondary" onClick={getDemo}>Get the demo agency reply</button>}
      <form onSubmit={save} noValidate>
        <Field id="b-ref" label="Booking reference" help>
          <input id="b-ref" value={reference} onChange={(e) => setReference(e.target.value)} aria-invalid={!!errors.reference} aria-describedby={errors.reference ? 'err-b-ref' : undefined} />
          {errors.reference && <span className="err" id="err-b-ref" data-testid="err-reference">{errors.reference}</span>}
        </Field>
        <Field id="b-date" label="Booked date">
          <input id="b-date" type="date" value={bookedDate} onChange={(e) => setBookedDate(e.target.value)} aria-invalid={!!errors.booked_date} aria-describedby={[errors.booked_date && 'err-b-date', early && 'warn-b-date'].filter(Boolean).join(' ') || undefined} />
          {errors.booked_date && <span className="err" id="err-b-date" data-testid="err-booked_date">{errors.booked_date}</span>}
          {/* CR-04: say it before the save, not after. A warning, never a block: record_booking decides (AC-07.3). */}
          <div className={early ? 'help warn' : undefined} role="status" id="warn-b-date" data-testid="early-warning">{early
            ? `This date is before the day the trip was cleared (${clearedOn}). You can still record it. The trip will then say "Booked before it was cleared".` : ''}</div>
        </Field>
        <Field id="b-total" label="Total, in US dollars">
          <input id="b-total" inputMode="decimal" value={total} onChange={(e) => setTotal(e.target.value)} aria-invalid={!!errors.total} aria-describedby={errors.total ? 'err-b-total' : undefined} />
          {errors.total && <span className="err" id="err-b-total" data-testid="err-total">{errors.total}</span>}
        </Field>
        <button className="btn" type="submit" disabled={busy}>Record the confirmation</button>
      </form>
    </section>
  );
}

/** A trip this seat may not open: another traveler's, a seeded one from a Traveler seat, or another room's (AC-20.2,
 *  prototype #st20-other-trip): the link's name, the refusal and the way home, and none of the trip. */
function NotYours({ seat, onBack }: { seat: Seat; onBack: () => void }) {
  return (
    <section aria-labelledby="h-notyours">
      <h2 id="h-notyours">Trip link</h2>
      <SeatLine seat={seat} />
      <p className="msg bad" role="alert">You can't open this trip</p>
      <button className="btn" onClick={onBack}>{seat.role === 'manager' ? 'Back to Team trips' : 'Back to My trips'}</button>
    </section>
  );
}

/** Revise a declined trip: loads it through the seat, then the same form (AC-02.4, AC-02.5). */
export function ReviseTrip({ seat, id, onBack, onDone }: { seat: Seat; id: string; onBack: () => void; onDone: () => void }) {
  const [trip, setTrip] = useState<Trip | null | undefined>(undefined);
  useEffect(() => { tripWithHistory(seat.seat_id, id).then((x) => setTrip(x?.trip ?? null), () => setTrip(null)); }, [seat.seat_id, id]);
  if (trip === undefined) return <p className="hint" role="status">Loading the trip…</p>;
  if (trip === null) return <NotYours seat={seat} onBack={onBack} />;
  return <NewTrip key={trip.id} seat={seat} revise={trip} onBack={onBack} onDone={onDone} />;
}

const teamLine = (t: TeamTrip) => teamText(t) + (t.seeded ? ' · Demo data' : '');   // AC-09.5
const teamText = (t: TeamTrip) => {
  const flags = t.flags?.length ? ` · ⚑ ${t.flags.length} flag${t.flags.length > 1 ? 's' : ''}` : '';
  if (t.notice_at) return `${t.traveler_persona} · ${t.destination} · Notice sent to manager · ${orgTime(t.notice_at)}`;
  if (t.status === 'declined' && t.decided?.kind === 'declined') return `${t.traveler_persona} · ${t.destination} · Declined by ${t.decided.persona}`;
  if (t.status === 'cleared' && t.decided?.kind === 'approved') return `${t.traveler_persona} · ${t.destination} · Approved by ${t.decided.persona} · ${orgTime(t.decided.at)}`;
  if (t.status === 'waiting') return `${t.traveler_persona} · ${t.destination} · ${t.start_date} · ${money(t.estimated_cost)}${flags}`;
  return `${t.traveler_persona} · ${t.destination}`;
};

/** A Manager seat's first screen (prototype #m-home): waiting trips on top, then notices, then decided trips, live;
 *  the seeded demo trips sit under them, folded until asked for (CR-03). */
export function TeamTrips({ seat, justSeated, onOpen }: { seat: Seat; justSeated: boolean; onOpen: (id: string) => void }) {
  const [trips, setTrips] = useState<TeamTrip[] | null>(null);
  const [failed, setFailed] = useState(false);
  const tick = useRoomSignal(seat.room_id);
  useEffect(() => { teamTrips(seat.seat_id).then((x) => { setTrips(x); setFailed(false); }, () => setFailed(true)); }, [seat.seat_id, tick]);
  const waiting = (trips ?? []).filter((t) => t.status === 'waiting');
  const notices = (trips ?? []).filter((t) => t.status !== 'waiting' && t.notice_at);
  const decided = (trips ?? []).filter((t) => t.status !== 'waiting' && !t.notice_at && !t.seeded);
  // CR-03 (owner, 2026-12-09): the seeded demo trips start folded, so a manager's own requests are not lost under them.
  const seeded = (trips ?? []).filter((t) => t.status !== 'waiting' && !t.notice_at && t.seeded);
  const [showSeeded, setShowSeeded] = useState(false);
  const list = (items: TeamTrip[], testid: string) => (
    <ul className="list" data-testid={testid}>
      {items.map((t) => (
        <li key={t.id}>
          <a className="row" data-testid="team-row" href={`#trip/${t.id}`} onClick={(e) => { e.preventDefault(); onOpen(t.id); }}>
            <span>{teamLine(t)}</span><span className="tag">{STATUS[t.status]}</span>
          </a>
        </li>
      ))}
    </ul>
  );
  return (
    <section aria-labelledby="h-team">
      <h2 id="h-team">Team trips</h2>
      <SeatLine seat={seat} />
      {justSeated && <p className="msg" role="status">You are {seat.persona}, Manager.</p>}
      <RuleLine seat={seat} />
      <InstallOffer />
      {failed && <p className="msg bad" role="alert">The team's trips couldn't be loaded. Check your connection and try again.</p>}
      {trips && <>
        <p className="sec">Waiting for manager ({waiting.length})</p>{list(waiting, 'waiting')}
        {waiting.length === 0 && <p className="hint" data-testid="none-waiting">No requests waiting. New requests appear here by themselves.</p>}
        {notices.length > 0 && <><p className="sec">Notices ({notices.length})</p>{list(notices, 'notices')}</>}
        {decided.length > 0 && <><p className="sec">Decided</p>{list(decided, 'decided')}</>}
        {seeded.length > 0 && <>
          <button type="button" className="btn secondary" aria-expanded={showSeeded} aria-controls="demo-history" onClick={() => setShowSeeded((v) => !v)}>
            {showSeeded ? 'Hide the demo history' : `Show the demo history (${seeded.length} trips)`}
          </button>
          <div id="demo-history">
            {showSeeded && <><p className="sec">Demo history ({seeded.length})</p>{list(seeded, 'seeded')}</>}
          </div>
        </>}
      </>}
    </section>
  );
}

/** Approve or Decline from a Manager seat (ST-03, prototype #st03-trip). The server decides every rule; this panel
 *  shows its answer in the PRD's words. A refusal's message stays on screen while the trip is read again. */
function Decide({ seat, trip, onDecided }: { seat: Seat; trip: Trip; onDecided: () => void }) {
  const [reason, setReason] = useState('');
  const [err, setErr] = useState('');
  const [alert, setAlert] = useState('');
  const [busy, setBusy] = useState(false);
  const passed = trip.status === 'waiting' && trip.start_date < today();
  const act = async (decision: 'approve' | 'decline') => {
    setErr(''); setAlert('');
    if (decision === 'approve' && passed) return;                  // aria-disabled: the server refuses it too (AC-03.6)
    if (decision === 'decline' && !reason.trim()) { setErr('Add a reason for declining'); return; }
    setBusy(true);
    try {
      const r = await decideTrip(seat.seat_id, trip, decision, reason);
      if (!r.ok) {
        const d = r.detail ?? {};
        if (r.code === 'reason_required') setErr('Add a reason for declining');
        else if (r.code === 'reason_too_long') setErr('Use 500 characters or fewer');
        else if (r.code === 'already_decided') setAlert(`Already decided · ${d.decision === 'declined' ? 'Declined' : 'Approved'} by ${d.persona} · ${orgTime(String(d.at))}`);
        else if (r.code === 'trip_changed' || r.code === 'not_waiting') setAlert('This trip changed. Review it again.');
        else if (r.code === 'start_passed') setAlert('Start date has passed');
        else if (r.code === 'seat_refused') setAlert("Your seat can't do this");
        else setAlert('The decision was not sent. Check your connection and try again.');
      } else {
        setReason('');
      }
      onDecided();                                                 // read the trip again: its status, history, values
    } catch {
      setAlert('The decision was not sent. Check your connection and try again.');
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      {alert && <p className="msg bad" role="alert">{alert}</p>}
      {trip.status === 'waiting' && <>
        {passed && !alert && <p className="msg bad" role="alert">Start date has passed</p>}
        <div className="field">
          <label htmlFor="d-reason">Reason (needed to decline, optional to approve)</label>
          <textarea id="d-reason" rows={2} value={reason} onChange={(e) => setReason(e.target.value)} />
          <div className="help">Demo: don't enter real personal data</div>
          {err && <div className="err" role="alert" data-testid="err-reason">{err}</div>}
        </div>
        <div className="btnrow">
          <button className="btn" disabled={busy} aria-disabled={passed ? 'true' : undefined} onClick={() => void act('approve')}>Approve</button>
          <button className="btn" disabled={busy} onClick={() => void act('decline')}>Decline</button>
        </div>
      </>}
    </>
  );
}
