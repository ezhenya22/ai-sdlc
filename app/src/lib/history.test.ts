import { describe, expect, it } from 'vitest';
import { historyLine } from './history';
import type { TripEvent } from './trips';

// ST-05: one history line per event, in the prototype's words (#st05-hist-a). Six of the eleven kinds (changed,
// confirmation replaced, commented, change declined, cancelled, and notice sent after a change) cannot be made in MVP 1
// (their stories wait), so this is where every kind is proven (the slice's UAT step 54).
const ev = (kind: string, persona: string, at: string, reason: string | null = null, details?: TripEvent['details']): TripEvent =>
  ({ kind, persona, at, reason, ...(details ? { details } : {}) }) as TripEvent;

describe('ST-05 the history line of each event', () => {
  it('AC-05.2 the history lists every kind of event, in the order given, each with a persona and a time', () => {
    const events = [
      ev('submitted', 'Avery (demo)', '2026-11-29T16:01:00Z'),
      ev('declined', 'Jordan (demo)', '2026-11-29T16:08:00Z', 'Add the supplier names'),
      ev('resubmitted', 'Avery (demo)', '2026-11-29T16:10:00Z'),
      ev('approved', 'Jordan (demo)', '2026-11-29T16:12:00Z'),
      ev('booked', 'Avery (demo)', '2026-11-29T16:14:00Z', null, { reference: 'DEMO-KX7P2Q', booked_date: '2026-11-29', total: 1180 }),
      ev('changed', 'Avery (demo)', '2026-11-29T16:22:00Z', 'Site visit moved a day'),
      ev('confirmation_replaced', 'Avery (demo)', '2026-11-29T16:22:00Z', null, { reference: 'DEMO-KX7P2Q' }),
      ev('notice_sent', 'Avery (demo)', '2026-11-29T16:22:00Z'),
      ev('commented', 'Jordan (demo)', '2026-11-29T16:24:00Z', 'Can this be one day?'),
      ev('change_declined', 'Jordan (demo)', '2026-11-29T17:50:00Z', 'Keep the first plan'),
      ev('cancelled', 'Avery (demo)', '2026-11-29T17:55:00Z', 'Meeting moved online'),
    ];
    expect(events.map(historyLine)).toEqual([
      'Submitted · Avery (demo) · 2026-11-29 10:01 CT',
      'Declined · Jordan (demo) · 2026-11-29 10:08 CT · Reason: Add the supplier names',
      'Resubmitted · Avery (demo) · 2026-11-29 10:10 CT',
      'Approved · Jordan (demo) · 2026-11-29 10:12 CT',
      'Booked · Avery (demo) · 2026-11-29 10:14 CT · Reference DEMO-KX7P2Q · booked date 2026-11-29 · total $1,180',
      'Changed · Avery (demo) · 2026-11-29 10:22 CT · Reason: Site visit moved a day',
      'Confirmation replaced · Avery (demo) · 2026-11-29 10:22 CT · DEMO-KX7P2Q',
      'Notice sent to manager · Avery (demo) · 2026-11-29 10:22 CT',
      'Commented · Jordan (demo) · 2026-11-29 10:24 CT · "Can this be one day?"',
      'Change declined · Jordan (demo) · 2026-11-29 11:50 CT · Reason: Keep the first plan',
      'Cancelled · Avery (demo) · 2026-11-29 11:55 CT · Reason: Meeting moved online',
    ]);
  });
  it('AC-05.2 a booked event with no reference (the seeded history) shows its date and total and no reference', () => {
    expect(historyLine(ev('booked', 'Harper (demo)', '2026-10-15T17:00:00Z', null, { booked_date: '2026-10-15', total: 640 })))
      .toBe('Booked · Harper (demo) · 2026-10-15 12:00 CT · booked date 2026-10-15 · total $640');
  });
});
