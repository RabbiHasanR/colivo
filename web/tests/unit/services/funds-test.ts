import { module, test } from 'qunit';
import { setupTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import type FundsService from 'colivo-web/services/funds';
import {
  GROCERY_FUND_ID,
  MARUF,
  fundsApi,
} from 'colivo-web/tests/helpers/funds';

interface Owner {
  lookup(name: string): unknown;
}

function fundsService(owner: Owner): FundsService {
  return owner.lookup('service:funds') as FundsService;
}

module('Unit | Service | funds', function (hooks) {
  setupTest(hooks);
  setupMsw(hooks);

  test('saving keepers updates the cached fund from the answer, with no second read', async function (assert) {
    // GIVEN the funds were read; nobody keeps the grocery fund
    // WHEN  the owner makes Maruf its keeper, and the funds are shown again
    // THEN  one read and one save are sent, and the grocery fund lists Maruf
    const log = requestLog();
    worker.use(log.handler, ...fundsApi());
    const funds = fundsService(this.owner);
    await funds.list();

    await funds.setKeepers(GROCERY_FUND_ID, [MARUF.id]);
    const [grocery] = await funds.list();

    assert.deepEqual(await log.sent(), [
      'GET funds',
      `PUT funds/${GROCERY_FUND_ID}/keepers`,
    ]);
    assert.deepEqual(grocery?.keepers, [{ id: MARUF.id, name: 'Maruf' }]);
  });
});
