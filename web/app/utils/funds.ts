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
 * member (the owner and managers hold every fund already), and anyone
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

/** A fund as an entry names it, or a whole one: the API says its name. */
export interface NamedFund {
  id: string;
  /** "grocery", "home", or "custom" for one the home made (Phase 5, B127). */
  kind: string;
  name: string;
}

/** The fund chosen by its id, or by its kind as Home's links name it. */
export function fundNamed<T extends NamedFund>(
  funds: readonly T[],
  asked: string,
): T | undefined {
  return funds.find(({ id, kind }) => id === asked || kind === asked);
}

/** A fund as an address names it: "home", or the id of one the home made. */
const inAddress = ({ id, kind }: NamedFund): string =>
  kind === 'custom' ? id : kind;

/** Money given from a fund, by the fund's id or its name in an address. */
export const givenFrom = (fund: string): string => `${fund}-given`;

/** Where a form opens on the money given from a fund: "home-given". */
export const givenInAddress = (fund: NamedFund): string =>
  givenFrom(inAddress(fund));

/** A fund's name within a sentence: "home fund", "New sofa". */
export function fundWords({ kind, name }: Omit<NamedFund, 'id'>): string {
  return kind === 'custom' ? name : name.toLowerCase();
}

/** A fund in a sentence: "the home fund", "New sofa"; nothing for no fund. */
export function inWords(fund: Omit<NamedFund, 'id'> | null): string {
  if (!fund) return '';
  return fund.kind === 'custom' ? fund.name : `the ${fundWords(fund)}`;
}

/** The funds with those the home made last, A to Z (Phase 5, B131). */
export function newLast<T extends NamedFund>(funds: readonly T[]): T[] {
  const isNew = ({ kind }: T) => kind === 'custom';
  return [
    ...funds.filter((fund) => !isNew(fund)),
    ...byName(funds.filter(isNew)),
  ];
}

/** The home's funds as Funds lists them: the home fund first. */
export function homeFirst<T extends NamedFund>(
  funds: readonly T[] | null,
): T[] {
  return newLast(funds ?? []).sort(
    (a, b) => Number(b.kind === 'home') - Number(a.kind === 'home'),
  );
}

/** The choice that makes a fund, after the home's own (Phase 5, B127). */
export const NEW_FUND = { value: 'new', label: '+ New fund' } as const;
export const NO_FUND_NAME = 'Name the new fund.';

/**
 * Who can get a new fund's first money (Phase 5, B127): the owner and the
 * managers, who hold every fund. It has no keepers yet.
 */
