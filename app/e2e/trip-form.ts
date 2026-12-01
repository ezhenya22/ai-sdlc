import type { Page } from '@playwright/test';
import type { TripInput } from '../tests/helpers/trips';

/** Fills the trip form (New trip, or Revise) field by field, as a person would. */
export async function fillTrip(page: Page, t: TripInput) {
  await page.getByLabel('Destination').fill(t.destination ?? '');
  await page.getByLabel('Start date').fill(t.start_date ?? '');
  await page.getByLabel('End date').fill(t.end_date ?? '');
  await page.getByLabel('Business reason').fill(t.business_reason ?? '');
  await page.getByLabel('Estimated cost, in US dollars').fill(t.estimated_cost == null ? '' : String(t.estimated_cost));
  await page.getByLabel('Travel class').selectOption(t.travel_class ?? '');
  if (t.travel_class === 'Business') {
    await page.getByLabel('Longest flight segment, in hours').fill(t.longest_segment_hours == null ? '' : String(t.longest_segment_hours));
    const saving = page.getByRole('group', { name: 'Is there a cost saving?' });
    if (t.cost_saving == null) await saving.evaluate((g) => g.querySelectorAll('input').forEach((i) => { (i as HTMLInputElement).checked = false; i.dispatchEvent(new Event('click', { bubbles: true })); }));
    else await saving.getByLabel(t.cost_saving ? 'Yes' : 'No').check();
  }
  const gov = page.getByRole('group', { name: 'Travel or lodging for a non-US government official?' });
  if (t.gov_official != null) await gov.getByLabel(t.gov_official ? 'Yes' : 'No').check();
}
