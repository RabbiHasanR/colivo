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

/**
 * Paid from, for the buyer's own pocket: "My pocket" when the buyer is the
 * person looking, else "Their pocket" (B1, B6).
 */
export function pocketText(mine: boolean): string {
  return mine ? 'My pocket' : 'Their pocket';
}

/** Under Save groceries: who confirms the entry, by the saver's role (FR-75). */
export function whoConfirmsText(role: string | undefined): string {
  if (role === 'owner') return 'As the owner your entry is saved right away.';
  if (role === 'manager') {
    return 'As a manager your entry is saved right away.';
  }
  return 'The owner or a manager confirms it before it counts.';
}