export function newFundHolders<T extends { role: string }>(
  funds: ReadonlyArray<{ holders: readonly T[] }>,
): T[] {
  return (funds[0]?.holders ?? []).filter(({ role }) => role !== 'keeper');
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
 * Why a holder has a fund's cash, on its card (Phase 5, B62), and while some
 * of it waits, what is free (B140): "manager", or "fund keeper · ৳3,000 free
 * to use · ৳1,000 waiting for Rabbi".
 */
export function holderNote(holder: {
  role: string;
  can_spend: string;
  locked: string;
  handing_to: ReadonlyArray<{ name: string }>;
}): string {
  const role = holderRoleText(holder.role).toLowerCase();
  if (isNone(holder.locked)) return role;
  const names = namesText(
    holder.handing_to.map((each) => firstName(each.name)),
  );
  return `${role} · ${formatTaka(holder.can_spend)} free to use · ${formatTaka(holder.locked)} waiting for ${names}`;
}

/**
 * Who has a new fund's cash, on its line (Phase 5, B155): "you hold ৳3,000",
 * else everyone who holds some or was given some, "Hijam and Maruf hold it";
 * nothing when nobody has any.
 */
export function whoHoldsText(
  fund: {
    holders: ReadonlyArray<{ id: string; name: string; cash: string }>;
    with_shoppers: ReadonlyArray<{ id: string; name: string; left: string }>;
  },
  myId: string,
): string {
  const having = [
    ...fund.holders.filter(({ cash }) => !isNone(cash)),
    ...fund.with_shoppers.map((each) => ({ ...each, cash: each.left })),
  ];
  const mine = having.find(({ id }) => id === myId);
  if (mine) return `you hold ${formatTaka(mine.cash)}`;
  // Someone who holds some may have been given some too.
  const names = new Map(having.map(({ id, name }) => [id, firstName(name)]));
  if (names.size === 0) return '';
  return `${namesText([...names.values()])} ${names.size > 1 ? 'hold' : 'holds'} it`;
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

/** The cash I hold of a fund and can move: "0" for none. */
const canSpendOf = (
  fund:
    { holders: ReadonlyArray<{ id: string; can_spend: string }> } | undefined,
  myId: string,
): string => heldBy(fund, myId)?.can_spend ?? '0';

/**
 * What I can move of a fund: "You hold ৳3,120 of the home fund.", with what
 * a handover locks left out (B30).
 */
export function holdText(
  fund:
    | (NamedFund & {
        holders: ReadonlyArray<{ id: string; can_spend: string }>;
      })
    | undefined,
  myId: string,
): string {
  return `You hold ${formatTaka(canSpendOf(fund, myId))} of ${inWords(fund ?? null)}.`;
}

/** The funds I hold cash of, with what a handover locks left out. */
export function fundsIHold<
  T extends NamedFund & {
    holders: ReadonlyArray<{ id: string; can_spend: string }>;
  },
>(funds: readonly T[], myId: string): T[] {
  return funds.filter((fund) => !isNone(canSpendOf(fund, myId)));
}

/** A fund to choose: "Home fund · you hold ৳3,000" (Phase 5, B142). */
export function heldChoice(
  fund: Parameters<typeof canSpendOf>[0] & NamedFund,
  myId: string,
): { value: string; label: string } {
  const held = formatTaka(canSpendOf(fund, myId));
  return { value: fund.id, label: `${fund.name} · you hold ${held}` };
}

/** Money I can hand over: cash I hold of a fund, or was given from it. */
export interface HandSource<T> {
  /** Its fund's id, or that with "-given" for money given to me. */
  value: string;
  /** What a link calls it: "home", "home-given", a new fund's id. */
  link: string;
  label: string;
  fund: T;
  given: boolean;
  /** What I can hand over of it, as the API sends it. */
  amount: string;
}

/**
 * What I can hand over or back (Phase 5, B70), the home fund first: the
 * cash of each fund I hold, and money given to me that isn't spent.
 */
export function handSources<
  T extends NamedFund & {
    holders: ReadonlyArray<{ id: string; can_spend: string }>;
    with_shoppers: ReadonlyArray<{ id: string; can_spend: string }>;
  },
>(funds: readonly T[] | null, myId: string): Array<HandSource<T>> {
  const sources: Array<HandSource<T>> = [];
  for (const fund of homeFirst(funds)) {
    const { id: fundId, name } = fund;
    const held = fund.holders.find(({ id }) => id === myId);
    if (held) {
      sources.push({
        value: fundId,
        link: inAddress(fund),
        label: name,
        fund,
        given: false,
        amount: held.can_spend,
      });
    }
    const given = fund.with_shoppers.find(({ id }) => id === myId);
    if (given && !isNone(given.can_spend)) {
      sources.push({
        value: givenFrom(fundId),
        link: givenInAddress(fund),
        label: `${name} money given to you`,
        fund,
        given: true,
        amount: given.can_spend,
      });
    }
  }
  return sources;
}

/**
 * A row of the grocery fund's in and out in words (B24, B29; Phase 5, B121,
 * B150): money put in, what was bought, or "Given for groceries · spent ৳450"
 * with "৳50 left" or Settled.
 */
export function inOutWords(row: {
  kind: string;
  what: string | null;
  amount: string;
  left: string | null;
}): { what: string; amount: string } {
  if (row.kind === 'put_in') {
    return { what: 'Money put in', amount: takaIn(row.amount) };
  }
  if (row.kind === 'given') {
    const left = row.left ?? '0';
    return {
      what: `Given for ${row.what ?? 'groceries'} · spent ${formatTaka(row.amount)}`,
      amount: isNone(left) ? 'Settled' : `${formatTaka(left)} left`,
    };
  }
  return { what: row.what ?? '', amount: takaOut(row.amount) };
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
  with_shoppers: readonly { name: string }[];
  with_shoppers_total: string;
}): { amount: string; names: string } | null {
  if (fund.with_shoppers.length === 0) return null;
  return {
    amount: formatTaka(fund.with_shoppers_total),
    names: namesText(fund.with_shoppers.map((each) => firstName(each.name))),
  };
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
  member: { not_spent: boolean } & Parameters<typeof givenFor>[0],
): string {
  const words = `for ${givenFor(member)}`;
  return member.not_spent ? `${words}, not spent` : words;
}

/** A hand-back waiting for its holder: "৳80 handing back · waiting" (B28). */
export function handingBackText(amount: string): string {
  return `${formatTaka(amount)} handing back · waiting`;
}

/**
 * Who holds the home fund, for its stat card on Home (B36, B56): "Rabbi ৳200 · Maruf ৳100", or "No payments yet" while nobody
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
