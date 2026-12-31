import { dayMonth } from './dates';
import {
  fundWords,
  givenFrom,
  givenInAddress,
  inWords,
  isNone,
  newLast,
  type NamedFund,
} from './funds';
import { formatTaka } from './money';
import { byName, firstName } from './names';
import { methodText, paidForText, purposeText } from './payments';

/** An entry as these helpers need it. */
interface Dated {
  occurred_on: string;
}

/**
 * Where a newly saved entry goes in a month's list, latest first as the API
 * lists them: before the first entry dated on or before it, since it was
 * made last.
 */
export function placeOf(entry: Dated, entries: readonly Dated[]): number {
  const index = entries.findIndex(
    (each) => each.occurred_on <= entry.occurred_on,
  );
  return index === -1 ? entries.length : index;
}

/**
 * Paid from, for the buyer's own pocket: "My pocket" when the buyer is the
 * person looking, else "Their pocket" (B1, B6).
 */
export function pocketText(mine: boolean): string {
  return mine ? 'My pocket' : 'Their pocket';
}

/** What a payer can spend: the open funds, and their money of each (B147). */
export interface Spendable {
  funds: readonly NamedFund[];
  /** The funds they have some of: cash they hold, and money given to them. */
  cash: ReadonlyArray<{ fund_id: string; held: string; given: string }>;
}

/** What a member can spend of the open funds, from who can pay. */
export const spendableOf = (
  whoCanPay:
    | {
        funds: Spendable['funds'];
        members: ReadonlyArray<{ id: string; cash: Spendable['cash'] }>;
      }
    | undefined,
  memberId: string,
): Spendable => ({
  funds: whoCanPay?.funds ?? [],
  cash: whoCanPay?.members.find(({ id }) => id === memberId)?.cash ?? [],
});

/** Shared money an expense can be paid from: a fund's cash, held or given. */
interface Source {
  /** What Paid from calls it: the fund's id, or that with "-given". */
  value: string;
  /** What a link that opens the form calls it: "grocery", "home-given". */
  link: string;
  name: string;
  amount: string;
}

/**
 * The shared money a payer can choose (Phase 5, B147): the grocery fund and
 * the home fund, whatever they hold, each new fund they hold cash of, then
 * the money given to them from each fund.
 */
function sourcesOf({ funds, cash }: Spendable): Source[] {
  const of = (fund: NamedFund) =>
    cash.find(({ fund_id }) => fund_id === fund.id);
  const held = funds
    .map((fund) => ({
      value: fund.id,
      link: fund.kind,
      name: sourceWords(fund, false),
      amount: of(fund)?.held ?? '0',
    }))
    .filter(({ link, amount }) => link !== 'custom' || !isNone(amount));
  const given = funds
    .map((fund) => ({
      value: givenFrom(fund.id),
      link: givenInAddress(fund),
      name: sourceWords(fund, true),
      amount: of(fund)?.given ?? '0',
    }))
    .filter(({ amount }) => !isNone(amount));
  return [...held, ...given];
}

/** What a payer can spend of the source chosen in Paid from. */
export const canSpendFrom = (
  source: string,
  spendable: Spendable,
): string | undefined =>
  sourcesOf(spendable).find(({ value }) => value === source)?.amount;

/**
 * Paid from's choices for a payer: their pocket, then the shared money it
 * may be, with what they can spend of each. One with nothing to spend is
 * listed but can't be chosen (Phase 4, B59).
 */
export function paidFromOptions(
  mine: boolean,
  spendable: Spendable,
): Array<{ value: string; label: string; link?: string; disabled?: boolean }> {
  return [
    { value: 'pocket', label: pocketText(mine) },
    ...sourcesOf(spendable).map(({ value, link, name, amount }) =>
      isNone(amount)
        ? { value, link, label: `${name} (৳0 to spend)`, disabled: true }
        : { value, link, label: `${name} (${formatTaka(amount)})` },
    ),
  ];
}

/** Paid from as the API is sent it: whose money, and its fund (B144, B145). */
export function paidFromFields(source: string): {
  paid_from: 'pocket' | 'held' | 'given';
  fund_id?: string;
} {
  if (source === 'pocket') return { paid_from: 'pocket' };
  const [fund_id = '', given] = source.split(/-(?=given$)/);
  return { paid_from: given ? 'given' : 'held', fund_id };
}

/**
 * Where Paid from starts: the money the form was opened from, while there is
 * some to spend, else the pocket.
 */
export function startingSource(
  from: string | null | undefined,
  choices: ReturnType<typeof paidFromOptions>,
): string {
  const isAsked = ({ value, link }: { value: string; link?: string }) =>
    value === from || link === from;
  const start = choices.find((each) => isAsked(each) && !each.disabled);
  return start?.value ?? 'pocket';
}

