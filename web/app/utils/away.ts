/** Words for away days (Phase 3c). */
import { dayMonth } from './dates';
import { firstName } from './meals';
import { monthEnd } from './months';

/** Someone living in the home today, and their last away day if away. */
interface Living {
  name: string;
  away_until?: string | null;
}

/**
 * Home's "Away today" line (B4): "Away today: Maruf, until 23 Nov; Sadia,
 * until 2 Dec", by first name; none when nobody is away.
 */
export function awayTodayText(members: Living[]): string | null {
  const away = members.flatMap(({ name, away_until }) =>
    away_until ? [`${firstName(name)}, until ${dayMonth(away_until)}`] : [],
  );
  return away.length ? `Away today: ${away.join('; ')}` : null;
}

/** Why a meal was left as it was, as away days say it (B2). */
const LEFT_WORDS: Record<string, string> = {
  locked: 'closed',
  confirmed: 'confirmed',
};

/**
 * The meals away days left as they were (B2): "Lunch today was already
 * closed: ask to change."; none when nothing was left.
 */
export function awaySkippedText(
  skipped: Array<{ meal_session_id: string; reason: string }>,
  sessions: Array<{ id: string; name: string }>,
): string | null {
  if (!skipped.length) return null;
  return skipped
    .map(({ meal_session_id, reason }) => {
      const name =
        sessions.find((session) => session.id === meal_session_id)?.name ??
        'A meal';
      return `${name} today was already ${LEFT_WORDS[reason] ?? reason}: ask to change.`;
    })
    .join(' ');
}

/** Away days as a list shows them. */
interface Listed {
  id: string;
  first_day: string;
  status: string;
}

/**
 * A list of away days after a change's answer (B11): the answer's in its
 * place, latest first; cancelled ones aren't listed.
 */
export function withAway<T extends Listed>(list: T[], away: T): T[] {
  const others = list.filter(({ id }) => id !== away.id);
  const kept = away.status === 'cancelled' ? others : [...others, away];
  return kept.sort((a, b) => b.first_day.localeCompare(a.first_day));
}

/** Whether away days can change: approved ones only, not a request (B15). */
export function canChangeAway({ status }: { status: string }): boolean {
  return status === 'approved';
}

/** Whether away days can be cancelled: approved ones, or a request waiting (B15). */
export function canCancelAway({ status }: { status: string }): boolean {
  return status === 'approved' || status === 'pending';
}

/** Away days as the grid shades them. */
interface Shaded {
  id: string;
  first_day: string;
  last_day: string;
}

/** Away days as an answer gives them. */
interface Answered extends Shaded {
  membership_id: string;
  status: string;
}

/** A meal grid: its month, and each member's away days. */
interface Grid {
  month: string;
  members: Array<{ membership_id: string; away: Shaded[] }>;
}

/**
 * The grid's members after an away days answer (B20): the member's away
 * days first day first, with the answer's in place of theirs while they
 * are approved and touch the grid's month.
 */
export function gridWithAway<G extends Grid>(
  grid: G,
  away: Answered,
): Pick<G, 'members'> {
  const shown =
    away.status === 'approved' &&
    away.first_day <= monthEnd(grid.month) &&
    away.last_day >= grid.month;
  const { id, first_day, last_day } = away;
  return {
    members: grid.members.map((member) => {
      if (member.membership_id !== away.membership_id) return member;
      const others = member.away.filter((each) => each.id !== id);
      const kept = shown ? [...others, { id, first_day, last_day }] : others;
      return {
        ...member,
        away: kept.sort((a, b) => a.first_day.localeCompare(b.first_day)),
      };
    }),
  };
}
