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
