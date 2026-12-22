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
