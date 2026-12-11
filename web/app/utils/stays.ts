import { addDays, formatDate } from './dates';

interface StayDates {
  starts_on: string;
  ends_on: string | null;
}

/** A line of the Stays card: a stay, or the days away after one. */
export interface StayRow<T extends StayDates> {
  kind: 'stay' | 'away';
  label: string;
  dates: string;
  /** The stay; for days away, the stay whose leaving they follow. */
  stay: T;
}

/** A stay's days here, to its last day (`ends_on` is the day they left). */
function stayDates(stay: StayDates): string {
  const start = formatDate(stay.starts_on);
  if (!stay.ends_on) return `${start} – now`;
  if (stay.ends_on === stay.starts_on) return `${start}, left the same day`;
  return `${start} – ${formatDate(addDays(stay.ends_on, -1))}`;
}

/** The days away from `left` (the day they left) to before `back`. */
function awayDates(left: string, back: string | undefined): string {
  if (!back) return `since ${formatDate(left)}`;
  const last = addDays(back, -1);
  if (last === left) return formatDate(left);
  return `${formatDate(left)} – ${formatDate(last)}`;
}

/**
 * The Stays card's lines, latest first (B4): each stay to its last day
 * here, and the days away between stays, or since the last one ended, as
 * a line of their own, as the meal grid shows them empty.
 */
export function stayRows<T extends StayDates>(stays: T[]): StayRow<T>[] {
  const rows: StayRow<T>[] = [];
  stays.forEach((stay, at) => {
    const later = stays[at - 1];
    if (stay.ends_on && (!later || later.starts_on > stay.ends_on)) {
      const dates = awayDates(stay.ends_on, later?.starts_on);
      rows.push({ kind: 'away', label: 'Away', dates, stay });
    }
    const label = stay.ends_on ? 'Lived here' : 'Living here';
    rows.push({ kind: 'stay', label, dates: stayDates(stay), stay });
  });
  return rows;
}

/** "1 meal", "2 meals". */
function meals(count: number): string {
  return count === 1 ? '1 meal' : `${count} meals`;
}

/**
 * What a stay change did to the meals, as the Stays card says it after a
 * save (B10, B11): "1 meal written, 2 meals removed.", or nothing when none
 * changed. The API sends the totals as decimals: "1.5".
 */
export function mealsChangedText(answer: {
  meals_written: string;
  meals_removed: string;
}): string {
  const written = Number(answer.meals_written);
  const removed = Number(answer.meals_removed);
  const parts = [];
  if (written) parts.push(`${meals(written)} written`);
  if (removed) parts.push(`${meals(removed)} removed`);
  return parts.length ? `${parts.join(', ')}.` : '';
}