/** Whether `value` is still one of a drop-down's `choices` (Phase 5, B94). */
export function isOffered(
  choices: ReadonlyArray<{ value: string }>,
  value: string,
): boolean {
  return choices.some((each) => each.value === value);
}

/** Under a fund's part: what it can be, and what pays the rest (B61). */
export function partHint(mine: boolean, cash: string | undefined): string {
  const [who, whose] = mine ? ['you', 'your'] : ['they', 'their'];
  return `Up to ${formatTaka(cash ?? '0')}. Leave empty to use all ${who} can. Anything above it comes from ${whose} pocket.`;
}

/** Who paid?: me first, then the others A to Z. */
export function payerOptions(
  members: ReadonlyArray<{ id: string; name: string }>,
  myId: string,
): Array<{ value: string; label: string }> {
  const me = members.filter((each) => each.id === myId);
  const others = members.filter((each) => each.id !== myId);
  return [...me, ...byName(others)].map(({ id, name }) => ({
    value: id,
    label: name,
  }));
}

/** Under Save groceries: who confirms the entry, by the saver's role (FR-75). */
export function whoConfirmsText(role: string | undefined): string {
  if (role === 'owner') return 'As the owner your entry is saved right away.';
  if (role === 'manager') {
    return 'As a manager your entry is saved right away.';
  }
  return 'The owner or a manager confirms it before it counts.';
}

/**
 * Whose turn it is to confirm money put in, given or handed over (B67):
 * "Waiting for Maruf", or "Waiting for you" when it is mine.
 */
export function waitingForText(entry: {
  waiting_for: { name: string } | null;
  can_confirm: boolean;
}): string {
  if (entry.can_confirm) return 'Waiting for you';
  return `Waiting for ${firstName(entry.waiting_for?.name ?? '')}`;
}

/** Whether money put in waits for the member whose money it is (B68). */
function waitsForItsMember(entry: {
  kind: string;
  member: { id: string };
  waiting_for: { id: string } | null;
}): boolean {
  return entry.kind === 'fund_in' && entry.waiting_for?.id === entry.member.id;
}

/**
 * A later version of groceries, money put in or a bill paid (Phase 5,
 * B39); a return names its entry too, but isn't one.
 */
export function isCorrection(entry: {
  kind: string;
  original_id?: string | null;
}): boolean {
  return Boolean(entry.original_id) && entry.kind !== 'return';
}

/** "৳340 → ৳430", or just the amount when a correction keeps it. */
function amountChange(entry: {
  amount: string;
  previous_amount?: string | null;
}): string {
  const { amount, previous_amount: before } = entry;
  return before && before !== amount
    ? `${formatTaka(before)} → ${formatTaka(amount)}`
    : formatTaka(amount);
}

/** What a correction is of: the items, a bill's name, "Rent". */
function correctedText(entry: Parameters<typeof waitingText>[0]): string {
  return entry.kind === 'grocery' ? itemsText(entry) : purposeText(entry);
}

/**
 * A waiting entry on Needs you and Funds: "Maruf · ৳450 · Potatoes, onions,
 * eggs" (B3); money put in, "Maruf put ৳2,000 in the grocery fund" (B18), or a
 * payment, "Maruf paid you ৳3,887.50 · Rent" (Phase 5 B2), or "Hijam Shusil
 * recorded ৳1,000 you put in the grocery fund" while it asks me about my
 * own (B68); money given, "Hijam Shusil gave you ৳500 for
 * groceries" or "Rabbi Hasan gave you ৳1,500 · Cook" (Phase 5 B23), or who
 * got it when that isn't me (B65); a hand-back, "Maruf hands back ৳80 of grocery money" (B28); a handover,
 * "Hijam Shusil hands over ৳1,000 of the home fund" (B30), or a move,
 * "Rabbi Hasan moves ৳300 from the grocery fund to the home fund" (B31); a
 * bill paid, "Hijam Shusil paid ৳1,000 · Cook" (Phase 5 B16); a refund,
 * "Did you get ৳2,000 back? · Refund from Rabbi", or "Rabbi Hasan refunds
 * Hijam Shusil ৳2,000" when it isn't mine to confirm (Phase 5 B48); a
 * correction, 'Maruf sent a correction "Eggs, bread" ৳340 → ৳430' (B39); an
 * expense in parts, "Fish ৳150 · paid by 2 people" (Phase 5 B164).
 */
