import { formatTaka } from './money';
import { byName, firstName } from './names';

interface Person {
  id: string;
  name: string;
}

interface Candidate extends Person {
  role: string;
  status: string;
}

/**
 * Who a fund's keeper chips offer, A to Z: the current members whose role is
 * member (the owner and managers hold both funds already), and anyone
 * keeping it now.
 */
export function keeperChoices(
  keepers: readonly Person[],
  members: readonly Candidate[],
): Person[] {
  const offered = members
    .filter((each) => each.status === 'active' && each.role === 'member')
    .map(({ id, name }) => ({ id, name }));
  const missing = keepers.filter(
    (keeper) => !offered.some((each) => each.id === keeper.id),
  );
  return byName([...offered, ...missing]);
}

/** Whether two lists of ids hold the same people, in any order. */
export function sameIds(a: readonly string[], b: readonly string[]): boolean {
  return a.length === b.length && a.every((id) => b.includes(id));
}

/**
 * Under Put money in: who confirms it, by who got it (B16, B17). Money the
 * person looking got is theirs to confirm, so it is saved right away.
 */
export function moneyInConfirmsText(
  holder: { id: string; name: string } | undefined,
  myId: string,
): string {
  if (!holder) return 'The one who got it confirms it before it counts.';
  if (holder.id === myId) return 'Saved right away: you got it.';
  return `${firstName(holder.name)} confirms it before it counts.`;
}

/** One of the home's funds, by kind: 'grocery' or 'home'. */
export function fundOf<T extends { kind: string }>(
  funds: readonly T[] | null | undefined,
  kind: string,
): T | undefined {
  return funds?.find((fund) => fund.kind === kind);
}

const ROLE_WORDS: Record<string, string> = {
  owner: 'Owner',
  manager: 'Manager',
  keeper: 'Fund keeper',
};

/** Why someone holds a fund, under Who holds the funds (B23). */
export function holderRoleText(role: string): string {
  return ROLE_WORDS[role] ?? role;
}

/** Money into a fund: "+৳2,000". */
export const takaIn = (amount: string): string => `+${formatTaka(amount)}`;

/** Money out of a fund: "−৳620". */
export const takaOut = (amount: string): string => `−${formatTaka(amount)}`;

/** Me among a fund's holders, with the cash I hold, if I hold it (B24). */
export function heldBy<T extends { id: string }>(
  fund: { holders: readonly T[] } | undefined,
  myId: string,
): T | undefined {
  return fund?.holders.find((each) => each.id === myId);
}

interface Moved {
  id: string;
  occurred_on: string;
  member: { name: string };
  amount: string;
  shared_part: string;
  note: string | null;
}

/** A row of a fund's in and out on Home. */
export interface InOutRow {
  id: string;
  occurred_on: string;
  what: string;
  who: string;
  amount: string;
  /** Money put in, rather than spent. */
  isIn: boolean;
}

/**
 * A fund's money in and out in its month, latest first (B24); on the same
 * day, spends come before money put in.
 */
export function inAndOut(fund: {
  put_in: readonly Moved[];
  spent: readonly Moved[];
}): InOutRow[] {
  const row = (entry: Moved, isIn: boolean): InOutRow => ({
    id: entry.id,
    occurred_on: entry.occurred_on,
    what: isIn ? 'Money put in' : (entry.note ?? ''),
    who: firstName(entry.member.name),
    amount: isIn ? takaIn(entry.amount) : takaOut(entry.shared_part),
    isIn,
  });
  return [
    ...fund.spent.map((entry) => row(entry, false)),
    ...fund.put_in.map((entry) => row(entry, true)),
  ].sort((a, b) => b.occurred_on.localeCompare(a.occurred_on));
}
