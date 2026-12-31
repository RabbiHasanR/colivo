import { http, HttpResponse } from 'msw';
import type { components } from 'colivo-web/data/types/api.generated';
import { startingBills, type BillCategory } from './bill-categories';

/** Typed API bodies for what Add expense chooses from (Phase 5, group 18). */
type Schemas = components['schemas'];
export type Choices = Schemas['ChoicesOut'];
export type PayeeChoice = Schemas['PayeeOut'];

/** Someone as a payee: only what the API sends of them. */
const asPayee = ({
  id,
  name,
  kind,
}: {
  id: string;
  name: string;
  kind: string;
}): PayeeChoice => ({ id, name, kind: kind as PayeeChoice['kind'] });

/**
 * What the form chooses from: `contacts`, and `bills` with whom each is
 * usually paid to, unless they left.
 */
export function choices(
  bills: BillCategory[] = startingBills,
  contacts: Array<{ id: string; name: string; kind: string }> = [],
): Choices {
  return {
    payees: contacts.map(asPayee),
    bills: bills.map(({ id, name, starting, paid_to }) => ({
      id,
      name,
      starting,
      paid_to: paid_to && !paid_to.left ? asPayee(paid_to) : null,
    })),
  };
}

/** `GET /entries/choices` answering `choices(bills, contacts)`. */
export function choicesApi(...given: Parameters<typeof choices>) {
  return http.get('*/api/v1/entries/choices', () =>
    HttpResponse.json({
      success: true,
      message: 'Choices',
      data: choices(...given),
    }),
  );
}
