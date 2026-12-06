/** One person's meals in a session, as the API sends them. */
interface MealCount {
  meal_session_id: string;
  own: string;
  guests: string;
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

/**
 * The count after pressing − (`-1`) or + (`1`): half a meal each way,
 * from 0 up to `most` (1 for your own meals). Counted in halves, which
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
 * The sessions on and off, as Home rules shows them to those who can't
 * change them (B30): "On: Lunch, Dinner · Off: Breakfast".
 */
export function onOffText(
  sessions: Array<{ kind: string; is_on: boolean }>,
): string {
  const names = (on: boolean) =>
    sessions
      .filter((each) => each.is_on === on)
      .map((each) => sessionName(each.kind))
      .join(', ');
  const off = names(false);
  return off ? `On: ${names(true)} · Off: ${off}` : `On: ${names(true)}`;
}
