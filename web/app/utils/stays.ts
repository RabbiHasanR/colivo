import { addDays, formatDate } from './dates';

interface StayDates {
  starts_on: string;
  ends_on: string | null;
}

/** A line of the Stays card: a stay, or the days moved out after one. */
export interface StayRow<T extends StayDates> {
  kind: 'stay' | 'moved-out';
  label: string;
  dates: string;
  /** The stay; for days moved out, the stay whose leaving they follow. */
  stay: T;
  /** For days moved out: the day they came back, if they did. */
  back?: string;
}

/** What was typed in the meals table, by `day|session id|own` or `guests`. */
export type TypedMeals = Record<string, string>;

/** Where a meal count is typed in the meals table. */
export function mealKey(
  day: string,
  sessionId: string,
  field: 'own' | 'guests',
): string {
  return `${day}|${sessionId}|${field}`;
}

/**
 * The meals to send for the days shown (B10): each day and session where
 * something was typed; the API writes 0 for the rest.
 */
export function mealsEntered(
  typed: TypedMeals,
  days: string[],
  sessionIds: string[],
): Array<{
  served_on: string;
  meal_session_id: string;
  own: number;
  guests: number;
}> {
  return days.flatMap((day) =>
    sessionIds.flatMap((id) => {
      const own = Number(typed[mealKey(day, id, 'own')] || 0);
      const guests = Number(typed[mealKey(day, id, 'guests')] || 0);
      return own || guests
        ? [{ served_on: day, meal_session_id: id, own, guests }]
        : [];
    }),
  );
}

/** A stay's days here, to its last day (`ends_on` is the day they left). */
function stayDates(stay: StayDates): string {
  const start = formatDate(stay.starts_on);
  if (!stay.ends_on) return `${start} – now`;
  if (stay.ends_on === stay.starts_on) return `${start}, left the same day`;
  return `${start} – ${formatDate(addDays(stay.ends_on, -1))}`;
}

/** The days moved out from `left` (the day they left) to before `back`. */
function movedOutDates(left: string, back: string | undefined): string {
  if (!back) return `since ${formatDate(left)}`;
  const last = addDays(back, -1);
  if (last === left) return formatDate(left);
  return `${formatDate(left)} – ${formatDate(last)}`;
}

/**
 * The Stays card's lines, latest first (B4): each stay to its last day
 * here, and the days moved out between stays, or since the last one ended, as
 * a line of their own, as the meal grid shows them empty.
 */
export function stayRows<T extends StayDates>(stays: T[]): StayRow<T>[] {
  const rows: StayRow<T>[] = [];
  stays.forEach((stay, at) => {
    const later = stays[at - 1];
    if (stay.ends_on && (!later || later.starts_on > stay.ends_on)) {
      const dates = movedOutDates(stay.ends_on, later?.starts_on);
      const back = later?.starts_on;
      rows.push({ kind: 'moved-out', label: 'Moved out', dates, stay, back });
    }
    const label = stay.ends_on ? 'Lived here' : 'Living here';
    rows.push({ kind: 'stay', label, dates: stayDates(stay), stay });
  });
  return rows;
}

/** Each date from `start` up to the day before `end`. */
function daysFrom(start: string, end: string): string[] {
  const days = [];
  for (let day = start; day < end; day = addDays(day, 1)) days.push(day);
  return days;
}

/**
 * The days a change to `stay` adds, whose meals the dialog asks for (B10):
 * before the old start, and from the old day they left, before today (today
 * and later count usual meals). The API checks them again.
 */
export function daysAdded(
  stay: StayDates,
  startsOn: string,
  endsOn: string | null,
  today: string,
): string[] {
  const before =
    startsOn < stay.starts_on
      ? daysFrom(startsOn, earlier(stay.starts_on, today))
      : [];
  const after =
    stay.ends_on && endsOn && endsOn > stay.ends_on
      ? daysFrom(stay.ends_on, earlier(endsOn, today))
      : [];
  return [...before, ...after];
}

/**
 * The days Undo leaving brings back (B15, B16): from the day they left to
 * the next stay, `back`, or to before today after their last one.
 */
export function daysMovedOut(
  stay: StayDates,
  back: string | undefined,
  today: string,
): string[] {
  return stay.ends_on
    ? daysFrom(stay.ends_on, earlier(back ?? today, today))
    : [];
}

/** The earlier of two dates. */
function earlier(one: string, other: string): string {
  return one < other ? one : other;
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
