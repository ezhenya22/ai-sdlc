// Request-field cases for ST-01, one per row of "Request fields" (RF-01 to RF-12). Each row has a value that meets it
// and a value that breaks only it; `field` is the one field the broken case must flag, with the row's own message.
// Dates are days from today in the org's time zone (US Central, the demo org's sample setting).
export type TripInput = {
  destination: string | null; start_date: string | null; end_date: string | null; business_reason: string | null;
  estimated_cost: number | null; travel_class: string | null; longest_segment_hours: number | null;
  cost_saving: boolean | null; gov_official: boolean | null;
};

export function orgDay(offset = 0, tz = 'America/Chicago'): string {
  const d = new Date(Date.now() + offset * 86400000);
  return new Intl.DateTimeFormat('en-CA', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit' }).format(d);
}

export function validTrip(): TripInput {
  return { destination: 'Toronto', start_date: orgDay(30), end_date: orgDay(32), business_reason: 'Supplier review',
    estimated_cost: 1200, travel_class: 'Economy', longest_segment_hours: null, cost_saving: null, gov_official: false };
}

export type RowCase = { row: string; field: keyof TripInput; message: string; meets: Partial<TripInput>; breaks: Partial<TripInput> };
const business = { travel_class: 'Business', longest_segment_hours: 11, cost_saving: false };

export function rowCases(): RowCase[] {
  return [
    { row: 'RF-01', field: 'destination', message: 'Needed to submit', meets: { destination: 'Toronto' }, breaks: { destination: '' } },
    { row: 'RF-02', field: 'start_date', message: 'Needed to submit', meets: { start_date: orgDay(30) }, breaks: { start_date: null } },
    { row: 'RF-03', field: 'start_date', message: 'Start date has passed', meets: { start_date: orgDay(0), end_date: orgDay(1) }, breaks: { start_date: orgDay(-1) } },
    { row: 'RF-04', field: 'end_date', message: 'Needed to submit', meets: { end_date: orgDay(32) }, breaks: { end_date: null } },
    { row: 'RF-05', field: 'end_date', message: 'End date is before the start date', meets: { end_date: orgDay(30) }, breaks: { end_date: orgDay(29) } },
    { row: 'RF-06', field: 'business_reason', message: 'Add the business reason', meets: { business_reason: 'Supplier review' }, breaks: { business_reason: '' } },
    { row: 'RF-07', field: 'estimated_cost', message: 'Enter a cost above 0', meets: { estimated_cost: 0.01 }, breaks: { estimated_cost: 0 } },
    { row: 'RF-08', field: 'travel_class', message: 'Needed to submit', meets: { travel_class: 'Premium economy' }, breaks: { travel_class: null } },
    { row: 'RF-09', field: 'longest_segment_hours', message: 'Needed for Business class', meets: { ...business }, breaks: { ...business, longest_segment_hours: null } },
    { row: 'RF-10', field: 'longest_segment_hours', message: 'Enter hours above 0', meets: { ...business, longest_segment_hours: 0.5 }, breaks: { ...business, longest_segment_hours: 0 } },
    { row: 'RF-11', field: 'cost_saving', message: 'Needed for Business class', meets: { ...business, cost_saving: true }, breaks: { ...business, cost_saving: null } },
    { row: 'RF-12', field: 'gov_official', message: 'Needed to submit', meets: { gov_official: true }, breaks: { gov_official: null } },
  ];
}

export const TOO_LONG = 'Use 500 characters or fewer';
export const chars = (n: number) => 'é'.repeat(n);   // a two-byte character: the limit counts characters, not bytes
