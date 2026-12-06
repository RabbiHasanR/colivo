/** Spaces at the ends, or doubled in the middle, don't count. */
function withoutExtraSpaces(text: string): string {
  return text.trim().replace(/ {2,}/g, ' ');
}

/** Spaces and dashes in a phone don't count: 01711 234567, 01711-234567. */
function phoneDigits(phone: string): string {
  return phone.replace(/[\s-]/g, '');
}

function isPhone(value: unknown): value is { kind: 'phone'; value: string } {
  return (value as { kind?: unknown } | null)?.kind === 'phone';
}

/** A value as it is compared, so only a different one is a change (B106). */
function compared(value: unknown): string | undefined {
  return JSON.stringify(value, (_key, each: unknown) => {
    if (isPhone(each)) return { ...each, value: phoneDigits(each.value) };
    return typeof each === 'string' ? withoutExtraSpaces(each) : each;
  });
}

/**
 * The fields of `draft` that differ from `original` (B60): what a form
 * sends, and whether its Save has anything to do. Lists and objects are
 * compared by value, so the same phones in a new array aren't a change.
 */
export function changedFields<T extends object>(
  original: T,
  draft: T,
): Partial<T> {
  const changes: Partial<T> = {};
  for (const key of Object.keys(draft) as Array<keyof T>) {
    if (compared(draft[key]) !== compared(original[key])) {
      changes[key] = draft[key];
    }
  }
  return changes;
}

/** Whether any field of `draft` differs from `original`: Save is on (B60). */
export function hasChanges<T extends object>(original: T, draft: T): boolean {
  return Object.keys(changedFields(original, draft)).length > 0;
}