export function waitingText(entry: {
  kind: string;
  member: { id: string; name: string };
  holder: { name: string } | null;
  created_by: string;
  waiting_for: { id: string } | null;
  can_confirm: boolean;
  amount: string;
  note: string | null;
  lines: ReadonlyArray<{ name: string }>;
  shared_from: string | null;
  fund: NamedFund | null;
  to_fund: NamedFund | null;
  paid_for?: string | null;
  bill_name: string | null;
  bill?: { name: string } | null;
  split?: (Parameters<typeof splitText>[0] & { amount: string }) | null;
  original_kind?: string | null;
  returned?: string | null;
  original_id?: string | null;
  previous_amount?: string | null;
}): string {
  const { name } = entry.member;
  const amount = formatTaka(entry.amount);
  if (isCorrection(entry)) {
    return `${entry.created_by} sent a correction "${correctedText(entry)}" ${amountChange(entry)}`;
  }
  if (entry.split) {
    const { split } = entry;
    return `${expenseName(entry)} ${formatTaka(split.amount)} · ${splitText(split)}`;
  }
  if (entry.kind === 'return') {
    const of = entry.original_kind === 'bill' ? 'a bill' : 'groceries';
    return `${name} returned ${formatTaka(entry.returned ?? '0')} of ${of} · ${amount} back`;
  }
  if (waitsForItsMember(entry)) {
    return `${entry.created_by} recorded ${amount} you put in ${inWords(entry.fund)}`;
  }
  if (entry.kind === 'give') {
    const shopper = entry.can_confirm ? 'you' : name;
    const given = `${entry.holder?.name} gave ${shopper} ${amount}`;
    return entry.bill_name
      ? `${given} · ${entry.bill_name}`
      : `${given} for groceries`;
  }
  if (entry.kind === 'refund') {
    const payer = entry.holder?.name ?? '';
    return entry.can_confirm
      ? `Did you get ${amount} back? · Refund from ${firstName(payer)}`
      : `${payer} refunds ${name} ${amount}`;
  }
  if (entry.kind === 'bill') {
    return `${name} paid ${amount} · ${purposeText(entry)}`;
  }
  if (entry.kind === 'fund_in' && entry.paid_for) {
    return `${name} paid you ${amount} · ${purposeText(entry)}`;
  }
  if (entry.kind === 'fund_in') {
    return `${name} put ${amount} in ${inWords(entry.fund)}`;
  }
  if (entry.kind === 'handover' && entry.shared_from === 'given') {
    const { fund } = entry;
    const whose =
      fund?.kind === 'grocery' ? 'grocery' : fund && fundWords(fund);
    return `${name} hands back ${amount} of ${whose} money`;
  }
  if (entry.kind === 'handover' && entry.to_fund) {
    return `${name} moves ${amount} from ${inWords(entry.fund)} to ${inWords(entry.to_fund)}`;
  }
  if (entry.kind === 'handover') {
    return `${name} hands over ${amount} of ${inWords(entry.fund)}`;
  }
  // Groceries a member recorded for someone else name who added them (B31).
  const addedBy =
    entry.created_by !== name && `added by ${firstName(entry.created_by)}`;
  return [name, amount, itemsText(entry), addedBy].filter(Boolean).join(' · ');
}

/** The reasons to reject an entry, in the design's order (FR-91). */
export const REJECT_REASONS = [
  { value: 'amount_mismatch', label: "Amount doesn't match" },
  { value: 'receipt_unclear', label: 'Receipt not clear' },
  { value: 'not_received', label: 'Money not received' },
  { value: 'wrong_purpose', label: 'Wrong purpose' },
  { value: 'other', label: 'Other' },
] as const;

/**
 * The reason a rejection starts at: money that never arrived, or groceries
 * and my own money put in whose amount doesn't match (B3, B18, B28, B68).
 */
export function firstRejectReason(entry: {
  kind: string;
  member: { id: string };
  waiting_for: { id: string } | null;
}): (typeof REJECT_REASONS)[number]['value'] {
  return entry.kind === 'grocery' || waitsForItsMember(entry)
    ? 'amount_mismatch'
    : 'not_received';
}

/** The reasons to delete groceries, in the dialog's order (FR-96). */
export const DELETE_REASONS = [
  { value: 'entered_twice', label: 'Entered twice' },
  { value: 'wrong_amount', label: 'Wrong amount' },
  { value: 'wrong_date', label: 'Wrong date' },
  { value: 'other', label: 'Other' },
] as const;

const STATUS_WORDS: Record<string, string> = {
  waiting: 'Waiting',
  confirmed: 'Confirmed',
  rejected: 'Rejected',
  withdrawn: 'Withdrawn',
  deleted: 'Deleted',
  removed: 'Removed',
  replaced: 'Replaced',
};

/**
 * An entry's status as its row and page say it: "Rejected · Amount doesn't
 * match" (B3), "Deleted · Entered twice" (B42).
 */
export function statusText(entry: Decided): string {
  const reason = reasonLabel(entry);
  const words = STATUS_WORDS[entry.status] ?? entry.status;
  return reason ? `${words} · ${reason}` : words;
}

/** An entry with its decision, as status and update lines need it. */
interface Decided {
  status: string;
  reject_reason: string | null;
  delete_reason?: string | null;
}

