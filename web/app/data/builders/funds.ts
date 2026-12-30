import { readRequest, saveRequest, type Records } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** A fund, its keepers and who has its cash now (`FundOut`, B12, B13). */
export type Fund = Schemas['FundOut'];
/** A row of a fund's in and out this month (`InOutRowOut`; Phase 5, B121). */
export type InOutRow = Schemas['InOutRowOut'];

const FUND: Records = { resource: 'fund' };

/**
 * The home's funds, grocery first: their keepers, who has their cash now and
 * what waits (B12, B23). They have no month, so every page shares one read
 * (Phase 5, B118).
 */
export function getFunds() {
  return readRequest('funds', FUND);
}

/** A fund's money in and out this month, for Home (Phase 5, B121). */
export function getInOut(id: string) {
  return readRequest(`funds/${id}/in-out`, { resource: 'in-out' });
}

/** Rename a fund the home made (Phase 5, B133): the cached one follows. */
export function saveFundName(id: string, name: string) {
  return saveRequest('PUT', `funds/${id}`, { name }, FUND);
}

/** Close a fund the home made, once it is empty (Phase 5, B134). */
export function saveFundClosed(id: string) {
  return saveRequest('POST', `funds/${id}/close`, undefined, FUND);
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
