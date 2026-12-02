import { EVENT, money, orgTime, type TripEvent } from './trips';

// ST-05: one line per history event, in the prototype's words (#st05-hist-a), the same for the traveler and the
// manager. The kinds whose stories wait (changed, change declined, commented, confirmation replaced) are named here
// so their stories only have to write the event: the comment's text and a change's reason come in `reason`, a replaced
// confirmation's reference in `details.reference`. A change's field-by-field "from → to" line waits for ST-13.
const LABEL: Record<string, string> = {
  ...EVENT, changed: 'Changed', change_declined: 'Change declined', commented: 'Commented', confirmation_replaced: 'Confirmation replaced',
};

export function historyLine(e: TripEvent): string {
  const head = `${LABEL[e.kind] ?? e.kind} · ${e.persona} · ${orgTime(e.at)}`;
  if (e.kind === 'booked' && e.details)
    return `${head}${e.reason ? ` · Reason: ${e.reason}` : ''}${e.details.reference ? ` · Reference ${e.details.reference}` : ''} · booked date ${e.details.booked_date} · total ${money(Number(e.details.total))}`;   // the seeded history has no reference (review J5)
  if (e.kind === 'confirmation_replaced') return `${head} · ${e.details?.reference ?? ''}`;
  if (e.kind === 'commented') return `${head} · "${e.reason ?? ''}"`;
  return `${head}${e.reason ? ` · Reason: ${e.reason}` : ''}`;
}