/** Why an entry was rejected or deleted, as the dialogs word it, or none. */
function reasonLabel(entry: Decided): string | undefined {
  const reasons = [...REJECT_REASONS, ...DELETE_REASONS];
  const chosen = entry.reject_reason ?? entry.delete_reason;
  return reasons.find((each) => each.value === chosen)?.label;
}

/** What someone paid, and from where: an entry, or a part of an expense. */
interface PaidBySomeone {
  member: { id: string };
  amount: string;
  pocket_part: string;
  shared_from: string | null;
  fund: NamedFund | null;
}

/** An entry as the filters and Paid from read it. */
interface Row extends PaidBySomeone {
  status: string;
  /** Every part of an expense paid by several people (Phase 5, B167). */
  split?: { parts: readonly PaidBySomeone[] } | null;
}

/**
 * Where an entry's money came from, as Paid from calls it: the payer's
 * pocket when all of it did (B1), else its fund's id, or that with "-given"
 * for money given to them (Phase 5, B147).
 */
export function sourceOf(entry: PaidBySomeone): string {
  const { fund } = entry;
  if (entry.pocket_part === entry.amount || !fund) return 'pocket';
  return entry.shared_from === 'given' ? givenFrom(fund.id) : fund.id;
}

/** Some of it came from the payer's own pocket. */
export function hasPocketPart(entry: { pocket_part: string }): boolean {
  return Number(entry.pocket_part) > 0;
}

/** A fund's money in Paid from: "Home fund", "New sofa money given". */
const sourceWords = ({ name }: NamedFund, given: boolean): string =>
  given ? `${name} money given` : name;

/** Paid from's choices on Expenses that aren't a fund. */
const ANY_FUND = [
  { value: '', label: 'Any source' },
  { value: 'pocket', label: 'Own pocket' },
  { value: 'given', label: 'Money given' },
];

/**
 * Paid from's choices on Expenses (B6; Phase 5, B148): the pocket, money given
 * from any fund, then these funds, once each: the grocery fund, the home fund,
 * then the new ones A to Z.
 */
export function sourceFilters(
  funds: readonly NamedFund[],
): Array<{ value: string; label: string }> {
  const once = [...new Map(funds.map((fund) => [fund.id, fund])).values()];
  const inOrder = once.sort((a, b) => a.kind.localeCompare(b.kind));
  return [
    ...ANY_FUND,
    ...newLast(inOrder).map(({ id, name }) => ({ value: id, label: name })),
  ];
}

/** What the API is asked for: whose money, or a fund's cash held (B148). */
export const sourceQuery = (
  source: string,
): { source?: string; fund?: string } =>
  ANY_FUND.some(({ value }) => value === source)
    ? { source }
    : { fund: source };

/** The Expenses filters (B6); '' is any. */
export interface EntryFilters {
  member: string;
  source: string;
  status: string;
}

export const NO_FILTERS: EntryFilters = { member: '', source: '', status: '' };

/**
 * Whether an entry changes the bills to pay: a bill paid does, and so does
 * anything spent from the home fund, which leaves less to pay them with
 * (Phase 5, B60). Household things that no bill was owed for don't (B116).
 */
export function changesBills({
  kind,
  fund,
  bill,
  bill_category,
}: {
  kind: string;
  fund: NamedFund | null;
  bill: object | null;
  bill_category: { starting: string | null } | null;
}): boolean {
  if (kind !== 'bill' && kind !== 'grocery') return false;
  const paysBill =
    kind === 'bill' && (bill || bill_category?.starting !== 'household');
  return Boolean(paysBill) || fund?.kind === 'home';
}

/** The kind each of Expenses' tabs lists; the others list both (B52). */
const TAB_KINDS: Record<string, string> = {
  groceries: 'grocery',
  bills: 'bill',
};

export function kindOn(tab: string): string | undefined {
  return TAB_KINDS[tab];
}

/** A tab's rows that the filters keep, in their order (B52; Phase 5, B83). */
export function rowsOn<T extends Row & { kind: string }>(
  tab: string,
  entries: readonly T[],
  filters: EntryFilters,
): T[] {
  const kind = kindOn(tab);
  const onTab = entries.filter((each) => !kind || each.kind === kind);
  return filterEntries(onTab, filters);
}

/** Whether an entry was paid from what the filter says (Phase 5, B148). */
const isFrom = (entry: PaidBySomeone, source: string): boolean =>
  source === 'given'
    ? entry.shared_from === 'given'
    : sourceOf(entry) === source;

/**
 * The rows the filters keep, in their order (B6): an expense in parts when one
 * part fits both who paid and Paid from (Phase 5, B168).
 */
