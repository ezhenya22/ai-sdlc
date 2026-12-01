import { describe, it, expect } from 'vitest';
import { handoff, BOOK_LINE, GOV_LINE } from './handoff';
import type { Trip, TripEvent, Flag } from './trips';

// ST-06: the hand-off summary is computed from the trip and its history, one function the screen and the copy share.
const PF04: Flag = { id: 'PF-04', title: 'Government official', lines: [],
  quote: 'If the associate plans to provide travel and/or lodging for a non-US government official, additional approvals may be required.',
  after: ['This app flags it and does not decide it'], source: 'Source: Guidelines, section "Travel Approval"' };
const trip = (o: Partial<Trip> = {}): Trip => ({ id: 't1', destination: 'London', start_date: '2027-01-18', end_date: '2027-01-20',
  business_reason: 'Supplier review', estimated_cost: 4200, travel_class: 'Economy', longest_segment_hours: null, cost_saving: null,
  gov_official: false, status: 'cleared', traveler_persona: 'Avery (demo)', flags: [], version: 1, ...o });
const ev = (kind: string, persona: string, at: string): TripEvent => ({ kind, persona, at, reason: null });
const approved = [ev('submitted', 'Avery (demo)', '2026-11-29T16:02:00Z'), ev('approved', 'Jordan (demo)', '2026-11-29T16:15:00Z')];
const notice = [ev('submitted', 'Avery (demo)', '2026-11-29T16:25:00Z'), ev('notice_sent', 'Avery (demo)', '2026-11-29T16:25:00Z')];

describe('ST-06 hand-off summary', () => {
  it('AC-06.1 a cleared trip gives every field, "Approved by" with the manager and the time, and the booking line', () => {
    const h = handoff(trip(), approved)!;
    expect(h.rows).toEqual([
      ['Traveler', 'Avery (demo)'], ['Destination', 'London'], ['Dates', '2027-01-18 to 2027-01-20'],
      ['Business reason', 'Supplier review'], ['Travel class', 'Economy'], ['Estimated cost, in US dollars', '$4,200'],
      ['Cleared', 'Approved by Jordan (demo) · 2026-11-29 10:15 CT'],
    ]);
    expect(h.lines).toEqual([BOOK_LINE]);
    expect(BOOK_LINE).toBe('Booking happens at the approved agency or booking tool, not here');
  });
  it('AC-06.1 a notice-only trip says "Notice sent to manager" with the time; a Booked trip keeps its summary', () => {
    expect(handoff(trip(), notice)!.rows.at(-1)).toEqual(['Cleared', 'Notice sent to manager · 2026-11-29 10:25 CT']);
    expect(handoff(trip({ status: 'booked' }), [...approved, ev('booked', 'Avery (demo)', '2026-11-30T16:00:00Z')])!.rows.at(-1))
      .toEqual(['Cleared', 'Approved by Jordan (demo) · 2026-11-29 10:15 CT']);
  });
  it('AC-06.1 after a decline and a resubmission, the summary names the clearing that stands, not an older one', () => {
    const h = handoff(trip(), [ev('submitted', 'Avery (demo)', '2026-11-29T16:02:00Z'), ev('declined', 'Jordan (demo)', '2026-11-29T16:10:00Z'),
      ev('resubmitted', 'Avery (demo)', '2026-11-29T17:00:00Z'), ev('approved', 'Sam (demo)', '2026-11-29T17:30:00Z')])!;
    expect(h.rows.at(-1)).toEqual(['Cleared', 'Approved by Sam (demo) · 2026-11-29 11:30 CT']);
  });
  it('AC-06.1 the text to copy carries every policy flag with its exact words', () => {
    const t = handoff(trip({ flags: [PF04], gov_official: true }), approved)!.text;
    expect(t).toContain('⚑ Government official');
    expect(t).toContain(PF04.quote);
    expect(t).toContain('This app flags it and does not decide it');
    expect(t).toContain(PF04.source);
    expect(t.split('\n').at(-1)).toBe(BOOK_LINE);
  });
  it('AC-06.2 PF-04 a trip with the government-official flag carries "Additional approvals may be required. This app does not give them."', () => {
    const h = handoff(trip({ flags: [PF04], gov_official: true }), approved)!;
    expect(GOV_LINE).toBe('Additional approvals may be required. This app does not give them.');
    expect(h.lines).toEqual([GOV_LINE, BOOK_LINE]);
    expect(handoff(trip(), approved)!.lines).not.toContain(GOV_LINE);
  });
  it('AC-06.5 no summary for "Waiting for manager", "Declined" or "Cancelled"', () => {
    for (const status of ['waiting', 'declined', 'cancelled']) expect(handoff(trip({ status }), approved)).toBeNull();
  });
});
