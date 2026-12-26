import { formatDate } from './dates';
import { firstName } from './names';

/** The ways to pay, in the design's order (WebIPaid.html, FR-16). */
export const PAYMENT_METHODS = [
  { value: 'bkash', label: 'bKash' },
  { value: 'nagad', label: 'Nagad' },
  { value: 'cash', label: 'Cash' },
  { value: 'bank', label: 'Bank' },
] as const;

/** What a payment into the home fund was for, as I paid says it (B7). */
export const PURPOSES = [
  { value: 'rent' as const, label: 'Rent' },
  { value: 'prepaid' as const, label: 'Prepaid utilities' },
  { value: 'postpaid' as const, label: 'Postpaid utilities' },
  { value: 'general' as const, label: 'General payment' },
];

/** A payment's purpose in words: "Rent", "Prepaid utilities" (B7). */
export function paidForText(paidFor: string): string {
  return PURPOSES.find((each) => each.value === paidFor)?.label ?? paidFor;
}

/** I paid's words for money put into the grocery fund (B4). */
export const GROCERY_FUND_WORDS = 'Put into grocery fund';
/** My recent's words for groceries I bought (B4). */
const GROCERIES_WORDS = 'Groceries I bought';

/** Its words for a bill I paid (Phase 5, B24). */
const BILL_WORDS = 'A bill I paid';

/**
 * What I paid for, as My recent says it: "Rent",
 * "Put into grocery fund", "Groceries I bought" (B4, B5), or the name a
 * bill paid shows by, "Cook" (B24) or "Door lock repair" (B57). A general
 * payment in the payer's own words shows those: "New sofa" (B66).
 */
export function purposeText(entry: {
  kind: string;
  paid_for?: string | null;
  note?: string | null;
  bill_name?: string | null;
}): string {
  if (entry.paid_for === 'general' && entry.note) return entry.note;
  if (entry.paid_for) return paidForText(entry.paid_for);
  if (entry.kind === 'bill') return entry.bill_name ?? BILL_WORDS;
  return entry.kind === 'fund_in' ? GROCERY_FUND_WORDS : GROCERIES_WORDS;
}

/** Record a payment's categories, in the design's order (WebPayments.html). */
export const CATEGORIES = [
  { value: 'general', label: 'General' },
  { value: 'rent', label: 'Rent' },
  { value: 'prepaid', label: 'Prepaid utility' },
  { value: 'postpaid', label: 'Postpaid utility' },
  { value: 'refund', label: 'Refund' },
] as const;

/** How a payment was made, as the Method list says it: "bKash" (B7). */
export function methodText(method: string): string {
  return PAYMENT_METHODS.find((each) => each.value === method)?.label ?? method;
}

/** A category, as Record a payment says it: "Rent" (B7), "Refund" (B47). */
export function categoryText(category: string): string {
  return CATEGORIES.find((each) => each.value === category)?.label ?? category;
}

/**
 * How money was put in, as Funds' Money put in says it: what for and how,
 * if said, and whom it counts for: "Rent · bKash · credited to Maruf" (B7).
 */
export function putInText(entry: {
  paid_for: string | null;
  method: string | null;
  member: { name: string };
}): string {
  const said = [
    entry.paid_for && paidForText(entry.paid_for),
    entry.method && methodText(entry.method),
  ];
  return [...said, `credited to ${firstName(entry.member.name)}`]
    .filter(Boolean)
    .join(' · ');
}

/**
 * A payment's facts on its page: "12 Dec 2026 · paid by Maruf to Hijam ·
 * bKash · Transaction ID 8F3K2Q" (requirements.md → Screens).
 */
export function paymentFactsText(entry: {
  occurred_on: string;
  member: { name: string };
  holder: { name: string } | null;
  method: string | null;
  transaction_ref: string | null;
}): string {
  const to = entry.holder ? ` to ${firstName(entry.holder.name)}` : '';
  return [
    formatDate(entry.occurred_on),
    `paid by ${firstName(entry.member.name)}${to}`,
    entry.method && methodText(entry.method),
    entry.transaction_ref && `Transaction ID ${entry.transaction_ref}`,
  ]
    .filter(Boolean)
    .join(' · ');
}
