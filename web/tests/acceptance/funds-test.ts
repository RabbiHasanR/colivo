import { module, test } from 'qunit';
import { click, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import { membersApi } from 'colivo-web/tests/helpers/members';
import {
  GROCERY_FUND_ID,
  MARUF,
  PEOPLE,
  fundsApi,
} from 'colivo-web/tests/helpers/funds';

module('Acceptance | funds', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    'acceptance: the owner adds a fund keeper on Settings → Funds',
    async function (assert) {
      // GIVEN the owner is logged in; nobody keeps either fund
      // WHEN  on Home settings → Grocery fund he presses "+ Maruf" under the
      //       grocery fund's keepers and saves
      // THEN  one save is sent, for the grocery fund, with Maruf; his chip
      //       reads "✓ Maruf"; the funds are not read again
      const log = requestLog();
      const sent: Record<string, string[]> = {};
      worker.use(
        log.handler,
        loggedInAs('owner'),
        ...membersApi(PEOPLE),
        ...fundsApi(undefined, sent),
      );
      await visit('/settings/funds');
      log.clear();

      await click(
        `[data-test-fund="grocery"] [data-test-keeper="${MARUF.id}"]`,
      );
      await click('[data-test-save-keepers]');

      assert.deepEqual(sent, { [GROCERY_FUND_ID]: [MARUF.id] });
      assert
        .dom(`[data-test-fund="grocery"] [data-test-keeper="${MARUF.id}"]`)
        .hasText('✓ Maruf');
      assert.deepEqual(await log.sent(), [
        `PUT funds/${GROCERY_FUND_ID}/keepers`,
      ]);
    },
  );
});
