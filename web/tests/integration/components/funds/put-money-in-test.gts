import { module, test } from 'qunit';
import {
  click,
  fillIn,
  findAll,
  render,
  triggerEvent,
} from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  RECEIPT_ID,
  type FundInFields,
  entry,
  saveFundInApi,
} from 'colivo-web/tests/helpers/entries';
import {
  GROCERY_FUND_ID,
  HIJAM,
  MARUF,
  SHUSIL,
  groceryFund,
  holder,
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';
import PutMoneyIn from 'colivo-web/components/funds/put-money-in';

/** Rabbi (owner) and Shusil (a keeper) hold the grocery fund. */
const fund = groceryFund({
  holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL)],
});

const texts = (selector: string) =>
  findAll(selector).map((each) => each.textContent?.trim());

const noop = () => {};

module('Integration | Component | funds/put-money-in', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("a member's money put in names who got it and waits for them", async function (assert) {
    // GIVEN Maruf (a member) is logged in; Rabbi and Shusil hold the fund
    // WHEN  he saves before choosing who got it, then chooses Shusil and
    //       saves ৳2,000 put in on 12 Dec, with a receipt
    // THEN  Who got it lists the holders and there is no Who gave it; the
    //       first save asks who got it and sends nothing; the form says
    //       Shusil confirms it; one save is sent with the fund, Shusil, the
    //       date, the amount and the receipt
    const sent: FundInFields[] = [];
    worker.use(
      ...uploadsApi(),
      saveFundInApi(
        (fields) => entry({ id: fields.id, kind: 'fund_in' }),
        sent,
      ),
    );
    this.owner.lookup('service:session').me = me('member');
    await render(
      <template><PutMoneyIn @fund={{fund}} @onClose={{noop}} /></template>,
    );

    assert.deepEqual(texts('[data-test-who-got-it]'), [
      'Rabbi Hasan',
      'Shusil',
    ]);
    assert.dom('[data-test-who-gave-it]').doesNotExist();
    await fillIn('[data-test-fund-in-date]', '2026-12-12');
    await fillIn('[data-test-fund-in-amount]', '2000');
    await triggerEvent('[data-test-fund-in-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-fund-in]');
    assert
      .dom('[data-test-field="holder_id"]')
      .includesText('Choose who got the money.');
    assert.strictEqual(sent.length, 0);

    await click(`[data-test-who-got-it="${SHUSIL.id}"]`);
    assert
      .dom('[data-test-fund-in-who-confirms]')
      .hasText('Shusil confirms it before it counts.');
    await click('[data-test-save-fund-in]');

    assert.strictEqual(sent.length, 1);
    const { id, ...fields } = sent[0]!;
    assert.ok(id, 'a new id');
    assert.deepEqual(fields, {
      fund_id: GROCERY_FUND_ID,
      holder_id: SHUSIL.id,
      occurred_on: '2026-12-12',
      amount: '2000',
      receipt_id: RECEIPT_ID,
    });
  });

  test('a holder who got the money names who gave it; it is saved right away', async function (assert) {
    // GIVEN Shusil (a keeper) is logged in; Hijam, Maruf and Shusil are the
    //       home's current members
    // WHEN  he chooses himself under Who got it, and Maruf under Who gave it,
    //       and saves ৳2,000 with a receipt
    // THEN  Who gave it lists the members A to Z; the form says it is saved
    //       right away; the save names Maruf as the giver
    const sent: FundInFields[] = [];
    worker.use(
      ...uploadsApi(),
      saveFundInApi(
        (fields) => entry({ id: fields.id, kind: 'fund_in' }),
        sent,
      ),
    );
    this.owner.lookup('service:session').me = me('member', {
      id: SHUSIL.id,
      name: 'Shusil',
    });
    const members = [SHUSIL, MARUF, HIJAM];
    await render(
      <template>
        <PutMoneyIn @fund={{fund}} @members={{members}} @onClose={{noop}} />
      </template>,
    );

    await click(`[data-test-who-got-it="${SHUSIL.id}"]`);
    assert.deepEqual(texts('[data-test-who-gave-it] option'), [
      'Hijam Shusil',
      'Maruf',
      'Shusil',
    ]);
    assert
      .dom('[data-test-fund-in-who-confirms]')
      .includesText('Saved right away');
    await fillIn('[data-test-who-gave-it]', MARUF.id);
    await fillIn('[data-test-fund-in-amount]', '2000');
    await triggerEvent('[data-test-fund-in-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-fund-in]');

    assert.deepEqual(
      sent.map(({ member_id, holder_id }) => [member_id, holder_id]),
      [[MARUF.id, SHUSIL.id]],
    );
  });
});
