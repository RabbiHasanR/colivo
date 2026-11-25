import { SkipCache } from '@warp-drive/core/types/request';
import { apiUrl } from '../config';

/**
 * The API's answers are plain data, not WarpDrive records: every request
 * skips the cache, and lists are read again after each change (group 4
 * design sketch, Phase 1).
 */
const NO_CACHE = { [SkipCache]: true as const };

/** A request to the API with no body, never answered from the cache. */
export function apiRequest<M extends 'GET' | 'POST' | 'DELETE'>(
  method: M,
  path: string,
) {
  return { url: apiUrl(path), method, cacheOptions: NO_CACHE };
}

/** A request to the API with a JSON body, never answered from the cache. */
export function jsonRequest<M extends 'POST' | 'PATCH' | 'PUT'>(
  method: M,
  path: string,
  body: unknown,
) {
  return {
    url: apiUrl(path),
    method,
    body: JSON.stringify(body),
    headers: new Headers({ 'Content-Type': 'application/json' }),
    cacheOptions: NO_CACHE,
  };
}