export function filterEntries<T extends Row>(
  entries: readonly T[],
  filters: EntryFilters,
): T[] {
  const { member, source, status } = filters;
  const fits = (paid: PaidBySomeone): boolean =>
    (!member || paid.member.id === member) && (!source || isFrom(paid, source));
  return entries.filter(
    (entry) =>
      (!status || entry.status === status) &&
      (entry.split?.parts ?? [entry]).some(fits),
  );
}

/** Why the expenses of a status count in no total (Phase 5, B81). */
const NOT_COUNTED: Record<string, string> = {
  waiting: 'Waiting, not counted yet',
  rejected: 'Rejected, not counted',
  withdrawn: 'Withdrawn, not counted',
};

/** What to say of a total of one status only; nothing when it counts. */
export function notCountedText(status: string): string | undefined {
  return NOT_COUNTED[status];
}

/** A row's Paid from, for the person looking (B6, B19; Phase 5 B24, B147). */
export function paidFromText(entry: PaidBySomeone, myId: string): string {
  return paidFromWords(
    {
      paid_from: entry.shared_from,
      fund: entry.fund,
      with_pocket: hasPocketPart(entry),
    },
    entry.member.id === myId,
  );
}

/** What one source paid of an entry (B57). */
export interface PaidPart {
  source: string;
  amount: string;
}

/**
 * What each source paid of groceries, for the entry page (B57): the shared
 * money first, then the buyer's pocket, "My pocket" when that is the person
 * looking.
 */
export function paidParts(
  entry: PaidBySomeone & { member: { name: string }; shared_part: string },
  myId: string,
): PaidPart[] {
  const pocket = {
    source:
      entry.member.id === myId
        ? pocketText(true)
        : `${firstName(entry.member.name)}'s pocket`,
    amount: entry.pocket_part,
  };
  if (!entry.fund) return [pocket];
  const shared = {
    source: sourceWords(entry.fund, entry.shared_from === 'given'),
    amount: entry.shared_part,
  };
  return hasPocketPart(entry) ? [shared, pocket] : [shared];
}

/** A price as typed: taka, with up to two decimals. */
const PRICE = /^(\d+)(?:\.(\d{1,2}))?$/;

/**
 * The sum of the prices typed so far, for the form only (B39), as the API
 * works out the saved amount. Added in whole paisa, never floats; a blank or
 * unreadable one adds nothing.
 */
export function linesSum(prices: readonly string[]): string {
  let paisa = 0;
  for (const price of prices) paisa += paisaOf(price);
  return takaOf(paisa);
}

/** An amount as typed, in whole paisa; what isn't an amount counts as 0. */
export function paisaOf(typed: string): number {
  const match = PRICE.exec(typed.trim());
  if (!match) return 0;
  return Number(match[1]) * 100 + Number((match[2] ?? '').padEnd(2, '0'));
}

/** Whole paisa as the API writes taka: "450.00", "-50.00". */
export function takaOf(paisa: number): string {
  const sign = paisa < 0 ? '-' : '';
  const whole = Math.abs(paisa);
  const rest = String(whole % 100).padStart(2, '0');
  return `${sign}${Math.floor(whole / 100)}.${rest}`;
}

/**
 * A return's money back as it is typed, for showing (Phase 5, B34): the
 * value returned less what was taken instead, as the API works it out
 * again. In whole paisa, never floats.
 */
export function moneyBack(returned: string, taken: string): string {
  return takaOf(paisaOf(returned) - paisaOf(taken));
}

/** An entry's items: written out, or its priced items' names (B39). */
export function itemsText(entry: {
  note: string | null;
  lines: ReadonlyArray<{ name: string }>;
}): string {
  return entry.note ?? entry.lines.map((line) => line.name).join(', ');
}

/** What an expense was for: groceries' items, or the name a bill shows by. */
export function expenseName(entry: {
  note: string | null;
  lines: ReadonlyArray<{ name: string }>;
  bill_name: string | null;
}): string {
  return entry.bill_name ?? itemsText(entry);
}

/**
 * A bill's note, as typed when it was added or paid: "December salary".
 * None when the bill is named by it, as household things are.
 */
export function billNote(entry: {
  bill_name: string | null;
  note: string | null;
  bill: { note: string | null } | null;
}): string | null {
  if (!entry.bill_name) return null;
  const note = entry.bill ? entry.bill.note : entry.note;
  return note === entry.bill_name ? null : note;
}

/** "paid by 2 people", or "paid in 2 parts" when one person paid them all. */
export function splitText({
  parts,
}: {
  parts: ReadonlyArray<{ member: { id: string } }>;
}): string {
  const people = new Set(parts.map(({ member }) => member.id)).size;
  return people > 1
    ? `paid by ${people} people`
    : `paid in ${parts.length} parts`;
}

