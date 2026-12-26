import { dayMonth } from './dates';
import { itemsText } from './entries';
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
 * Under Put money in: who confirms it, by whose money it is and who got it
 * (B16, B17). Money the person looking got is theirs to confirm, so it is
 * saved right away; someone else's is theirs to confirm first (B68), once
 * when they also got it (B69).
 */
export function moneyInConfirmsText(
  giver: { id: string; name: string } | undefined,
  holder: { id: string; name: string } | undefined,
  myId: string,
): string {
  if (!holder) return 'The one who got it confirms it before it counts.';
  if (holder.id === myId) return 'Saved right away: you got it.';
  if (giver && giver.id !== myId && giver.id !== holder.id) {
    return `${firstName(giver.name)} confirms it first, then ${firstName(holder.name)}.`;
  }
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

/** A fund in words: "home fund", "grocery fund". */
export function fundWords(kind: string | null): string {
  return kind === 'home' ? 'home fund' : 'grocery fund';
}

/** A fund's name: "Home fund", "Grocery fund". */
export function fundName(kind: string | null): string {
  return kind === 'home' ? 'Home fund' : 'Grocery fund';
}

/** The home's funds as Funds lists them: the home fund first. */
export function homeFirst<T extends { kind: string }>(
  funds: readonly T[] | null,
): T[] {
  return [...(funds ?? [])].sort(
    (a, b) => Number(b.kind === 'home') - Number(a.kind === 'home'),
  );
}

/** Why someone holds a fund, under Who holds the funds (B23). */
export function holderRoleText(role: string): string {
  return ROLE_WORDS[role] ?? role;
}

/** A fund's holder to choose: "Me · owner", "Hijam Shusil · manager". */
export function holderChoice(
  holder: { id: string; name: string; role: string },
  myId: string,
): { value: string; label: string } {
  const name = holder.id === myId ? 'Me' : holder.name;
  const role = holderRoleText(holder.role).toLowerCase();
  return { value: holder.id, label: `${name} · ${role}` };
}

/**
 * Who holds the funds: why someone holds a fund, and their handover
 * waiting, "Fund keeper · handing ৳1,000 to Rabbi, waiting" (B30).
 */
export function holderText(holder: {
  role: string;
  locked: string;
  handing_to: ReadonlyArray<{ name: string }>;
}): string {
  const role = holderRoleText(holder.role);
  if (isNone(holder.locked)) return role;
  const names = namesText(
    holder.handing_to.map((each) => firstName(each.name)),
  );
  return `${role} · handing ${formatTaka(holder.locked)} to ${names}, waiting`;
}

/**
 * Why a holder has a fund's cash, on its card (Phase 5, B62): "manager",
 * or "fund keeper · handing ৳1,000 to Rabbi, waiting".
 */
export function holderNote(holder: Parameters<typeof holderText>[0]): string {
  const [role = '', ...handing] = holderText(holder).split(' · ');
  return [role.toLowerCase(), ...handing].join(' · ');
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

/**
 * What I can move of a fund: "You hold ৳3,120 of the home fund.", with what
 * a handover locks left out (B30).
 */
export function holdText(
  fund:
    | {
        kind: string;
        holders: ReadonlyArray<{ id: string; can_spend: string }>;
      }
    | undefined,
  myId: string,
): string {
  const mine = heldBy(fund, myId)?.can_spend ?? '0';
  return `You hold ${formatTaka(mine)} of the ${fundWords(fund?.kind ?? null)}.`;
}

/** Money I can hand over: cash I hold of a fund, or was given from it. */
export interface HandSource {
  /** "home" or "grocery"; "home-given" or "grocery-given" for money given. */
  value: string;
  label: string;
  kind: string;
  given: boolean;
  /** What I can hand over of it, as the API sends it. */
  amount: string;
}

/**
 * What I can hand over or back (Phase 5, B70), the home fund first: the
 * cash of each fund I hold, and money given to me that isn't spent.
 */
export function handSources(
  funds: ReadonlyArray<{
    kind: string;
    holders: ReadonlyArray<{ id: string; can_spend: string }>;
    with_shoppers: ReadonlyArray<{ id: string; can_spend: string }>;
  }> | null,
  myId: string,
): HandSource[] {
  const sources: HandSource[] = [];
  for (const { kind, holders, with_shoppers } of homeFirst(funds)) {
    const held = holders.find(({ id }) => id === myId);
    if (held) {
      const amount = held.can_spend;
      const label = fundName(kind);
      sources.push({ value: kind, label, kind, given: false, amount });
    }
    const given = with_shoppers.find(({ id }) => id === myId);
    if (given && !isNone(given.can_spend)) {
      const amount = given.can_spend;
      const label =
        kind === 'home'
          ? 'Home fund money given to you'
          : 'Grocery money given to you';
      sources.push({
        value: `${kind}-given`,
        label,
        kind,
        given: true,
        amount,
      });
    }
  }
  return sources;
}

interface Moved {
  id: string;
  occurred_on: string;
  member: { name: string };
  amount: string;
  shared_part: string;
  note: string | null;
  lines: ReadonlyArray<{ name: string }>;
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
 * day, spends come before money put in, then the money given that day
 * (B29): "Given for groceries · spent ৳450", Settled or "৳50 left".
 */
export function inAndOut(fund: {
  put_in: readonly Moved[];
  spent: readonly Moved[];
  with_shoppers: readonly (Given & { id: string; name: string })[];
}): InOutRow[] {
  const row = (entry: Moved, isIn: boolean): InOutRow => ({
    id: entry.id,
    occurred_on: entry.occurred_on,
    what: isIn ? 'Money put in' : itemsText(entry),
    who: firstName(entry.member.name),
    amount: isIn ? takaIn(entry.amount) : takaOut(entry.shared_part),
    isIn,
  });
  const given: InOutRow[] = [];
  for (const shopper of fund.with_shoppers) {
    // Given in an earlier month: nothing moved this month.
    if (!shopper.given_on) continue;
    given.push({
      id: shopper.id,
      occurred_on: shopper.given_on,
      what: `Given for groceries · spent ${formatTaka(shopper.spent)}`,
      who: firstName(shopper.name),
      amount: isNone(shopper.left)
        ? 'Settled'
        : `${formatTaka(shopper.left)} left`,
      isIn: false,
    });
  }
  return [
    ...fund.spent.map((entry) => row(entry, false)),
    ...fund.put_in.map((entry) => row(entry, true)),
    ...given,
  ].sort((a, b) => b.occurred_on.localeCompare(a.occurred_on));
}

/** Whether an amount the API sends ("0.00") is no money at all. */
export const isNone = (amount: string): boolean => /^0+(\.0+)?$/.test(amount);

/** Names in a sentence: "Maruf", "Maruf and Rabbi", "Babu, Maruf and Rabbi". */
export function namesText(names: readonly string[]): string {
  if (names.length < 2) return names[0] ?? '';
  return `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`;
}

/**
 * The grocery money with shoppers now (B29), "৳500 … Maruf": the amount
 * and their first names; none when nobody has any.
 */
export function withShoppers(fund: {
  with_shoppers: readonly { name: string; left: string }[];
  with_shoppers_total: string;
}): { amount: string; names: string } | null {
  const out = fund.with_shoppers.filter((each) => !isNone(each.left));
  if (out.length === 0) return null;
  return {
    amount: formatTaka(fund.with_shoppers_total),
    names: namesText(out.map((each) => firstName(each.name))),
  };
}

/** Grocery money given to a shopper, as the funds list it (B29). */
interface Given {
  given: string;
  given_on: string | null;
  spent: string;
  spent_waiting: boolean;
  left: string;
  handing_back: string;
}

/**
 * Who holds the funds: a shopper's row, "Given for groceries, not spent",
 * or for home fund money its bill, "Given for Cook" (Phase 5, B27).
 */
export function shopperRoleText(
  shopper: Given & { bill?: { name: string } | null },
): string {
  const given = `Given for ${shopper.bill?.name ?? 'groceries'}`;
  return isNone(shopper.spent) ? `${given}, not spent` : given;
}

/** What money given is for: its bill, its words, or groceries (Phase 5, B62). */
export function givenFor(member: {
  bill?: { name: string } | null;
  given_for?: string | null;
}): string {
  return member.bill?.name ?? member.given_for ?? 'groceries';
}

/** A member's row on a fund's card: "for Plumber", "for groceries, not spent". */
export function givenForNote(
  member: { spent: string } & Parameters<typeof givenFor>[0],
): string {
  const words = `for ${givenFor(member)}`;
  return isNone(member.spent) ? `${words}, not spent` : words;
}

/** With shoppers' Given: "৳500 · 11 Dec", the month's latest give day. */
export function givenText(shopper: Given): string {
  const amount = formatTaka(shopper.given);
  return shopper.given_on
    ? `${amount} · ${dayMonth(shopper.given_on)}`
    : amount;
}

/** With shoppers' Spent: "৳450 (waiting)" while a spend waits. */
export function shopperSpentText(shopper: Given): string {
  const amount = formatTaka(shopper.spent);
  return shopper.spent_waiting ? `${amount} (waiting)` : amount;
}

/** With shoppers' Left: the money left, or Settled with none. */
export function leftText(shopper: Given): string {
  return isNone(shopper.left) ? 'Settled' : formatTaka(shopper.left);
}

/** A hand-back waiting for its holder: "৳80 handing back · waiting" (B28). */
export function handingBackText(amount: string): string {
  return `${formatTaka(amount)} handing back · waiting`;
}

/**
 * Who holds the home fund, for its stat card on Home and the Funds tab
 * (B36, B56): "Rabbi ৳200 · Maruf ৳100", or "No payments yet" while nobody
 * holds any.
 */
export function homeFundNote(
  fund: { holders: Array<{ name: string; cash: string }> } | undefined,
): string {
  const holders = (fund?.holders ?? []).filter((each) => !isNone(each.cash));
  if (!holders.length) return 'No payments yet';
  return holders
    .map((each) => `${firstName(each.name)} ${formatTaka(each.cash)}`)
    .join(' · ');
}
