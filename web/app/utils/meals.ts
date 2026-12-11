import { dayMonth } from './dates';

/** One person's meals in a session, as the API sends them. */
interface MealCount {
  meal_session_id: string;
  own: string;
  guests: string;
  /** Marked by its member: eating or not eating (B55, B56, B58). */
  sure?: boolean;
  /** Nothing set for the date: a default counts (B44). */
  is_default?: boolean;
}

/** A member's answer for a meal: eating, not eating, or none yet (B58). */
export type Answer = 'eating' | 'not-eating' | null;

/**
 * A member's answer for a meal, read from its mark and count (B55, B56):
 * marked with own above 0 is eating, marked with own 0 is not eating.
 */
export function answerOf(meal: MealCount): Answer {
  if (!meal.sure) return null;
  return mealCount(meal.own) === '0' ? 'not-eating' : 'eating';
}

/**
 * A count of meals as the API sends it ("1.0", "2.5"), written as the
 * design does: whole counts drop their ".0". Done on the text, no float.
 */
export function mealCount(value: string): string {
  return value.includes('.') ? value.replace(/\.?0+$/, '') : value;
}

/** One person's meals in a session: "1", "0.5", or "1+1" with guests. */
export function mealText(own: string, guests: string): string {
  const guestCount = mealCount(guests);
  return guestCount === '0'
    ? mealCount(own)
    : `${mealCount(own)}+${guestCount}`;
}

/**
 * A session's name inside a sentence, as the design writes it: "Confirm
 * lunch", "Ask to change lunch".
 */
export function inSentence(name: string): string {
  return name.toLowerCase();
}

/** The most own meals someone has in one session (B35). */
export const OWN_MOST = 10;

/**
 * The count after pressing − (`-1`) or + (`1`): half a meal each way,
 * from 0 up to `most` (`OWN_MOST` for your own meals). Counted in halves, which
 * are exact, then written as the API takes it: "0.5", "1".
 */
export function stepped(count: string, step: 1 | -1, most: number): string {
  const halves = Math.round(Number(count) * 2) + step;
  return String(Math.min(Math.max(halves, 0), most * 2) / 2);
}

/**
 * Home guests after pressing − (`-1`) or + (`1`): one whole guest each
 * way, never below 0 (B18).
 */
/**
 * A planned count after − or + (Plan days, B60): `null` is "default" and
 * sits where 0 would be, so + from it gives 0.5 and − from 0.5 gives it.
 */
export function steppedPlan(count: string | null, step: 1 | -1): string | null {
  const next = stepped(count ?? '0', step, OWN_MOST);
  return next === '0' ? null : next;
}

/** A meal a plan left as it was, whose, and why, as the API sends it (B60). */
interface Skipped {
  membership_id: string;
  meal_session_id: string;
  served_on: string;
  reason: 'locked' | 'confirmed' | 'off' | 'outside_stay' | 'away';
}

/** How a skipped meal's reason reads (Plan days, B60). */
const SKIP_WORDS: Record<Skipped['reason'], string> = {
  locked: 'closed',
  confirmed: 'confirmed',
  off: 'off',
  outside_stay: 'not living here',
  away: 'away',
};

/**
 * What a plan saved and skipped, as the popup writes it: "Saved 3.
 * Skipped: Lunch, 26 Nov, closed · Dinner, 27 Nov, off". With `members`,
 * a plan for others, each skip starts with its member's name (B78).
 */
export function planDoneText(
  saved: number,
  skipped: Skipped[],
  sessions: Array<{ id: string; name: string }>,
  members?: Array<{ membership_id: string; name: string }>,
): string {
  const skips = skipped.map((skip) => {
    const name =
      sessions.find((session) => session.id === skip.meal_session_id)?.name ??
      'A meal';
    const text = `${name}, ${dayMonth(skip.served_on)}, ${SKIP_WORDS[skip.reason]}`;
    const whose = members?.find(
      (member) => member.membership_id === skip.membership_id,
    )?.name;
    return whose ? `${whose}, ${text}` : text;
  });
  return `Saved ${saved}. Skipped: ${skips.join(' · ')}`;
}

export function steppedGuests(count: number, step: 1 | -1): number {
  return Math.max(count + step, 0);
}

