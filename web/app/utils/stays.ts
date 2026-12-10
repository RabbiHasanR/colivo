import { formatDate } from './dates';

interface StayDates {
  starts_on: string;
  ends_on: string | null;
}

/**
 * A stay as the Stays card writes it: "3 Dec 2026 – now" while it lasts,
 * "1 Sep 2026 – left 2 Dec 2026" once they left (`ends_on` is that day).
 */
export function stayText(stay: StayDates): string {
  const until = stay.ends_on ? `left ${formatDate(stay.ends_on)}` : 'now';
  return `${formatDate(stay.starts_on)} – ${until}`;
}

/** "1 meal", "2 meals". */
function meals(count: number): string {
  return count === 1 ? '1 meal' : `${count} meals`;
}

/**
 * What a stay change did to the meals, as the Stays card says it after a
 * save (B10): "2 meals written.", or nothing when none changed.
 */
export function mealsChangedText(answer: { meals_written: number }): string {
  if (answer.meals_written === 0) return '';
  return `${meals(answer.meals_written)} written.`;
}
