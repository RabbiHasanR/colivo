import { http } from 'msw';

/** Long enough for a background read to have reached the network. */
const BACKGROUND_MS = 60;

/**
 * Every request to the API, in order, as "GET members?status=past". Put its
 * `handler` before the ones that answer; `clear()` starts afresh.
 */
export function requestLog() {
  let sent: string[] = [];
  return {
    handler: http.all('*/api/v1/*', ({ request }) => {
      const url = new URL(request.url);
      const path = url.pathname.replace(/^.*\/api\/v1\//, '');
      sent.push(`${request.method} ${path}${url.search}`);
      return undefined;
    }),
    /**
     * What was sent since the start, or since `clear()`. It waits a moment
     * first: test waiters don't track the cache's background reads, so one
     * could start just after a click has settled.
     */
    async sent(): Promise<string[]> {
      await new Promise((resolve) => setTimeout(resolve, BACKGROUND_MS));
      return sent;
    },
    clear(): void {
      sent = [];
    },
  };
}
