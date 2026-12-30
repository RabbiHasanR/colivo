import { module, test } from 'qunit';
import { setupTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import type FundsService from 'colivo-web/services/funds';
import { movesApi } from 'colivo-web/tests/helpers/entries';
import {
  GROCERY_FUND_ID,
  MARUF,
  fundsApi,
  SOFA_ID,
  closeFundApi,
  groceryFund,
  homeFund,
  newSofa,
  renameFundApi,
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

  test('after a rename the moves are read again when next shown, and the funds are not', async function (assert) {
    // GIVEN the funds and December's moves were read; the home made New sofa
    // WHEN  the owner renames it "Sofa and table", and Funds is opened
    // THEN  only the moves are read again; the funds say its new name
    const log = requestLog();
    const sofa = newSofa();
    worker.use(
      log.handler,
      ...fundsApi([groceryFund(), homeFund(), sofa]),
      renameFundApi(sofa),
      movesApi(),
    );
    const funds = fundsService(this.owner);
    const entries = this.owner.lookup('service:entries');
    await funds.list();
    await entries.openMoves();
    entries.closeFunds();
    log.clear();

    await funds.rename(SOFA_ID, 'Sofa and table');
    await entries.openMoves();
    const listed = await funds.list();

    assert.deepEqual(await log.sent(), [
      `PUT funds/${SOFA_ID}`,
      'GET entries/moves',
    ]);
    assert.strictEqual(listed[2]?.name, 'Sofa and table');
  });

  test('a closed fund leaves the cached list, with nothing read', async function (assert) {
    // GIVEN the funds were read; the home made New sofa
    // WHEN  the owner closes it, and the funds are shown again
    // THEN  one save is sent, and only the two starting funds are listed
    const log = requestLog();
    const sofa = newSofa();
    worker.use(
      log.handler,
      ...fundsApi([groceryFund(), homeFund(), sofa]),
      closeFundApi(sofa),
    );
    const funds = fundsService(this.owner);
    await funds.list();
    log.clear();

    await funds.close(SOFA_ID);
    const listed = await funds.list();

    assert.deepEqual(await log.sent(), [`POST funds/${SOFA_ID}/close`]);
    assert.deepEqual(
      listed.map(({ kind }) => kind),
      ['grocery', 'home'],
    );
  });
});
