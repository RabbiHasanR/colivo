/**
 * The cache key of every cached read starts with this tab's cache number
 * (group 10). Emptying the cache moves to a new number, so nothing read
 * before (another home, another person) can answer again.
 */
let current = 0;

/** The key a cached read of `url` is kept under. */
export function cacheKey(url: string): string {
  return `${current}:${url}`;
}

/** Start a new cache number: every earlier read is forgotten. */
export function nextCacheNumber(): void {
  current += 1;
}
