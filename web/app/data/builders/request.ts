import { SkipCache } from '@warp-drive/core/types/request';
import { apiUrl } from '../config';
import { cacheKey } from '../cache-key';

/** Answers never kept: log-in, codes, uploads, file links, `/me` (B75). */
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

/** What the store answers for a request naming its records (group 10). */
export interface Doc<T> {
  data: T;
  meta?: Record<string, unknown>;
}

/** What a cached read or a save says about its records (group 10). */
export interface Records {
  /** The record type of the answer, as `data/schemas.ts` names it. */
  resource: string;
  /** The field holding the list, when the answer is an object around one. */
  list?: string;
  /** The field naming a one-object answer's record, when it has no `id`. */
  id?: string;
}

/**
 * A read kept in the cache as `records` (B70): answered from it while
 * fresh, and marked stale with the other reads of its type (B72).
 */
export function readRequest(path: string, records: Records) {
  const url = apiUrl(path);
  return {
    url,
    method: 'GET' as const,
    options: { ...records },
    cacheOptions: { key: cacheKey(url), types: [records.resource] },
  };
}

/**
 * A save whose answer updates its records in the cache (B72). With
 * `replaces`, the answer also replaces that cached read (the rooms table).
 */
export function saveRequest<M extends 'POST' | 'PATCH' | 'PUT' | 'DELETE'>(
  method: M,
  path: string,
  body: unknown,
  records: Records & { replaces?: string },
) {
  const { replaces, ...options } = records;
  return {
    url: apiUrl(path),
    method,
    ...(body === undefined
      ? {}
      : {
          body: JSON.stringify(body),
          headers: new Headers({ 'Content-Type': 'application/json' }),
        }),
    options,
    // reload: a save always goes to the API, even under a cached key.
    cacheOptions: replaces
      ? { key: cacheKey(apiUrl(replaces)), reload: true }
      : {},
  };
}
