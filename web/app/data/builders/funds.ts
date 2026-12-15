import { readRequest, saveRequest, type Records } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** A fund and its keepers (`FundOut`, B12, B13). */
export type Fund = Schemas['FundOut'];

const FUND: Records = { resource: 'fund' };

/**
 * The home's funds, grocery first: their keepers, the holders' cash today,
 * and a month's (its 1st, else this month's) money in and out (B12, B23).
 * Read once per month, cached.
 */
export function getFunds(month?: string) {
  return readRequest(month ? `funds?month=${month}` : 'funds', FUND);
}

/** A fund's keepers from now on (B13): the answer updates the cached fund. */
export function saveKeepers(id: string, membershipIds: string[]) {
  return saveRequest(
    'PUT',
    `funds/${id}/keepers`,
    { membership_ids: membershipIds },
    FUND,
  );
}
