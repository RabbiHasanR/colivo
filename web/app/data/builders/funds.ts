import { readRequest, saveRequest, type Records } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** A fund and its keepers (`FundOut`, B12, B13). */
export type Fund = Schemas['FundOut'];

const FUND: Records = { resource: 'fund' };

/** The home's funds, grocery first, with their keepers: read once, cached. */
export function getFunds() {
  return readRequest('funds', FUND);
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
