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
