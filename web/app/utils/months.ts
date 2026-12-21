/** A new home's time zone (NFR-10); the backend's `home.time_zone` default. */
export const DEFAULT_TIME_ZONE = 'Asia/Dhaka';

export interface MonthChoice {
  /** The month's 1st, as the API takes it: `2026-11-01`. */
  value: string;
  /** What the person reads: `November 2026`. */
  label: string;
}

const LABEL = new Intl.DateTimeFormat('en', {
  month: 'long',
  year: 'numeric',
  timeZone: 'UTC',
});

/** The year and month (1–12) that `now` falls in, in `timeZone`. */
function yearAndMonth(now: Date, timeZone: string): [number, number] {
  const parts = new Intl.DateTimeFormat('en', {
    year: 'numeric',
    month: 'numeric',
    timeZone,
  }).formatToParts(now);
  const part = (type: string) =>
    Number(parts.find((each) => each.type === type)?.value);
  return [part('year'), part('month')];
}

function choice(year: number, month: number): MonthChoice {
  const first = new Date(Date.UTC(year, month - 1, 1));
  return {
    value: first.toISOString().slice(0, 10),
    label: LABEL.format(first),
  };
}

/**
 * The months a new home may start in: this month and next, in the home's
 * time zone (the backend refuses any other, FR-83).
 */
export function firstMonthChoices(now: Date, timeZone: string): MonthChoice[] {
  const [year, month] = yearAndMonth(now, timeZone);
  const next: [number, number] =
    month === 12 ? [year + 1, 1] : [year, month + 1];
  return [choice(year, month), choice(...next)];
}

/** The month `now` falls in, in `timeZone`, as people read it: `November 2026`. */
export function thisMonthLabel(now: Date, timeZone: string): string {
  return choice(...yearAndMonth(now, timeZone)).label;
}

/** A date from the API (`2026-11-21`) as its month: `November 2026`. */
export function formatMonth(isoDate: string): string {
  const [year, month] = isoDate.split('-').map(Number);
  return choice(year ?? 1970, month ?? 1).label;
}

/** A month's last day, from its 1st: `2026-11-01` is `2026-11-30`. */
export function monthEnd(month: string): string {
  const [year, number] = month.split('-').map(Number);
  // Day 0 of the next month is this month's last day.
  return new Date(Date.UTC(year ?? 1970, number ?? 1, 0))
    .toISOString()
    .slice(0, 10);
}

/** The month a date is in, as its 1st: `2026-12-12` is `2026-12-01`. */
export function monthOf(isoDate: string): string {
  return `${isoDate.slice(0, 7)}-01`;
}

/** A month's name alone, from its 1st: `2026-10-01` is `October`. */
export function monthName(month: string): string {
  return formatMonth(month).split(' ')[0] ?? '';
}

/** This month in `timeZone`, as its 1st: `2026-12-01`. */
export function thisMonth(now: Date, timeZone: string): string {
  return choice(...yearAndMonth(now, timeZone)).value;
}

/**
 * The months a page offers, each as its 1st, oldest first: the home's first
 * month to this month (the backend refuses any other).
 */
export function monthsFrom(
  firstMonth: string,
  now: Date,
  timeZone: string,
): string[] {
  const last = thisMonth(now, timeZone);
  const months = [firstMonth];
  let [year = 1970, month = 1] = firstMonth.split('-').map(Number);
  while (months.at(-1)! < last) {
    [year, month] = month === 12 ? [year + 1, 1] : [year, month + 1];
    months.push(choice(year, month).value);
  }
  return months;
}
