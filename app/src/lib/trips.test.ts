import { describe, expect, test } from 'vitest';
import { fieldErrors } from './trips';
import { orgDay, validTrip } from '../../tests/helpers/trips';

// The form's own check of the same rules (the server decides; this is what the traveler sees before a round trip).
describe('ST-01 the form checks the rules the server checks', () => {
  test('AC-01.2 RF-07 a cost that rounds to 0.00 shows "Enter a cost above 0" in the form, as the server would', () => {
    expect(fieldErrors({ ...validTrip(), estimated_cost: 0.004 }, orgDay(0))).toEqual({ estimated_cost: 'Enter a cost above 0' });
    expect(fieldErrors({ ...validTrip(), estimated_cost: Number.NaN }, orgDay(0))).toEqual({ estimated_cost: 'Enter a cost above 0' });
    expect(fieldErrors({ ...validTrip(), estimated_cost: 0.005 }, orgDay(0))).toEqual({});
  });
  test('AC-01.2 RF-10 flight hours that round to 0.00 show "Enter hours above 0" in the form, as the server would', () => {
    const b = { ...validTrip(), travel_class: 'Business', cost_saving: false };
    expect(fieldErrors({ ...b, longest_segment_hours: 0.001 }, orgDay(0))).toEqual({ longest_segment_hours: 'Enter hours above 0' });
    expect(fieldErrors({ ...b, longest_segment_hours: 0.01 }, orgDay(0))).toEqual({});
  });
  test('AC-01.2 RF-06 a business reason of only a tab or a no-break space shows "Add the business reason" in the form, as the server would', () => {
    for (const blank of ['\t', '\u00a0', '\u3000']) {
      expect(fieldErrors({ ...validTrip(), business_reason: blank }, orgDay(0))).toEqual({ business_reason: 'Add the business reason' });
    }
  });
  test('AC-01.2 RF-03 a start date in year 10000 has not passed, and RF-05 compares it by date, not by text', () => {
    expect(fieldErrors({ ...validTrip(), start_date: '10000-01-01', end_date: '10000-01-02' }, orgDay(0))).toEqual({});
    expect(fieldErrors({ ...validTrip(), start_date: orgDay(30), end_date: '10000-01-01' }, orgDay(0))).toEqual({});
    expect(fieldErrors({ ...validTrip(), start_date: '10000-01-02', end_date: '10000-01-01' }, orgDay(0)))
      .toEqual({ end_date: 'End date is before the start date' });
  });
});
