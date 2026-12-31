import { paisaOf, takaOf } from './entries';

/** One part of an expense, as typed (Phase 5, B157). */
export interface PartTyped {
  memberId: string;
  source: string;
  amount: string;
}

/**
 * The total less what the parts come to, for the form only (B158), as the API
 * checks it again: "50.00", or "-20.00" when they are over it. In whole
 * paisa, never floats.
 */
export function stillToAdd(total: string, amounts: readonly string[]): string {
  const added = amounts.reduce((sum, amount) => sum + paisaOf(amount), 0);
  return takaOf(paisaOf(total) - added);
}