/** A member's meals in one session; none logged is 0. */
export function mealIn(
  member: { meals: MealCount[] },
  session: { id: string },
): MealCount {
  return (
    member.meals.find((each) => each.meal_session_id === session.id) ?? {
      meal_session_id: session.id,
      own: '0',
      guests: '0',
    }
  );
}

/** Someone's first name, as the meal screens write people: "Rabbi". */
export function firstName(name: string): string {
  return name.split(' ')[0] ?? name;
}

/** A grid column's heading, as the design writes it: "Rabbi L". */
export function columnName(name: string, session: string): string {
  return `${firstName(name)} ${session.charAt(0).toUpperCase()}`;
}

/** The home guests in a session on a date; none saved is 0. */
export function homeGuestsIn(
  days: { meal_session_id: string; served_on: string; home_guests: number }[],
  sessionId: string,
  day: string,
): number {
  return (
    days.find(
      (each) => each.meal_session_id === sessionId && each.served_on === day,
    )?.home_guests ?? 0
  );
}

/**
 * The grid's sessions on, and those off, as the Meals note names them:
 * "Lunch, Dinner (Breakfast off)". The grid has a session that is off only
 * when it has meals that month.
 */
export function sessionsText(
  sessions: Array<{ name: string; is_on: boolean }>,
): string {
  const names = (on: boolean) =>
    sessions
      .filter((each) => each.is_on === on)
      .map((each) => each.name)
      .join(', ');
  return names(false) ? `${names(true)} (${names(false)} off)` : names(true);
}

/**
 * How many meals one serving counts as, in words (B33): "half a meal",
 * "1 meal", "0.75 meals".
 */
export function weightText(weight: string | number): string {
  const meals = Number(weight);
  if (meals === 0.5) return 'half a meal';
  return meals === 1 ? '1 meal' : `${meals} meals`;
}

/** A session's defaults as My default meals reads them (B44-B46). */
interface SessionDefault {
  meal_session_id: string;
  is_on: boolean;
  home: string;
  mine: string | null;
}

/**
 * What My default meals saves (B44, B46), from the counts shown for the
 * sessions that are on. The save replaces all my own defaults, so:
 * - using the home's default, a session at the home's count is left out:
 *   it has no own default and follows the home's;
 * - not using it, every session shown is sent;
 * - a session that is off isn't shown, and keeps my own default.
 */
export function myDefaultsIn(
  sessions: SessionDefault[],
  counts: Record<string, string>,
  usesHome: boolean,
): {
  uses_home_default: boolean;
  defaults: { meal_session_id: string; own: string }[];
} {
  const defaults = sessions.flatMap(
    ({ meal_session_id, is_on, home, mine }) => {
      const own = is_on ? counts[meal_session_id] : mine;
      if (own === undefined || own === null) return [];
      const followsHome =
        is_on && usesHome && mealCount(own) === mealCount(home);
      return followsHome ? [] : [{ meal_session_id, own: mealCount(own) }];
    },
  );
  return { uses_home_default: usesHome, defaults };
}

/** A planned run (B65), as `GET /meal-entries/planned` sends it. */
interface PlannedRun {
  served_on: string;
  until: string;
  eating: boolean;
  sessions: Array<{ meal_session_id: string; own: string }>;
}

/**
 * A planned run as Plan days lists it (B66): "✗ Not eating · 27–29 Nov ·
 * Lunch, Dinner", "✓ Eating · 1–5 Dec · Lunch 2, Dinner".
 */
export function plannedText(
  run: PlannedRun,
  sessions: Array<{ id: string; name: string }>,
): string {
  const answer = run.eating ? '✓ Eating' : '✗ Not eating';
  const names = run.sessions.map(({ meal_session_id, own }) => {
    const name =
      sessions.find((session) => session.id === meal_session_id)?.name ??
      'A meal';
    const count = mealCount(own);
    return count === '0' || count === '1' ? name : `${name} ${count}`;
  });
  return `${answer} · ${daysText(run.served_on, run.until)} · ${names.join(', ')}`;
}

/**
 * A run of days, as Plan days and away days write them: "27 Nov",
 * "27–29 Nov", or "30 Nov – 2 Dec" across months.
 */
export function daysText(from: string, until: string): string {
  if (from === until) return dayMonth(from);
  if (from.slice(0, 7) === until.slice(0, 7)) {
    return `${Number(from.slice(8))}–${dayMonth(until)}`;
  }
  return `${dayMonth(from)} – ${dayMonth(until)}`;
}
