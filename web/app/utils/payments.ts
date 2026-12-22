/** The ways to pay, in the design's order (WebIPaid.html, FR-16). */
export const PAYMENT_METHODS = [
  { value: 'bkash', label: 'bKash' },
  { value: 'nagad', label: 'Nagad' },
  { value: 'cash', label: 'Cash' },
  { value: 'bank', label: 'Bank' },
] as const;

/** What a payment into the home fund was for, as I paid says it (B7). */
const PAID_FOR_WORDS: Record<string, string> = {
  rent: 'Rent',
  prepaid: 'Prepaid utilities',
  postpaid: 'Postpaid utilities',
  general: 'General payment',
};

/** A payment's purpose in words: "Rent", "Prepaid utilities" (B7). */
export function paidForText(paidFor: string): string {
  return PAID_FOR_WORDS[paidFor] ?? paidFor;
}

/** I paid's words for money put into the grocery fund (B4). */
export const GROCERY_FUND_WORDS = 'Put into grocery fund';
/** I paid's words for groceries I bought (B4). */
export const GROCERIES_WORDS = 'Groceries I bought';

/**
 * What I paid for, as I paid's purposes and My recent say it: "Rent",
 * "Put into grocery fund", "Groceries I bought" (B4, B5).
 */
export function purposeText(entry: {
  kind: string;
  paid_for?: string | null;
}): string {
  if (entry.paid_for) return paidForText(entry.paid_for);
  return entry.kind === 'fund_in' ? GROCERY_FUND_WORDS : GROCERIES_WORDS;
}

/** Record a payment's categories, in the design's order (WebPayments.html). */
export const CATEGORIES = [
  { value: 'general', label: 'General' },
  { value: 'rent', label: 'Rent' },
  { value: 'prepaid', label: 'Prepaid utility' },
  { value: 'postpaid', label: 'Postpaid utility' },
] as const;
