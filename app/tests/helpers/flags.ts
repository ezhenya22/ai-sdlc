// What each row of "Policy flags" shows on a trip (PRD rows PF-01 to PF-05, prototype screens #st04-trip,
// #st04-traveler, #st04-noflags). Titles follow the approved prototype; every quote is the guidelines' own text.
const AIR = 'Business Class travel may only be booked if the flight time on the longest segment is greater than 9 hours or if there is a cost saving.';
export type Shown = { id: string; title: string; lines: string[]; quote: string; after: string[]; source: string };
export const SHOWN: Record<string, Shown | null> = {
  'PF-01': { id: 'PF-01', title: 'Business class', lines: [], quote: AIR, after: [], source: 'Source: Guidelines, section "Air Travel"' },
  'PF-02': { id: 'PF-02', title: 'Business class: the traveler states a cost saving', lines: [], quote: AIR, after: [], source: 'Source: Guidelines, section "Air Travel"' },
  'PF-03': null,
  'PF-04': { id: 'PF-04', title: 'Government official', lines: [],
    quote: 'If the associate plans to provide travel and/or lodging for a non-US government official, additional approvals may be required.',
    after: ['This app flags it and does not decide it'], source: 'Source: Guidelines, section "Travel Approval"' },
  'PF-05': { id: 'PF-05', title: 'Short notice', lines: ['14 days is a sample threshold. SAMPLE: configurable, not Walmart policy', 'The guidelines give no number here. They say:'],
    quote: 'Generally, airfare increases significantly closer to the travel date.', after: [], source: 'Source: Guidelines, section "Advance Booking Requirements"' },
};
