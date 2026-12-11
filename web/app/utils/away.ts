/** Words for away days (Phase 3c). */
import { dayMonth } from './dates';
import { firstName } from './meals';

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
