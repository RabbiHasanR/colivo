import { service } from '@ember/service';
import { useLegacyStore } from '@warp-drive/legacy';
import { JSONAPICache } from '@warp-drive/json-api';
import type { StoreRequestInput } from '@warp-drive/core';
import type { ResourceKey } from '@warp-drive/core/types/identifier';
import type {
  RequestInfo,
  StructuredDataDocument,
} from '@warp-drive/core/types/request';
import type { CollectionResourceDocument } from '@warp-drive/core/types/spec/json-api-raw';
import type {
  Future,
  Handler as WarpDriveHandler,
} from '@warp-drive/core/request';
import { DefaultCachePolicy } from '@warp-drive/core/store';
import { nextCacheNumber } from '../data/cache-key';
import { schemas } from '../data/schemas';
import { ErrorHandler } from '../data/handlers/errors';
import { createAuthHandler } from '../data/handlers/auth';
import { createEnvelopeHandler } from '../data/handlers/api-envelope';
import { createErrorWatchHandler } from '../data/handlers/error-watch';
import type { readRequest } from '../data/builders/request';
import { createRecordsHandler } from '../data/handlers/records';
import type { Handler } from '../data/handlers/types';
import type { ApiError } from '../utils/api-error';
import type SessionService from './session';
import type CurrentHomeService from './current-home';

/**
 * Our handlers use the small structural types in data/handlers/types.ts, so
 * their unit tests need no store. WarpDrive's own types differ only in the
 * generic return (Future vs Promise, ResponseInfo); the acceptance tests
 * run these handlers in the real store, which proves they fit at runtime.
 * This is the one place the two are joined.
 */
function asWarpDriveHandler(handler: Handler): WarpDriveHandler {
  return handler as unknown as WarpDriveHandler;
}

/** Set by the store once it exists, so the handlers can reach the session. */
let onSessionEnded: () => void = () => {};
let onForbidden: (error: ApiError) => void = () => {};
let homeId: () => string | null = () => null;

/** A cached read's request, as `readRequest` builds it. */
type CachedRead = ReturnType<typeof readRequest>;

/**
 * How long a cached read stays fresh, and when it must be read again (B71):
 * before the 5-minute photo links in it end (B100).
 */
export const FRESH_FOR_MS = 60 * 1000;
export const KEPT_FOR_MS = 4 * 60 * 1000;

/**
 * Requests go through: the cache (B70) -> session end -> role check ->
 * errors -> auth -> records -> envelope -> fetch (added by useLegacyStore).
 * Only app/data talks HTTP.
 */
const policy = new DefaultCachePolicy({
  apiCacheSoftExpires: FRESH_FOR_MS,
  apiCacheHardExpires: KEPT_FOR_MS,
  // Tests see the same freshness as the app.
  disableTestOptimization: true,
});

const BaseStore = useLegacyStore({
  linksMode: false,
  cache: JSONAPICache,
  policy,
  handlers: [
    createErrorWatchHandler('unauthorized', () => onSessionEnded()),
    createErrorWatchHandler('forbidden', (error) => onForbidden(error)),
    ErrorHandler,
    createAuthHandler(() => homeId()),
    createRecordsHandler(),
    createEnvelopeHandler(),
  ].map(asWarpDriveHandler),
  schemas,
});

/**
 * The app's store. A 401 on any request means the session ended: the session
 * service then forgets who was logged in and goes to log-in. A 403 makes it
 * check why: they left the home, or their role changed meanwhile.
 */
export default class Store extends BaseStore {
  @service declare session: SessionService;
  @service declare currentHome: CurrentHomeService;

  constructor(...args: ConstructorParameters<typeof BaseStore>) {
    super(...args);
    onSessionEnded = () => this.session.expire();
    onForbidden = (error) => void this.session.forbidden(error);
    homeId = () => this.currentHome.homeId;
  }

  /**
   * Send a request. A save that replaces a cached read (`replaces` in
   * `saveRequest`: the rooms table, the home rules) is kept under a key of
   * its own; only when it succeeds does its answer become that read (B63),
   * so a refusal never empties the page.
   */
  override request<RT>(requestConfig: StoreRequestInput<RT>): Future<RT> {
    const future = super.request<RT>(requestConfig);
    const options = requestConfig.options as { replaces?: unknown } | undefined;
    const read = options?.replaces;
    if (typeof read === 'string') {
      future.then(
        // The same request WarpDrive keyed the save by.
        () => this.keepAsRead(requestConfig as RequestInfo, read),
        () => {},
      );
    }
    return future;
  }