/** "Confirm, Reject and Delete are for the whole expense."; none for none. */
export function areForText(
  buttons: ReadonlyArray<string | false | null | undefined>,
  what: string,
): string {
  const shown = buttons.filter((each) => typeof each === 'string');
  if (shown.length === 0) return '';
  const listed = new Intl.ListFormat('en-GB').format(shown);
  return `${listed} ${shown.length > 1 ? 'are' : 'is'} for ${what}.`;
}

/** An expense's type and its tag's colour: Groceries, Bill or Household. */
export function expenseType(entry: {
  kind: string;
  bill_category: { starting: string | null } | null;
}): { label: string; tone: 'amber' | 'blue' | 'grey' } {
  if (entry.kind === 'grocery') return { label: 'Groceries', tone: 'amber' };
  return entry.bill_category?.starting === 'household'
    ? { label: 'Household', tone: 'grey' }
    : { label: 'Bill', tone: 'blue' };
}

/** What an expense was paid from: whose money, and its fund (B152). */
interface PaidFrom {
  paid_from: string | null;
  fund: NamedFund | null;
  with_pocket: boolean;
}

/** What one person paid of an expense in parts, in its history (B165). */
interface PartPaid {
  member: string;
  paid_from: string;
  fund: NamedFund | null;
  amount: string;
}

/** One side of a changed field: words, priced items, Paid from or parts. */
type ChangeValue =
  | string
  | ReadonlyArray<{ name: string; price: string }>
  | ReadonlyArray<PartPaid>
  | PaidFrom
  | null;

/** A history row as these helpers read it (`HistoryOut`). */
interface HistoryRow {
  action: string;
  changes: ReadonlyArray<{
    field: string;
    old: ChangeValue;
    new: ChangeValue;
  }>;
  reason?: string | null;
  note?: string | null;
}

/** What happened, for every row but an edit. */
const ACTION_WORDS: Record<string, string> = {
  created: 'Created',
  confirmed: 'Confirmed',
  rejected: 'Rejected',
  withdrawn: 'Withdrawn',
  deleted: 'Deleted',
};

/** An edited field's name, as the form calls it. */
const FIELD_WORDS: Record<string, string> = {
  occurred_on: 'Date',
  amount: 'Amount',
  paid_from: 'Paid from',
  shared_part: 'Shared part',
  paid_for: 'Purpose',
  method: 'Method',
  transaction_ref: 'Transaction ID',
  holder: 'Who got the money',
  due_on: 'Due date',
  note: 'Note',
  paid_to: 'Paid to',
  bill_category: 'Bill',
  parts: 'Paid by',
};

/** Paid from as rows say it: "My pocket", "New sofa + pocket" (B6). */
function paidFromWords(
  { paid_from, fund, with_pocket }: PaidFrom,
  mine: boolean,
): string {
  if (!fund) return pocketText(mine);
  const words = sourceWords(fund, paid_from === 'given');
  return with_pocket ? `${words} + pocket` : words;
}

/** "Hijam ৳50 (Grocery fund)"; money from a pocket doesn't say so. */
function partPaidText({ member, paid_from, fund, amount }: PartPaid): string {
  const words = `${firstName(member)} ${formatTaka(amount)}`;
  if (!fund) return words;
  return `${words} (${sourceWords(fund, paid_from === 'given')})`;
}

/** One side of an edited field, or "—" for none. */
function valueText(field: string, value: ChangeValue, mine: boolean): string {
  if (value !== null && typeof value === 'object' && 'paid_from' in value) {
    return paidFromWords(value, mine);
  }
  if (value === null || value.length === 0) return '—';
  if (typeof value !== 'string') {
    return value
      .map((each) =>
        'price' in each
          ? `${each.name} ${formatTaka(each.price)}`
          : partPaidText(each),
      )
      .join(', ');
  }
  if (field === 'occurred_on' || field === 'due_on') return dayMonth(value);
  if (field === 'amount' || field === 'shared_part') return formatTaka(value);
  if (field === 'paid_for') return paidForText(value);
  if (field === 'method') return methodText(value);
  return value;
}

/** The items before or after an edit: written out, or priced. */
function itemsSide(
  changes: HistoryRow['changes'],
  side: 'old' | 'new',
): string {
  const values = changes
    .map((change) => valueText(change.field, change[side], false))
    .filter((text) => text !== '—');
  return values.join(', ') || '—';
}

/**
 * A history row's Change cell (B40): what happened, or for an edit each
 * field "old → new" in the form's order, "Amount ৳1,420 → ৳1,240"; items
 * written out and priced items read as one "Items" change. `mine`: the
 * entry's buyer is the person looking (Paid from's "My pocket").
 */
