/**
 * Checks a form makes before sending (B61), so an obvious mistake shows at
 * once instead of after a 422. The API stays the final check. Each returns
 * the message for the field, or null when it is fine.
 */

/** "Room name is required." for an empty or blank value. */
export function required(value: string, label: string): string | null {
  return value.trim() ? null : `${label} is required.`;
}

/** "Beds must be a whole number of 1 or more." */
export function wholeNumber(
  value: string,
  label: string,
  min: number,
): string | null {
  const ok = /^\d+$/.test(value.trim()) && Number(value) >= min;
  return ok ? null : `${label} must be a whole number of ${min} or more.`;
}

/** "Estimate must be an amount, like 2500 or 2500.50."; empty is allowed. */
export function amount(value: string, label: string): string | null {
  const typed = value.trim();
  if (!typed || /^\d+(\.\d{1,2})?$/.test(typed)) return null;
  return `${label} must be an amount, like 2500 or 2500.50.`;
}

/** The failing checks as `{ field: [message] }`, the API's 422 shape. */
export function checkFields(
  checks: Record<string, string | null>,
): Record<string, string[]> {
  return Object.fromEntries(
    Object.entries(checks)
      .filter((entry): entry is [string, string] => entry[1] !== null)
      .map(([field, message]) => [field, [message]]),
  );
}
