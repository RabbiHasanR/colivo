import {
  linesSum,
  paidFromFields,
  paisaOf,
  sourceOf,
  takaOf,
  type Spendable,
} from './entries';
import type { NamedFund } from './funds';
import { amountToType, formatTaka } from './money';

/** One part of an expense, as typed (Phase 5, B157). */
export interface PartTyped {
  memberId: string;
  /** Paid from's value: "pocket", a fund's id, or that with "-given". */
  source: string;
  amount: string;
}

/** The most parts an expense can have. */
export const PARTS_MAX = 10;

/**
 * The total less what the parts come to, for the form only (B158), as the API
 * checks it again: "50.00", or "-20.00" when they are over it. In whole
 * paisa, never floats.
 */
export function stillToAdd(total: string, amounts: readonly string[]): string {
  return takaOf(paisaOf(total) - paisaOf(linesSum(amounts)));
}

const amountsOf = (parts: readonly PartTyped[]): string[] =>
  parts.map(({ amount }) => amount);

/** Whether the parts can be saved: each has an amount, and they are the total. */
export function addsUp(total: string, parts: readonly PartTyped[]): boolean {
  const amounts = amountsOf(parts);
  const isAll = stillToAdd(total, amounts) === '0.00';
  return isAll && amounts.every((amount) => paisaOf(amount) > 0);
}

/** Under the parts: "৳100 of ৳150 · ৳50 still to add" (B158). */
export function sumText(total: string, parts: readonly PartTyped[]): string {
  const all = paisaOf(total);
  if (all === 0) return 'Type the whole amount too.';
  const amounts = amountsOf(parts);
  const added = formatTaka(linesSum(amounts));
  const words = `${added} of ${formatTaka(takaOf(all))}`;
  const left = stillToAdd(total, amounts);
  if (left.startsWith('-')) {
    return `${words} · ${formatTaka(left.slice(1))} too much`;
  }
  if (left !== '0.00') return `${words} · ${formatTaka(left)} still to add`;
  return addsUp(total, parts)
    ? `${words} ✓`
    : `${words} · every part needs an amount`;
}

/**
 * One payer's expense as parts, from what was typed (B157): a fund's money
 * and the pocket that pays the rest are two, as each part has one source.
 */
export function startingParts(
  { memberId, source, amount }: PartTyped,
  /** The fund's part typed, or all of it the payer can spend. */
  fundsPart: string,
): PartTyped[] {
  if (source === 'pocket') return [{ memberId, source, amount }];
  const all = paisaOf(amount);
  const shared = Math.min(paisaOf(fundsPart), all);
  const typed = (paisa: number) => (paisa ? amountToType(takaOf(paisa)) : '');
  const fromFund = { memberId, source, amount: typed(shared) };
  if (shared === all) return [fromFund];
  const rest = { memberId, source: 'pocket', amount: typed(all - shared) };
  return shared ? [fromFund, rest] : [rest];
}

/** An expense's parts, as its edit starts with them (B165). */
export const typedParts = (
  parts: ReadonlyArray<Parameters<typeof sourceOf>[0]>,
): PartTyped[] =>
  parts.map((part) => ({
    memberId: part.member.id,
    source: sourceOf(part),
    amount: amountToType(part.amount),
  }));

/** The part + Add another part adds: someone not named yet, for what is left. */
export function nextPart(
  parts: readonly PartTyped[],
  payers: ReadonlyArray<{ value: string }>,
  total: string,
): PartTyped {
  const named = parts.map(({ memberId }) => memberId);
  const other = payers.find(({ value }) => !named.includes(value));
  const left = stillToAdd(total, amountsOf(parts));
  const isLeft = left !== '0.00' && !left.startsWith('-');
  return {
    memberId: other?.value ?? named[0] ?? '',
    source: 'pocket',
    amount: isLeft ? amountToType(left) : '',
  };
}

/** The parts as the API is sent them. */
export const partsFields = (parts: readonly PartTyped[]) =>
  parts.map(({ memberId, source, amount }) => ({
    member_id: memberId,
    ...paidFromFields(source),
    amount,
  }));

/** What an entry's money came from, as far as its fund's cash goes. */
interface FundsPart {
  amount: string;
  pocket_part: string;
  shared_from: string | null;
  fund: NamedFund | null;
}

/**
 * What someone can spend on a waiting expense they paid some of: what they
 * have, and their own parts of it, which its edit gives back (B165).
 */
export function withOwnParts(
  { funds, cash }: Spendable,
  own: readonly FundsPart[],
): Spendable {
  const now = new Map(cash.map((each) => [each.fund_id, each]));
  for (const { fund, shared_from, amount, pocket_part } of own) {
    if (!fund) continue;
    const has = now.get(fund.id) ?? {
      fund_id: fund.id,
      held: '0.00',
      given: '0.00',
    };
    const from = shared_from === 'given' ? 'given' : 'held';
    const back = paisaOf(amount) - paisaOf(pocket_part);
    now.set(fund.id, { ...has, [from]: takaOf(paisaOf(has[from]) + back) });
  }
  return { funds, cash: [...now.values()] };
}
