import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { setupTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import type FundsService from 'colivo-web/services/funds';
import {
  GROCERY_FUND_ID,
  MARUF,
  fundsApi,
  groceryFund,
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

  test("going back to a month shows that month's funds", async function (assert) {
    // GIVEN November's funds, with ৳11 put in, were read, then December's,
    //       with ৳12
    // WHEN  November's are shown again, then December's
    // THEN  each time it is that month's money put in
    worker.use(
      http.get('*/api/v1/funds', ({ request }) => {
        const month = new URL(request.url).searchParams.get('month');
        const put_in_total = month === '2026-11-01' ? '11.00' : '12.00';
        return HttpResponse.json({
          success: true,
          message: 'Funds',
          data: [groceryFund({ put_in_total })],
        });
      }),
    );
    const funds = fundsService(this.owner);
    await funds.list('2026-11-01');
    await funds.list('2026-12-01');

    const [november] = await funds.list('2026-11-01');
    assert.strictEqual(november?.put_in_total, '11.00');
    const [december] = await funds.list('2026-12-01');
    assert.strictEqual(december?.put_in_total, '12.00');
  });
});
