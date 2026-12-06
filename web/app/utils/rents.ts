import { formatShortMonth } from './dates';
import { formatTaka } from './money';

/** One of the landlord's rents: as much of the API's as this file needs. */
interface Rent {
  starts_on: string;
  amount: string;
  difference: string | null;
  reason: string | null;
}

/** "+৳1,000" or "−৳500" against the rent before; none for the first rent. */
function differenceText(difference: string | null): string | null {
  if (difference === null) return null;
  return difference.startsWith('-')
    ? `−${formatTaka(difference.slice(1))}`
    : `+${formatTaka(difference)}`;
}

/** "৳21,000 from Jan 2027 · +৳1,000 · Yearly increase" (B84). */
export function rentLine(rent: Rent): string {
  return [
    `${formatTaka(rent.amount)} from ${formatShortMonth(rent.starts_on)}`,
    differenceText(rent.difference),
    rent.reason,
  ]
    .filter(Boolean)
    .join(' · ');
}
