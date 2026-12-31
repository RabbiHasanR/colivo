import { formatDate } from './dates';
import { isCorrection } from './entries';
import { fundWords, inWords, type NamedFund } from './funds';
import { formatTaka } from './money';
import { firstName } from './names';
import { methodText, purposeText } from './payments';

interface Person {
  id: string;
  name: string;
}

/** Money that moved, as these helpers need it. */
interface Move {
  id: string;
  kind: string;
  occurred_on: string;
  member: Person;
  holder: Person | null;
  shared_from: string | null;
  fund: NamedFund | null;
  to_fund: NamedFund | null;
  paid_for: string | null;
  bill_name: string | null;
  original_id: string | null;
}

/** The kinds of money that stays with someone at home. */
const MOVES = ['fund_in', 'give', 'handover', 'refund'];

/**
 * Whether an entry is money still in someone's hands, as Funds lists it:
 * put in, given, handed over, handed back or refunded. Expenses and their
 * returns aren't (Phase 5, B63).
 */
export function isMove(entry: { kind: string }): boolean {
  return MOVES.includes(entry.kind);
}

/**
 * The money that moved, latest first (B63): the month's as far as it is
 * loaded, and what still waits from any other month, once the list reaches
 * its day (B106). A correction that waits is said on the entry it corrects.
 */
export function movesOf<T extends Move>(
  month: { entries: readonly T[]; next_cursor: string | null } | null,
  waiting: readonly T[],
): T[] {
  const moves = month?.entries.filter(isMove) ?? [];
  // No older day is reached while more rows are to come.
  const reached = month?.next_cursor ? (moves.at(-1)?.occurred_on ?? '') : '';
  const others = waiting.filter(
    (entry) =>
      !isCorrection(entry) &&
      entry.occurred_on > reached &&
      !moves.some((each) => each.id === entry.id),
  );
  return [...moves, ...others].sort((a, b) =>
    b.occurred_on.localeCompare(a.occurred_on),
  );
}

/** Funds' filters (Phase 5, B105): a fund's id or 'all', and a person or ''. */
export interface MoveFilters {
  fund: string;
  person: string;
}

export const EVERY_MOVE: MoveFilters = { fund: 'all', person: '' };

/** The moves the filters keep, in their order (B63). */
export function keptMoves<T extends Move>(
  moves: readonly T[],
  { fund, person }: MoveFilters,
): T[] {
  return moves.filter((move) => {
    const { from, to } = moveBetween(move);
    return (
      (fund === 'all' || move.fund?.id === fund || move.to_fund?.id === fund) &&
      (!person || from.id === person || to.id === person)
    );
  });
}

/** What a move was: "Rent", "Given for Plumber", "Handed back" (B63). */
export function moveText(entry: Move): string {
  if (entry.kind === 'give') {
    return `Given for ${entry.bill_name ?? 'groceries'}`;
  }
  if (entry.kind === 'refund') return 'Refund';
  if (entry.kind === 'fund_in') {
    return entry.paid_for ? purposeText(entry) : 'Put in';
  }
  if (entry.to_fund) return `Moved to ${inWords(entry.to_fund)}`;
  return entry.shared_from === 'given' ? 'Handed back' : 'Handed over';
}

/**
 * Who had the money before and after. Whoever holds a fund's cash is the
 * entry's holder: they get what is put in and handed over, and pay out what
 * is given and refunded.
 */
export function moveBetween(entry: Pick<Move, 'kind' | 'member' | 'holder'>): {
  from: Person;
  to: Person;
} {
  const { member } = entry;
  const holder = entry.holder ?? member;
  return entry.kind === 'give' || entry.kind === 'refund'
    ? { from: holder, to: member }
    : { from: member, to: holder };
}

/** A move between two funds: "from the home fund to New sofa" (B139, B141). */
function betweenFunds({ fund, to_fund }: Pick<Move, 'fund' | 'to_fund'>) {
  return `from ${inWords(fund)} to ${inWords(to_fund)}`;
}

/**
 * What Funds says once money is saved (B64): "৳800 is waiting for Maruf to
 * confirm."; when nobody has to, "৳1,000 moved from the home fund to New
 * sofa." (B139) or "৳2,000 is now in your cash.".
 */
export function moveSavedText(
  saved: Pick<Move, 'fund' | 'to_fund'> & {
    amount: string;
    waiting_for: { name: string } | null;
  },
): string {
  const amount = formatTaka(saved.amount);
  if (saved.waiting_for) {
    return `${amount} is waiting for ${firstName(saved.waiting_for.name)} to confirm.`;
  }
  if (saved.to_fund) return `${amount} moved ${betweenFunds(saved)}.`;
  return `${amount} is now in your cash.`;
}

/**
 * A move's facts on its page: "12 Dec 2026 · from Rabbi to Maruf · home
 * fund · bKash · Transaction ID 8F3K2Q" (B63), or, between funds, "12 Dec
 * 2026 · from the home fund to New sofa · Rabbi keeps it" (B141).
 */
export function moveFactsText(
  entry: Move & { method: string | null; transaction_ref: string | null },
): string {
  const { from, to } = moveBetween(entry);
  const people = `from ${firstName(from.name)} to ${firstName(to.name)}`;
  if (entry.to_fund) {
    return [
      formatDate(entry.occurred_on),
      betweenFunds(entry),
      from.id === to.id ? `${firstName(to.name)} keeps it` : people,
    ].join(' · ');
  }
  return [
    formatDate(entry.occurred_on),
    people,
    entry.fund && fundWords(entry.fund),
    entry.method && methodText(entry.method),
    entry.transaction_ref && `Transaction ID ${entry.transaction_ref}`,
  ]
    .filter(Boolean)
    .join(' · ');
}
