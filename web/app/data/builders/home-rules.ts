import { SkipCache } from '@warp-drive/core/types/request';
import { apiUrl } from '../config';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** The home's rules (`HomeRulesOut`), and what saving them sends. */
export type HomeRules = Schemas['HomeRulesOut'];
export type HomeRulesFields = Schemas['HomeRulesIn'];

const NO_CACHE = { [SkipCache]: true as const };

/** The home's rules; null until the owner first saves them. */
export function getHomeRules() {
  return {
    url: apiUrl('home/rules'),
    method: 'GET' as const,
    cacheOptions: NO_CACHE,
  };
}

/** Save the home's rules, from today (owner only). */
export function saveHomeRules(fields: HomeRulesFields) {
  return {
    url: apiUrl('home/rules'),
    method: 'PUT' as const,
    body: JSON.stringify(fields),
    headers: new Headers({ 'Content-Type': 'application/json' }),
    cacheOptions: NO_CACHE,
  };
}
