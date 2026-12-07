/** One person's meals in a session, as the API sends them. */
interface MealCount {
  meal_session_id: string;
  own: string;
  guests: string;
  /** "✓ I'm eating" (B43): today's meals only, not the grid. */
  sure?: boolean;
  /** Nothing set for the date: a default counts (B44). */
  is_default?: boolean;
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

/** A session's name as the design writes it: `lunch` is "Lunch". */
export function sessionName(kind: string): string {
  return kind.charAt(0).toUpperCase() + kind.slice(1);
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
export function columnName(name: string, kind: string): string {
  return `${firstName(name)} ${kind.charAt(0).toUpperCase()}`;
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

/** Every home's meal sessions, in the order of the day (FR-106). */
const KINDS = ['breakfast', 'lunch', 'dinner'];

/**
 * The sessions on, and those off, as the Meals note names them: "Lunch,
 * Dinner (Breakfast off)". A session not in the grid is off.
 */
export function sessionsText(
  sessions: Array<{ kind: string; is_on: boolean }>,
): string {
  const on = KINDS.filter((kind) =>
    sessions.some((each) => each.kind === kind && each.is_on),
  );
  const off = KINDS.filter((kind) => !on.includes(kind));
  const names = (kinds: string[]) => kinds.map(sessionName).join(', ');
  return off.length ? `${names(on)} (${names(off)} off)` : names(on);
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
