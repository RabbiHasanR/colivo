import type { components } from 'colivo-web/data/types/api.generated';
import { ENTRY_ID, HIJAM, MARUF, entry, type Entry } from './entries';

/** An expense paid by several people (Phase 5, group 25). */
export type Part = components['schemas']['PartOut'];

export const SECOND_PART_ID = '01a1fd00-0000-7000-8000-0000000e0a02';

/** Maruf's ৳100 of the fish, from his pocket, with any field changed. */
export function part(fields: Partial<Part> = {}): Part {
  return {
    id: ENTRY_ID,
    member: MARUF,
    amount: '100.00',
    pocket_part: '100.00',
    shared_from: null,
    fund: null,
    money_back: '0.00',
    pending_correction: null,
    ...fields,
  };
}

/** Hijam's ৳50 of the fish, from his pocket, with any field changed. */
export function secondPart(fields: Partial<Part> = {}): Part {
  return part({
    id: SECOND_PART_ID,
    member: HIJAM,
    amount: '50.00',
    pocket_part: '50.00',
    ...fields,
  });
}

/**
 * ৳150 of fish on 12 Dec: Maruf's ৳100 and Hijam's ৳50, waiting. It is the
 * first part's entry, with any field changed.
 */
export function fish(
  fields: Partial<Entry> = {},
  parts: Part[] = [part(), secondPart()],
): Entry {
  const { amount, pocket_part, shared_from, fund, member } = parts[0]!;
  return entry({
    id: parts[0]!.id,
    amount,
    pocket_part,
    shared_from,
    fund,
    member,
    note: 'Fish',
    split: { amount: '150.00', kept: '150.00', parts },
    ...fields,
  });
}
