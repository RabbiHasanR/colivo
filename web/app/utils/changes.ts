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
    if (JSON.stringify(draft[key]) !== JSON.stringify(original[key])) {
      changes[key] = draft[key];
    }
  }
  return changes;
}
