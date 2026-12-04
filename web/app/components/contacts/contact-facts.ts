import type { Contact, PublicContact } from '../../services/contacts';

/**
 * Everything about a contact, or what members see (FR-112). By value, not
 * `in`: a cached record has every field of its type, sent or not (group 10).
 */
export function isFull(contact: Contact | PublicContact): contact is Contact {
  return (contact as Partial<Contact>).methods !== undefined;
}

/** A contact's phones and emails: all for the staff, phones for members. */
export function methodsOf(
  contact: Contact | PublicContact,
): Contact['methods'] {
  return isFull(contact) ? contact.methods : contact.phones;
}

/** The bills paid to a contact, "Cook, Gas", or "—" (FR-111). */
export function billsText(contact: Contact | PublicContact): string {
  return isFull(contact) && contact.bills.length
    ? contact.bills.join(', ')
    : '—';
}
