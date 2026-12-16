import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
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
import {
  type HandoverFields,
  RECEIPT_ID,
  entry,
  saveHandoverApi,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  HOME_FUND_ID,
  SHUSIL,
  fundsApi,
  groceryFund,
  holder,
  homeFund,
  keeper,
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';
import HandoverPage from 'colivo-web/components/funds/handover-page';

/** 10 am in Dhaka on 12 Dec 2026. */
const now = new Date('2026-12-12T04:00:00Z');

const texts = (selector: string) =>
  findAll(selector).map((each) => each.textContent?.trim());

/** Shusil keeps both funds: ৳140 of the grocery fund, ৳1,000 of the home fund. */
const funds = [
  groceryFund({
    keepers: [keeper(SHUSIL)],
    holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, '140.00')],
  }),
  homeFund({
    keepers: [keeper(SHUSIL)],
    holders: [holder(owner, '3120.00', 'owner'), holder(SHUSIL, '1000.00')],
  }),
];

module('Integration | Component | funds/handover-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  hooks.beforeEach(function () {
    this.owner.lookup('service:session').me = me('member', {
      id: SHUSIL.id,
      name: 'Shusil',
    });
    this.owner.lookup('service:funds').shown = funds;
  });

  test('a holder hands cash of a fund to another holder, with a photo', async function (assert) {
    // GIVEN Shusil keeps both funds and holds ৳1,000 of the home fund and
    //       ৳140 of the grocery fund; Rabbi (owner) holds both
    // WHEN  Hand over cash opens on the home fund, and she chooses Rabbi,
    //       ৳1,000 and a photo, and sends it
    // THEN  Which fund lists Home fund and Grocery fund, the home fund
    //       chosen; Give it to lists Rabbi only; it reads "You hold ৳1,000
    //       of this fund" and "Send to Rabbi to confirm"; one handover is
    //       sent: the home fund, Rabbi, the cash held, today, ৳1,000 and
    //       the photo
    const sent: HandoverFields[] = [];
    worker.use(
      ...fundsApi(funds),
      ...uploadsApi(),
      saveHandoverApi(
        (fields) => entry({ id: fields.id, kind: 'handover' }),
        sent,
      ),
    );
    await render(
      <template><HandoverPage @fund="home" @now={{now}} /></template>,
    );

    assert.deepEqual(texts('[data-test-handover-fund]'), [
      'Home fund',
      'Grocery fund',
    ]);
    assert.dom('[data-test-handover-fund="home"] input').isChecked();
    assert.deepEqual(texts('[data-test-handover-to]'), ['Rabbi Hasan · owner']);
    assert
      .dom('[data-test-handover-held]')
      .hasText('You hold ৳1,000 of this fund');

    await click(`[data-test-handover-to="${owner.id}"]`);
    await fillIn('[data-test-handover-amount]', '1000');
    await triggerEvent('[data-test-handover-photo] input', 'change', {
      files: [pngFile('handover.png')],
    });

    assert.dom('[data-test-save-handover]').hasText('Send to Rabbi to confirm');

    await click('[data-test-save-handover]');

    assert.strictEqual(sent.length, 1);
    const { id, ...fields } = sent[0]!;
    assert.ok(id);
    assert.deepEqual(fields, {
      fund_id: HOME_FUND_ID,
      holder_id: owner.id,
      from: 'held',
      occurred_on: '2026-12-12',
      amount: '1000',
      receipt_id: RECEIPT_ID,
    });
  });

  test('more than I can hand over says so and cannot be sent', async function (assert) {
    // GIVEN Shusil holds ৳140 of the grocery fund
    // WHEN  on the grocery fund she chooses Rabbi and types ৳500
    // THEN  the hint reads "You hold only ৳140 of the grocery fund, so you
    //       can't hand over more." and the button "Can't send: more than
    //       you hold", disabled
    await render(
      <template><HandoverPage @fund="grocery" @now={{now}} /></template>,
    );

    await click(`[data-test-handover-to="${owner.id}"]`);
    await fillIn('[data-test-handover-amount]', '500');

    assert
      .dom('[data-test-handover-hint]')
      .hasText(
        "You hold only ৳140 of the grocery fund, so you can't hand over more.",
      );
    assert
      .dom('[data-test-save-handover]')
      .hasText("Can't send: more than you hold")
      .isDisabled();
  });

  test('− and + change the amount by ৳50, and it can be typed', async function (assert) {
    // GIVEN Hand over cash on the home fund, with nothing typed
    // WHEN  Shusil presses + twice and − once, then types ৳140.50 and
    //       presses +
    // THEN  the amount reads 50, 100, 50, then 190.50; − never goes
    //       below 50
    await render(
      <template><HandoverPage @fund="home" @now={{now}} /></template>,
    );
    const amounts: string[] = [];
    const read = () =>
      amounts.push(
        (
          document.querySelector(
            '[data-test-handover-amount]',
          ) as HTMLInputElement
        ).value,
      );

    await click('[data-test-handover-more]');
    read();
    await click('[data-test-handover-more]');
    read();
    await click('[data-test-handover-less]');
    read();
    await click('[data-test-handover-less]');
    read();
    await fillIn('[data-test-handover-amount]', '140.50');
    await click('[data-test-handover-more]');
    read();

    assert.deepEqual(amounts, ['50', '100', '50', '50', '190.50']);
  });

  const refusals = [
    // [status, the API's words]
    [400, "Can't send: more than you hold."],
    [404, 'Member not found.'],
    [409, 'That entry was already saved with other details.'],
  ] as const;
  for (const [status, words] of refusals) {
    test(`shows the API's refusal and keeps what was typed (${status})`, async function (assert) {
      // GIVEN the API refuses the handover with ${status}: ${words}
      // WHEN  Shusil hands Rabbi ৳1,000 of the home fund
      // THEN  Hand over cash shows the API's words; Rabbi and ৳1,000 stay
      worker.use(
        http.post('*/api/v1/entries/handover', () =>
          HttpResponse.json(
            { success: false, message: words, errors: [words] },
            { status },
          ),
        ),
      );
      await render(
        <template><HandoverPage @fund="home" @now={{now}} /></template>,
      );
      await click(`[data-test-handover-to="${owner.id}"]`);
      await fillIn('[data-test-handover-amount]', '1000');

      await click('[data-test-save-handover]');

      assert.dom('[data-test-handover-error]').hasText(words);
      assert.dom(`[data-test-handover-to="${owner.id}"] input`).isChecked();
      assert.dom('[data-test-handover-amount]').hasValue('1000');
    });
  }
});