export function historyText(row: HistoryRow, mine: boolean): string {
  const edited = ['edited', 'sent_again', 'corrected'].includes(row.action);
  if (!edited) return ACTION_WORDS[row.action] ?? row.action;
  const isItems = (field: string) => field === 'items' || field === 'lines';
  const items = row.changes.filter((change) => isItems(change.field));
  const pieces: string[] = [];
  for (const change of row.changes) {
    if (isItems(change.field)) {
      if (change !== items[0]) continue;
      const before = itemsSide(items, 'old');
      pieces.push(`Items ${before} → ${itemsSide(items, 'new')}`);
    } else if (change.field === 'receipt') {
      pieces.push('Receipt replaced');
    } else {
      const words = FIELD_WORDS[change.field] ?? change.field;
      const side = (value: ChangeValue): string =>
        valueText(change.field, value, mine);
      pieces.push(`${words} ${side(change.old)} → ${side(change.new)}`);
    }
  }
  // A rejected entry fixed and sent again says so first (B28).
  if (row.action === 'sent_again') pieces.unshift('Sent again');
  // So does a later version of the entry (Phase 5, B40).
  if (row.action === 'corrected') pieces.unshift('Correction');
  return pieces.join(' · ');
}

/**
 * A history row's Reason cell (B40): a rejection's or a delete's reason
 * and its note, or why an edit was made, the notes in quotes.
 */
export function historyReason(row: HistoryRow): string {
  const reasons = [...REJECT_REASONS, ...DELETE_REASONS];
  const reason = row.action === 'edited' ? undefined : row.reason;
  const label = reasons.find((each) => each.value === reason)?.label;
  const note = row.note ? `"${row.note}"` : undefined;
  return [label, note].filter(Boolean).join(' · ');
}

/**
 * What someone else did with my entry, as Home's Your entries says it: "Hijam
 * rejected your groceries ৳450 · Receipt not clear" (B44), or, while it
 * waits or counts, who recorded it for me (B50). Groceries recorded for
 * someone else, once decided, say whom they were for to their sender and
 * who added them to their buyer (Phase 5 B33). My entry corrected by the
 * owner or a manager reads "Rabbi corrected your groceries ৳860 → ৳680"
 * (Phase 5 B42).
 */
export function updateText(
  entry: Decided & {
    kind: string;
    amount: string;
    shared_from: string | null;
    fund: NamedFund | null;
    member: { id: string; name: string };
    created_by: string;
    decided_by: string | null;
    original_id?: string | null;
    previous_amount?: string | null;
    bill_name: string | null;
    note: string | null;
    lines: ReadonlyArray<{ name: string }>;
    split?: { amount: string } | null;
  },
  myId: string,
): string {
  if (entry.split && !isCorrection(entry)) {
    return partUpdateText({ ...entry, split: entry.split }, myId);
  }
  const amount = formatTaka(entry.amount);
  const who = firstName(entry.decided_by ?? '');
  const groceries = entry.kind === 'grocery';
  const decidedByAnother =
    entry.decided_by !== null && entry.decided_by !== entry.created_by;
  let what: string;
  if (isCorrection(entry) && entry.status === 'confirmed') {
    what = `corrected your ${updateWords(entry)} ${amountChange(entry)}`;
    return [`${firstName(entry.created_by)} ${what}`, entry.bill_name]
      .filter(Boolean)
      .join(' · ');
  }
  if (isCorrection(entry) && entry.status === 'rejected') {
    what = `your correction ${amount}`;
  } else if (groceries && entry.member.id !== myId) {
    what = `your groceries for ${firstName(entry.member.name)} ${amount}`;
  } else if (
    groceries &&
    entry.created_by !== entry.member.name &&
    decidedByAnother
  ) {
    what = `groceries ${firstName(entry.created_by)} added for you ${amount}`;
  } else if (entry.status === 'waiting' || entry.status === 'confirmed') {
    return recordedText(entry);
  } else {
    what = `your ${updateWords(entry)} ${amount}`;
  }
  return [`${who} ${entry.status} ${what}`, entry.bill_name, reasonLabel(entry)]
    .filter(Boolean)
    .join(' · ');
}

/**
 * What someone else did with an expense in parts (Phase 5, B166): to whoever
 * added it, all of it, "Rabbi confirmed Fish ৳150 you added"; to someone else
 * named in it, their part, "Rabbi added ৳50 you paid for Fish".
 */
function partUpdateText(
  entry: Parameters<typeof updateText>[0] & { split: { amount: string } },
  myId: string,
): string {
  const { created_by, decided_by, member, split, status } = entry;
  const name = expenseName(entry);
  // One not mine is listed only to whoever added it.
  const iAdded = member.id !== myId || created_by === member.name;
  const isDecided = decided_by !== null && decided_by !== created_by;
  const did = isDecided
    ? `${firstName(decided_by)} ${status}`
    : `${firstName(created_by)} added`;
  const what = iAdded
    ? `${name} ${formatTaka(split.amount)} you added`
    : `${formatTaka(entry.amount)} you paid for ${name}`;
  return [`${did} ${what}`, reasonLabel(entry)].filter(Boolean).join(' · ');
}

