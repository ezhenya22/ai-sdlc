import { supabase } from './supabase';

// ST-01: request a trip. The server (submit_trip) decides every rule; the form checks the same rules first so the
// traveler sees every message at once without a round trip. The messages are the PRD's own ("Request fields", NL-16).
export type TripInput = {
  destination: string | null; start_date: string | null; end_date: string | null; business_reason: string | null;
  estimated_cost: number | null; travel_class: string | null; longest_segment_hours: number | null;
  cost_saving: boolean | null; gov_official: boolean | null;
};
export type FieldErrors = Partial<Record<keyof TripInput, string>>;
export type Trip = { id: string; destination: string; start_date: string; end_date: string; business_reason: string;
  estimated_cost: number; travel_class: string; longest_segment_hours: number | null; cost_saving: boolean | null;
  gov_official: boolean; status: string; traveler_persona: string; flags: Flag[]; version: number; seeded?: boolean };
/** A policy flag as the server computed and kept it (compute_flags, ADR-006): the screens show it, never decide it. */
export type Flag = { id: string; title: string; lines: string[]; quote: string; after?: string[]; source: string };
export type TripEvent = { kind: string; persona: string; at: string; reason: string | null; details?: { flags?: Flag[]; reference?: string; booked_date?: string; total?: number; before_cleared?: boolean } | null };
export type TeamTrip = Trip & { notice_at: string | null; decided: { kind: string; persona: string; at: string } | null };

export const CLASSES = ['Economy', 'Premium economy', 'Business'];
export const STATUS: Record<string, string> = { waiting: 'Waiting for manager', cleared: 'Cleared to book', declined: 'Declined', booked: 'Booked', cancelled: 'Cancelled' };
export const EVENT: Record<string, string> = { submitted: 'Submitted', resubmitted: 'Resubmitted', approved: 'Approved', declined: 'Declined', notice_sent: 'Notice sent to manager', booked: 'Booked', cancelled: 'Cancelled' };
const TZ_LABEL: Record<string, string> = { 'America/Chicago': 'CT' };
export const ORG_TZ = 'America/Chicago';   // the demo org's sample setting (PRD Terms)

const chars = (s: string) => [...s].length;   // Unicode characters, as the server's char_length (NL-16)
/** Above 0 once stored to the cent, as the server rounds it (round half away from zero); NaN and infinity are not. */
const aboveZeroInCents = (n: number | null) => n != null && Number.isFinite(n) && Math.round(n * 100) / 100 > 0;

export function today(tz = ORG_TZ): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
}

/** Compares two YYYY-MM-DD dates (a year may have more than 4 digits): a longer year is later. */
const dateCompare = (a: string, b: string) => a.length - b.length || (a < b ? -1 : a > b ? 1 : 0);

export function fieldErrors(t: TripInput, todayInOrg = today()): FieldErrors {
  const e: FieldErrors = {};
  const dest = (t.destination ?? '').trim();
  const reason = (t.business_reason ?? '').trim();
  if (chars(t.destination ?? '') > 500) e.destination = 'Use 500 characters or fewer';
  else if (!dest) e.destination = 'Needed to submit';                                                  // RF-01
  if (!t.start_date) e.start_date = 'Needed to submit';                                                 // RF-02
  else if (dateCompare(t.start_date, todayInOrg) < 0) e.start_date = 'Start date has passed';           // RF-03
  if (!t.end_date) e.end_date = 'Needed to submit';                                                     // RF-04
  else if (t.start_date && dateCompare(t.end_date, t.start_date) < 0) e.end_date = 'End date is before the start date'; // RF-05
  if (chars(t.business_reason ?? '') > 500) e.business_reason = 'Use 500 characters or fewer';
  else if (!reason) e.business_reason = 'Add the business reason';                                      // RF-06
  if (!aboveZeroInCents(t.estimated_cost)) e.estimated_cost = 'Enter a cost above 0';                    // RF-07
  if (!t.travel_class || !CLASSES.includes(t.travel_class)) e.travel_class = 'Needed to submit';        // RF-08
  if (t.travel_class === 'Business' && t.longest_segment_hours == null) e.longest_segment_hours = 'Needed for Business class'; // RF-09
  else if (t.longest_segment_hours != null && !aboveZeroInCents(t.longest_segment_hours)) e.longest_segment_hours = 'Enter hours above 0'; // RF-10
  if (t.travel_class === 'Business' && t.cost_saving == null) e.cost_saving = 'Needed for Business class'; // RF-11
  if (t.gov_official == null) e.gov_official = 'Needed to submit';                                      // RF-12
  return e;
}

// One request key per trip (ADR-009, PRD Reliability). The key is kept with the trip it was made for: sending the
// same trip again (a retry after a lost reply, even after a reload) reuses it and gets the first answer; a different
// trip (a new form, a form reopened with Back, an edited form) gets a new key, so it is never taken for a retry.
// The key is forgotten once the trip is saved, and when New trip opens from My trips.
const formKey = (seat_id: string) => `travel.request.submit_trip.${seat_id}`;
export function startNewTripForm(seat_id: string): void {
  sessionStorage.removeItem(formKey(seat_id));
}
export function requestKeyFor(name: string, payload: unknown): string {
  const trip = JSON.stringify(payload);
  try {
    const kept = JSON.parse(sessionStorage.getItem(name) ?? 'null') as { key: string; trip: string } | null;
    if (kept && kept.trip === trip) return kept.key;
  } catch { /* an unreadable entry is replaced below */ }
  const key = crypto.randomUUID();
  sessionStorage.setItem(name, JSON.stringify({ key, trip }));
  return key;
}

