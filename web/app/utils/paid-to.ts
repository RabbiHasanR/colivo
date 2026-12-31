import { kindLabel } from './contacts';

/** What a save says of whom it is paid to. */
interface PaidToFields {
  paid_to_contact_id?: string | null;
  new_paid_to?: { name: string; phone?: string };
}

/** Someone an expense can be paid to, or a bill owed to. */
export interface Payee {
  id: string;
  name: string;
  /** Who they are to the home; an entry doesn't say it of its own. */
  kind?: string;
  /** They left since. */
  left?: boolean;
}

/** Someone in Paid to: "Rahima (Cook)"; who left since, by name (B110). */
export function payeeText({ name, kind, left }: Payee): string {
  return kind && !left ? `${name} (${kindLabel(kind)})` : name;
}

/** Paid to as it is typed (Phase 5, B99 to B101). */
export interface PaidToTyped {
  /** What was chosen: a contact, no one (""), someone new; null if nothing. */
  choice: string | null;
  /** Someone new's name and phone. */
  name: string;
  phone: string;
}

/** Nothing chosen: it shows whom it starts with. */
export const UNTOUCHED: PaidToTyped = { choice: null, name: '', phone: '' };

export const SOMEONE_NEW = { value: 'new', label: '+ Someone new' };

/** What Paid to shows: what was chosen, else whom it starts with. */
export function paidToShown(
  { choice }: PaidToTyped,
  starting?: Payee | null,
): string {
  return choice ?? starting?.id ?? '';
}

/**
 * What a save sends: whom Paid to shows, or someone new. With no one shown
 * and nothing chosen, nothing is sent.
 */
export function paidToFields(
  typed: PaidToTyped,
  starting?: Payee | null,
): PaidToFields {
  const { choice, name, phone } = typed;
  if (choice === SOMEONE_NEW.value) {
    return { new_paid_to: { name, ...(phone ? { phone } : {}) } };
  }
  const shown = paidToShown(typed, starting);
  if (choice === null && !shown) return {};
  return { paid_to_contact_id: shown || null };
}
