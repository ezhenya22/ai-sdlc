import { money, orgTime } from './trips';
import type { Flag, Trip, TripEvent } from './trips';

// ST-06: the hand-off summary the traveler sends to the approved agency (REQ-06, A-05). The app never books.
export const BOOK_LINE = 'Booking happens at the approved agency or booking tool, not here';
export const GOV_LINE = 'Additional approvals may be required. This app does not give them.';

export type Handoff = { rows: [string, string][]; flags: Flag[]; lines: string[]; text: string };

/** How the trip was cleared and when: the latest "Approved" or "Notice sent to manager" in its history, so after a
 *  decline and a resubmission it names the clearing that stands. */
function cleared(events: TripEvent[]): string | null {
  const e = [...events].reverse().find((x) => x.kind === 'approved' || x.kind === 'notice_sent');
  if (!e) return null;
  return e.kind === 'approved' ? `Approved by ${e.persona} · ${orgTime(e.at)}` : `Notice sent to manager · ${orgTime(e.at)}`;
}

const flagText = (f: Flag) => [`⚑ ${f.title}`, ...f.lines, f.quote, ...(f.after ?? []), f.source];

/** The summary for a "Cleared to book" or "Booked" trip (AC-06.1, AC-06.2), or null for any other status (AC-06.5). */
export function handoff(trip: Trip, events: TripEvent[]): Handoff | null {
  if (trip.status !== 'cleared' && trip.status !== 'booked') return null;
  const how = cleared(events);
  const rows: [string, string][] = [
    ['Traveler', trip.traveler_persona], ['Destination', trip.destination], ['Dates', `${trip.start_date} to ${trip.end_date}`],
    ['Business reason', trip.business_reason], ['Travel class', trip.travel_class], ['Estimated cost, in US dollars', money(trip.estimated_cost)],
  ];
  if (how) rows.push(['Cleared', how]);
  const flags = trip.flags ?? [];
  const lines = [...(flags.some((f) => f.id === 'PF-04') ? [GOV_LINE] : []), BOOK_LINE];
  const text = [
    'Hand-off summary', ...rows.map(([k, v]) => `${k}: ${v}`),
    ...(flags.length ? [`Policy flags (${flags.length})`, ...flags.flatMap(flagText)] : ['No policy flags']),
    ...lines,
  ].join('\n');
  return { rows, flags, lines, text };
}
