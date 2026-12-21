/**
 * Short month names, fixed here: browsers' own `en-GB` names change with
 * their locale data (newer Chrome writes "Sept"); the design says "Sep".
 */
const MONTHS = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
];

/** A date from the API (`2026-11-21`) as people read it: `21 Nov 2026`. */
export function formatDate(isoDate: string | null | undefined): string {
  if (!isoDate) return '';
  const [year, month, day] = isoDate.split('-').map(Number);
  return `${day} ${MONTHS[(month ?? 1) - 1]} ${year}`;
}

/** A date without its year, as the design writes today: `21 Nov`. */
export function dayMonth(isoDate: string): string {
  return formatDate(isoDate).slice(0, -5);
}

/** A date's month, short: `2027-01-01` is `Jan 2027`. */
export function formatShortMonth(isoDate: string): string {
  const [year, month] = isoDate.split('-').map(Number);
  return `${MONTHS[(month ?? 1) - 1]} ${year}`;
}

/**
 * How long something lasted, as the design writes it: "1 Oct – 20 Nov 2026",
 * or "1 Mar 2025 – 30 Sep 2026" across years.
 */
export function formatDateRange(from: string, to: string): string {
  const sameYear = from.slice(0, 4) === to.slice(0, 4);
  const start = sameYear ? formatDate(from).slice(0, -5) : formatDate(from);
  return `${start} – ${formatDate(to)}`;
}

/** Today's date where the home is (NFR-10), as the API takes it: `2026-11-21`. */
export function todayIn(now: Date, timeZone: string): string {
  // en-CA writes dates as YYYY-MM-DD.
  return new Intl.DateTimeFormat('en-CA', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    timeZone,
  }).format(now);
}

/**
 * The latest of some API dates (`2026-12-01`), ignoring missing ones:
 * the earliest day something may start, e.g. a room move (B58).
 */
export function latestDate(...dates: Array<string | null | undefined>): string {
  return dates
    .filter((each): each is string => Boolean(each))
    .reduce((latest, each) => (each > latest ? each : latest), '');
}

/**
 * A time from the API (`2026-11-21T14:10:00+06:00`, or a plain `12:30:00`
 * as a session closes) as the design writes it: `2:10 pm`. The API sends it
 * in the home's time zone, so the clock time is read from the text, never
 * moved to the browser's zone.
 */
export function timeOfDay(isoTime: string): string {
  const [hours = 0, minutes = 0] = (isoTime.split('T').at(-1) ?? '')
    .split(':')
    .map(Number);
  const hour = hours % 12 || 12;
  return `${hour}:${String(minutes).padStart(2, '0')} ${hours < 12 ? 'am' : 'pm'}`;
}

/** How many days a plan covers (Plan days, B60). */
export type PlanFor = 'one' | 'days' | 'month';

/**
 * The last date a Plan days choice covers, from `from` (`2026-11-21`): one
 * day ends on it, `days` days end `days - 1` later, and the rest of the
 * month ends on that month's last day. Worked out in UTC, so the browser's
 * zone never moves a date.
 */
export function planUntil(from: string, choice: PlanFor, days: number): string {
  const [year, month, day] = from.split('-').map(Number) as [
    number,
    number,
    number,
  ];
  const last =
    choice === 'one'
      ? Date.UTC(year, month - 1, day)
      : choice === 'days'
        ? Date.UTC(year, month - 1, day + days - 1)
        : Date.UTC(year, month, 0);
  return new Date(last).toISOString().slice(0, 10);
}

/** How many days from `from` to `until`, both counted: 27 to 29 Nov is 3. */
export function daysIn(from: string, until: string): number {
  return (Date.parse(until) - Date.parse(from)) / 86_400_000 + 1;
}

/** The date `days` after `isoDate` (before, when negative), in UTC. */
export function addDays(isoDate: string, days: number): string {
  const [year, month, day] = isoDate.split('-').map(Number) as [
    number,
    number,
    number,
  ];
  return new Date(Date.UTC(year, month - 1, day + days))
    .toISOString()
    .slice(0, 10);
}

/**
 * A moment from the API (`2026-10-12T15:02:00Z`) as History writes it, in
 * the home's time zone: `12 Oct, 9:02 pm`. Read through `Intl`, since the
 * API may send it in UTC.
 */
export function dayTime(isoMoment: string, timeZone: string): string {
  const parts = new Intl.DateTimeFormat('en-GB', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
    timeZone,
  }).formatToParts(new Date(isoMoment));
  const part = (type: string) =>
    parts.find((each) => each.type === type)?.value ?? '';
  const day = `${part('year')}-${part('month')}-${part('day')}`;
  return `${dayMonth(day)}, ${timeOfDay(`${part('hour')}:${part('minute')}`)}`;
}
