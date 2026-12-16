/**
 * Group whole taka the Bangladeshi way: the last three digits, then pairs
 * (1,00,000). Done on the digits, so no amount passes through a float.
 */
function groupDigits(digits: string): string {
  const lastThree = digits.slice(-3);
  const rest = digits.slice(0, -3);
  if (!rest) return lastThree;
  return `${rest.replace(/\B(?=(\d{2})+(?!\d))/g, ',')},${lastThree}`;
}

/**
 * Money in ৳ as the API sends it ("3887.50"), formatted for showing
 * (colivo-design: "৳6,670", "৳3,887.50"): paisa only when there are some.
 */
export function formatTaka(amount: string): string {
  const [whole = '0', paisa = ''] = amount.split('.');
  const cents = paisa.padEnd(2, '0').slice(0, 2);
  return `৳${groupDigits(whole)}${cents === '00' ? '' : `.${cents}`}`;
}

/**
 * The rooms' total against the landlord's rent, in words (US-C5). `gap` is
 * the API's rooms' total minus the landlord's rent; none until it is set.
 */
export function gapText(gap: string | null | undefined): string {
  if (gap === null || gap === undefined) return '';
  if (gap.startsWith('-'))
    return `${formatTaka(gap.slice(1))} short of landlord`;
  if (/^0+(\.0+)?$/.test(gap)) return "Matches the landlord's rent";
  return `${formatTaka(gap)} over landlord`;
}

/**
 * An amount as a form's field shows and compares it: "15645", "15645.50",
 * however it was written (B106). What isn't an amount stays as typed, for
 * the form's check to say so.
 */
export function amountToType(amount: string | null | undefined): string {
  const typed = amount?.trim() ?? '';
  const [, whole, paisa = ''] = /^(\d+)(?:\.(\d{1,2}))?$/.exec(typed) ?? [];
  if (!whole) return typed;
  const cents = paisa.padEnd(2, '0');
  return cents === '00' ? whole : `${whole}.${cents}`;
}

/** The amount stepper's smallest amount and its step: ৳50 (WebHandover.html). */
const STEP_PAISA = 5000;

/**
 * The amount typed, one ৳50 step up (`by` 1) or down (`by` -1), never under
 * ৳50: "140.50" → "190.50". Worked in whole paisa, so no amount passes
 * through a float; what isn't an amount counts as nothing.
 */
export function stepTaka(typed: string, by: 1 | -1): string {
  const [, whole = '0', cents = ''] =
    /^(\d+)(?:\.(\d{1,2}))?$/.exec(typed.trim()) ?? [];
  const paisa = Number(whole) * 100 + Number(cents.padEnd(2, '0'));
  const next = Math.max(STEP_PAISA, paisa + by * STEP_PAISA);
  const rest = next % 100;
  const taka = String((next - rest) / 100);
  return rest ? `${taka}.${String(rest).padStart(2, '0')}` : taka;
}
