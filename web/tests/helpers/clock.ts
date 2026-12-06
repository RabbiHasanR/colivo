import { waitUntil } from '@ember/test-helpers';

/**
 * A clock tests can move forward, so a list is "read two minutes ago" without
 * waiting: `Date.now()` and `new Date()` are ahead by the minutes passed.
 * Timers keep running at their normal speed. Put back after each test.
 *
 * @param hooks The QUnit hooks of the module.
 * @returns `forward(minutes)`, to move the clock.
 */
export function setupClock(hooks: NestedHooks) {
  const RealDate = globalThis.Date;
  let ahead = 0;

  class MovedDate extends RealDate {
    constructor(...args: [] | [string | number | Date]) {
      if (args.length === 0) super(MovedDate.now());
      else super(args[0]);
    }

    static override now(): number {
      return RealDate.now() + ahead;
    }
  }

  hooks.beforeEach(function () {
    ahead = 0;
    globalThis.Date = MovedDate as DateConstructor;
  });

  hooks.afterEach(function () {
    globalThis.Date = RealDate;
  });

  return {
    forward(minutes: number): void {
      ahead += minutes * 60_000;
    },
  };
}

/**
 * Wait until the code countdown reads like `text`: it ticks once a second,
 * and test waiters don't track that.
 */
export async function codeTimerReads(text: RegExp): Promise<void> {
  const shown = () =>
    (document.querySelector('[data-test-code-timer]')?.textContent ?? '')
      .trim()
      .replace(/\s+/g, ' ');
  await waitUntil(() => text.test(shown()), {
    timeout: 2500,
    timeoutMessage: `The countdown never read ${text}`,
  });
}
