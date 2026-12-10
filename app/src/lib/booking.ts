import { supabase } from './supabase';
import { orgTime, requestKeyFor, today, type TripEvent } from './trips';

// ST-07: record the agency's confirmation through record_booking (ADR-009); the form shows the same messages the
// server returns (CF-01 to CF-04), and the server decides.
export type BookingInput = { reference: string; booked_date: string; total: number | null };
export type BookingErrors = Partial<Record<keyof BookingInput, string>>;
export type DemoReply = { label: string; reference: string; booked_date: string; total: number };

const chars = (s: string) => [...s].length;
export function bookingErrors(b: BookingInput, todayInOrg = today()): BookingErrors {
  const e: BookingErrors = {};
  if (chars(b.reference) > 500) e.reference = 'Use 500 characters or fewer';                          // NL-16
  else if (!b.reference.trim()) e.reference = 'Add the booking reference';                            // CF-01
  if (!b.booked_date) e.booked_date = 'Add the booked date';                                          // CF-02
  else if (b.booked_date > todayInOrg) e.booked_date = "The booked date can't be in the future";      // CF-03
  if (b.total == null || !Number.isFinite(b.total) || Math.round(b.total * 100) / 100 <= 0) e.total = 'Enter a total above 0'; // CF-04
  return e;
}

export async function recordBooking(seat_id: string, trip_id: string, b: BookingInput): Promise<{ ok: true } | { ok: false; errors: BookingErrors; code: string }> {
  const keyName = `travel.request.record_booking.${trip_id}`;
  const { error } = await supabase().rpc('record_booking', { p_seat: seat_id, p_trip: trip_id, p_request: requestKeyFor(keyName, b), p_values: b });
  if (error) {
    if (error.message === 'invalid_fields') return { ok: false, errors: JSON.parse(error.details ?? '{}'), code: error.message };
    return { ok: false, errors: {}, code: error.message };
  }
  sessionStorage.removeItem(keyName);
  return { ok: true };
}

export async function demoAgencyReply(seat_id: string, trip_id: string): Promise<DemoReply> {
  const { data, error } = await supabase().rpc('demo_agency_reply', { p_seat: seat_id, p_trip: trip_id });
  if (error) throw new Error(error.message);
  return data as DemoReply;
}

/** The latest "Booked" entry's details, for the label "Booked before it was cleared" (AC-07.3). */
export const lastBooking = (events: TripEvent[]) =>
  [...events].reverse().find((e) => e.kind === 'booked')?.details ?? null;

/** The day the trip was last cleared (approved, or notice sent), in the org's time zone: the date record_booking
 *  compares the booked date with (AC-07.3). Null when the trip was never cleared. */
export const clearedDay = (events: TripEvent[]) => {
  const c = [...events].reverse().find((e) => e.kind === 'approved' || e.kind === 'notice_sent');
  return c ? orgTime(c.at).slice(0, 10) : null;
};
