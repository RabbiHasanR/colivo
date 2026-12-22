/** The ways to pay, in the design's order (WebIPaid.html, FR-16). */
export const PAYMENT_METHODS = [
  { value: 'bkash', label: 'bKash' },
  { value: 'nagad', label: 'Nagad' },
  { value: 'cash', label: 'Cash' },
  { value: 'bank', label: 'Bank' },
] as const;