/**
 * Groceries or money put in someone else recorded for me (B50): "Rabbi added
 * groceries for you ৳450", "Shusil recorded ৳1,000 you put in the grocery
 * fund".
 */
function recordedText(entry: {
  kind: string;
  amount: string;
  fund: NamedFund | null;
  created_by: string;
}): string {
  const who = firstName(entry.created_by);
  const amount = formatTaka(entry.amount);
  return entry.kind === 'fund_in'
    ? `${who} recorded ${amount} you put in ${inWords(entry.fund)}`
    : `${who} added groceries for you ${amount}`;
}

/** An entry's kind in Your entries: groceries, money put in, money given. */
function updateWords(entry: { kind: string; shared_from: string | null }) {
  if (entry.kind === 'fund_in') return 'money put in';
  if (entry.kind === 'give') return 'money given';
  if (entry.kind === 'refund') return 'refund';
  if (entry.kind === 'return') return 'return';
  if (entry.kind === 'bill') return 'bill paid';
  if (entry.kind === 'handover' && entry.shared_from === 'given') {
    return 'hand-back';
  }
  return entry.kind === 'handover' ? 'handover' : 'groceries';
}

/**
 * A rejected entry is fixed and sent again by its sender, with a new
 * receipt: its edit form says so (B28, B29).
 */
export function sendsAgain(entry?: { status: string } | null): boolean {
  return entry?.status === 'rejected';
}

/** The receipt picker of an entry sent again: the old receipt won't do. */
export const NEW_RECEIPT_LABEL = '+ New receipt (required)';

/**
 * A confirmed entry is never edited: its form sends a correction, a new
 * version of it (Phase 5, B39).
 */
export function corrects(entry?: { status: string } | null): boolean {
  return entry?.status === 'confirmed';
}

/**
 * Whether an entry's form keeps where it was paid from and who got it: a
 * member's correction does, the owner's or a manager's doesn't (B41, B42).
 */
export function keepsSource(
  entry: { status: string } | undefined,
  isOwnerOrManager: boolean,
): boolean {
  return corrects(entry) && !isOwnerOrManager;
}

/** The button of the form an entry is changed on (B28, B39, B42). */
export function saveChangeText(
  entry: { status: string } | undefined,
  isOwnerOrManager: boolean,
): string {
  if (sendsAgain(entry)) return 'Send again';
  if (!corrects(entry)) return 'Save changes';
  return isOwnerOrManager ? 'Save correction' : 'Send correction';
}

/** The label of why an entry is changed: a correction must say (FR-103). */
export function reasonLabelText(entry?: { status: string }): string {
  return corrects(entry) ? 'Reason (required)' : 'Why (optional)';
}

/** The form's check that a correction says why; nothing for an edit. */
export function reasonCheck(
  entry: { status: string } | undefined,
  reason: string,
): Record<string, string[]> {
  return corrects(entry) && !reason.trim()
    ? { reason: ['Say why it is corrected.'] }
    : {};
}

/** Under Paid from, when a member's correction keeps it (B41). */
export const KEEPS_SOURCE_HINT =
  'A correction keeps this. A new amount changes only the pocket part.';

/** The shared part's label: "From New sofa (৳)", "From the money given (৳)". */
export function partLabel(source: string, funds: readonly NamedFund[]): string {
  const { paid_from, fund_id } = paidFromFields(source);
  const fund = funds.find(({ id }) => id === fund_id) ?? null;
  const from = paid_from === 'given' ? 'the money given' : inWords(fund);
  return `From ${from} (৳)`;
}

/** A return's reasons, in the design's order (WebReturn.html; Phase 5, B34). */
export const RETURN_REASONS = [
  { value: 'not_needed', label: 'Not needed' },
  { value: 'wrong_item', label: 'Wrong item' },
  { value: 'damaged', label: 'Damaged' },
  { value: 'other', label: 'Other' },
] as const;

/** A return's reason in words: "Wrong item". */
export function returnReasonText(reason: string): string {
  return RETURN_REASONS.find((each) => each.value === reason)?.label ?? reason;
}

/**
 * Groceries' or a bill paid's money back from confirmed returns, as rows
 * and its page say it: "Returned ৳450"; nothing for none or ৳0 (B36).
 */
export function returnedText(moneyBack: string | null | undefined): string {
  if (!moneyBack || /^0+(\.0+)?$/.test(moneyBack)) return '';
  return `Returned ${formatTaka(moneyBack)}`;
}

/** "Correction pending · ৳430", while a correction of an entry waits (B39). */
export function pendingText(correction: { amount: string }): string {
  return `Correction pending · ${formatTaka(correction.amount)}`;
}