  /** Keep a save's answer, as it was cached, as the read it replaces. */
  private keepAsRead(save: RequestInfo, read: string): void {
    const saved = this.cacheKeyManager.getOrCreateDocumentIdentifier(save);
    const answer = saved && this.cache.peekRequest(saved);
    if (!answer?.content || !('data' in answer.content)) return;
    // The cache keeps its records by key; put takes a JSON:API document.
    const { data, meta } = answer.content;
    const asResource = (key: ResourceKey) => ({
      type: key.type,
      id: key.id ?? '',
      attributes: this.plainAttributes(key),
    });
    this.cache.put({
      request: {
        ...answer.request,
        method: 'GET',
        cacheOptions: { key: read },
      },
      response: answer.response,
      content: {
        data: Array.isArray(data)
          ? data.map(asResource)
          : data && asResource(data),
        ...(meta ? { meta } : {}),
      },
    } as StructuredDataDocument<CollectionResourceDocument>);
  }

  /** A cached record's attributes, as the API sent them. */
  private plainAttributes(key: ResourceKey): Record<string, unknown> {
    const resource = this.cache.peek(key) as { attributes?: object } | null;
    return { ...resource?.attributes };
  }

  /**
   * Forget everything read so far (B73, B74): on switching home, log out,
   * the session ending, and a 403 that changed what this person may see.
   */
  clearCache(): void {
    nextCacheNumber();
    this.unloadAll();
  }

  /**
   * Read a list that is on screen again if it was kept too long: the page
   * stayed open, and the photo links in its records may have ended (B100).
   */
  async renewIfOld(list: CachedRead): Promise<void> {
    const key = this.cacheKeyManager.peekRequestKey(list);
    if (key && policy.isHardExpired(key, this)) await this.request(list);
  }

  /**
   * Put a saved record into a cached list, if that list was read (B72): at
   * `index`, or last.
   */
  addToList(list: CachedRead, type: string, id: string, index?: number): void {
    const key = this.cacheKeyManager.peekRequestKey(list);
    if (!key) return;
    const value = this.recordKey(type, id);
    this.cache.patch({ op: 'add', record: key, field: 'data', value, index });
  }

  /**
   * A record as a save answered it: the cached one takes it, and one that is
   * new goes last in `list`, if that list was read (Phase 5, B127).
   */
  updateOrAddToList(
    list: CachedRead,
    type: string,
    { id, ...attributes }: { id: string },
  ): void {
    const record = this.recordKey(type, id);
    if (this.cache.peek(record)) {
      this.updateIfRead(type, id, attributes);
      return;
    }
    if (!this.cacheKeyManager.peekRequestKey(list)) return;
    const value = { type, id, attributes };
    this.cache.patch({ op: 'add', record, value });
    this.addToList(list, type, id);
  }

  /** Take a record out of a cached list, if that list was read (B72). */
  removeFromList(list: CachedRead, type: string, id: string): void {
    const key = this.cacheKeyManager.peekRequestKey(list);
    if (!key) return;
    const value = this.recordKey(type, id);
    this.cache.patch({ op: 'remove', record: key, field: 'data', value });
  }

  /** Set one field of a cached record: the home's landlord (B72). */
  setField(type: string, id: string, field: string, value: unknown): void {
    const record = this.recordKey(type, id);
    this.cache.patch({ op: 'update', record, field, value: value as never });
  }

  /** Set fields of a record, if it was read: your own row on Members (B72). */
  updateIfRead(type: string, id: string, fields: object): void {
    if (!this.cache.peek(this.recordKey(type, id))) return;
    for (const [field, value] of Object.entries(fields)) {
      this.setField(type, id, field, value);
    }
  }

  /** A cached record as plain data, the way the API sent it. */
  plain<T>(type: string, id: string): T {
    const resource = this.cache.peek(this.recordKey(type, id)) as {
      attributes?: object;
    } | null;
    return { id, ...resource?.attributes } as T;
  }

  /**
   * Cached records as plain data: a page keeps these when emptying the
   * cache (choosing a home) must not take them off it.
   */
  plainList<T>(type: string, records: ReadonlyArray<{ id: string }>): T[] {
    return records.map(({ id }) => this.plain<T>(type, id));
  }

  /** One cached read is read again when next shown, if it was read (B62). */
  markRequestStale(read: CachedRead): void {
    const key = this.cacheKeyManager.peekRequestKey(read);
    if (key) policy.invalidateRequest(key, this);
  }

  /** Cached reads of `type` are read again when next shown (B72). */
  markStale(type: string): void {
    policy.invalidateRequestsForType(type, this);
  }

  private recordKey(type: string, id: string) {
    return this.cacheKeyManager.getOrCreateRecordIdentifier({ type, id });
  }
}

declare module '@ember/service' {
  interface Registry {
    store: Store;
  }
}