/** Submits through the one database function; a refusal comes back as the server's own field messages. */
export async function submitTrip(seat_id: string, t: TripInput): Promise<{ ok: true; trip_id: string } | { ok: false; errors: FieldErrors }> {
  const keyName = formKey(seat_id);
  const payload = { ...t, ...(t.travel_class === 'Business' ? {} : { longest_segment_hours: null, cost_saving: null }) };
  const { data, error } = await supabase().rpc('submit_trip', { p_seat: seat_id, p_request: requestKeyFor(keyName, payload), p_trip: payload });
  if (error) {
    if (error.message === 'invalid_fields') return { ok: false, errors: JSON.parse(error.details ?? '{}') };
    throw new Error(error.message);
  }
  sessionStorage.removeItem(keyName);   // saved: the next trip gets a new key
  return { ok: true, trip_id: data.trip_id };
}

/** Reads name this window's seat (x-seat); row-level security returns only what that seat may read. */
export async function myTrips(seat_id: string): Promise<Trip[]> {
  const { data, error } = await supabase().from('trips').select('*').order('created_at', { ascending: false }).setHeader('x-seat', seat_id);
  if (error) throw new Error(error.message);
  return (data ?? []) as Trip[];
}

export async function tripWithHistory(seat_id: string, id: string): Promise<{ trip: Trip; events: TripEvent[] } | null> {
  const [t, e] = await Promise.all([
    supabase().from('trips').select('*').eq('id', id).setHeader('x-seat', seat_id).maybeSingle(),
    supabase().from('trip_events').select('kind, persona, at, reason, details').eq('trip_id', id).order('at').order('id').setHeader('x-seat', seat_id),   // oldest first; same time keeps the order written (AC-05.2)
  ]);
  if (t.error || e.error) throw new Error((t.error ?? e.error)!.message);
  return t.data ? { trip: t.data as Trip, events: (e.data ?? []) as TripEvent[] } : null;
}

/** "2026-11-30 10:02 CT", in the org's time zone. */
export function orgTime(iso: string, tz = ORG_TZ): string {
  const d = new Date(iso);
  const date = new Intl.DateTimeFormat('en-CA', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit' }).format(d);
  const time = new Intl.DateTimeFormat('en-GB', { timeZone: tz, hour: '2-digit', minute: '2-digit', hour12: false }).format(d);
  return `${date} ${time} ${TZ_LABEL[tz] ?? tz}`;
}
export const money = (n: number) => `$${Number(n).toLocaleString('en-US', { maximumFractionDigits: 2 })}`;

/** Resubmits a declined trip through its one database function (AC-02.4); a refusal comes back as field messages. */
export async function resubmitTrip(seat_id: string, trip_id: string, t: TripInput): Promise<{ ok: true } | { ok: false; errors: FieldErrors }> {
  const keyName = `travel.request.resubmit_trip.${trip_id}`;
  const payload = { ...t, ...(t.travel_class === 'Business' ? {} : { longest_segment_hours: null, cost_saving: null }) };
  const { error } = await supabase().rpc('resubmit_trip', { p_seat: seat_id, p_trip: trip_id, p_request: requestKeyFor(keyName, payload), p_values: payload });
  if (error) {
    if (error.message === 'invalid_fields') return { ok: false, errors: JSON.parse(error.details ?? '{}') };
    throw new Error(error.message);
  }
  sessionStorage.removeItem(keyName);
  return { ok: true };
}

/** The team's trips for a Manager seat (PM "team", seeded ones too), with when the notice was sent and who declined. */
export async function teamTrips(seat_id: string): Promise<TeamTrip[]> {
  const [t, e] = await Promise.all([
    supabase().from('trips').select('*').order('submitted_at', { ascending: false }).setHeader('x-seat', seat_id),
    supabase().from('trip_events').select('trip_id, kind, persona, at').in('kind', ['notice_sent', 'declined', 'approved']).order('at').setHeader('x-seat', seat_id),
  ]);
  if (t.error || e.error) throw new Error((t.error ?? e.error)!.message);
  const last = (id: string, kinds: string[]) => (e.data ?? []).filter((x) => x.trip_id === id && kinds.includes(x.kind)).pop();
  return ((t.data ?? []) as Trip[]).map((x) => {
    const d = last(x.id, ['approved', 'declined']);
    return { ...x, notice_at: last(x.id, ['notice_sent'])?.at ?? null, decided: d ? { kind: d.kind, persona: d.persona, at: d.at } : null };
  });
}

export type DecideResult = { ok: true } | { ok: false; code: string; detail: Record<string, unknown> | null };
/** Approve or Decline through decide_trip (ST-03): it checks the seat, the status, the version this screen read and the
 *  start date on the server, once per request key. */
export async function decideTrip(seat_id: string, trip: Trip, decision: 'approve' | 'decline', reason: string): Promise<DecideResult> {
  const keyName = `travel.request.decide_trip.${trip.id}.${trip.version}`;
  const payload = { decision, reason };
  const { error } = await supabase().rpc('decide_trip', { p_seat: seat_id, p_trip: trip.id, p_decision: decision,
    p_reason: reason.trim() ? reason : null, p_version: trip.version, p_request: requestKeyFor(keyName, payload) });
  if (error) {
    let detail: Record<string, unknown> | null = null;
    try { detail = error.details ? JSON.parse(error.details) : null; } catch { detail = null; }
    return { ok: false, code: error.message, detail };
  }
  sessionStorage.removeItem(keyName);
  return { ok: true };
}
