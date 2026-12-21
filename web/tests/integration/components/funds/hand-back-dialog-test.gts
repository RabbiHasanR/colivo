import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { click, fillIn, findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import {
  type HandoverFields,
  entry,
  saveHandoverApi,
} from 'colivo-web/tests/helpers/entries';
import {
  GROCERY_FUND_ID,
  MARUF,
  SHUSIL,
  fundsApi,
  groceryFund,
  holder,
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';
import HandBackDialog from 'colivo-web/components/funds/hand-back-dialog';

/** Rabbi (owner), Shusil and Maruf (keepers) hold the grocery fund. */
const fund = groceryFund({
  holders: [
    holder(owner, '0.00', 'owner'),
    holder(SHUSIL, '1500.00'),
    holder(MARUF),
  ],
});

/** 10 am in Dhaka on 12 Dec 2026. */
const now = new Date('2026-12-12T04:00:00Z');

/** A UUID, as the dialog makes one for each hand-back (NFR-08). */
const UUID =
  /^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

const texts = (selector: string) =>
  findAll(selector).map((each) => each.textContent?.trim());

module('Integration | Component | funds/hand-back-dialog', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('a shopper hands the leftover back to a holder of the grocery fund', async function (assert) {
    // GIVEN Rabbi, Shusil and I (Maruf) hold the grocery fund, and I have
    //       grocery money left that was given to me
    // WHEN  the hand-back dialog opens, and I choose Shusil and ৳80, and
    //       hand it back
    // THEN  Give it to lists Rabbi Hasan and Shusil (not me); the button
    //       reads "Hand back ৳80 to Shusil"; it sends the given money to
    //       Shusil, dated today, and the dialog closes
    const sent: HandoverFields[] = [];
    worker.use(
      ...fundsApi([fund]),
      saveHandoverApi((fields) => entry({ id: fields.id }), sent),
    );
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    let closed = false;
    const close = () => (closed = true);
    await render(
      <template>
        <HandBackDialog @fund={{fund}} @onClose={{close}} @now={{now}} />
      </template>,
    );

    assert.deepEqual(texts('[data-test-hand-back-to]'), [
      'Rabbi Hasan',
      'Shusil',
    ]);
    await click(`[data-test-hand-back-to="${SHUSIL.id}"] input`);
    await fillIn('[data-test-hand-back-amount]', '80');
    assert.dom('[data-test-save-hand-back]').hasText('Hand back ৳80 to Shusil');
    await click('[data-test-save-hand-back]');

    assert.deepEqual(sent, [
      {
        id: sent[0]!.id,
        fund_id: GROCERY_FUND_ID,
        holder_id: SHUSIL.id,
        from: 'given',
        occurred_on: '2026-12-12',
        amount: '80',
      },
    ]);
    assert.true(UUID.test(sent[0]!.id));
    assert.true(closed);
  });
  const refusals = [
    // [status, the API's words]
    [400, "Can't send: more than you hold."],
    [404, 'Member not found.'],
    [409, 'That entry was already saved with other details.'],
  ] as const;
  for (const [status, words] of refusals) {
    test(`shows the API's refusal and stays open (${status})`, async function (assert) {
      // GIVEN the API refuses the hand-back with ${status}: ${words}
      // WHEN  I hand ৳80 back to Shusil
      // THEN  the dialog shows the API's words and stays open
      worker.use(
        http.post('*/api/v1/entries/handover', () =>
          HttpResponse.json(
            { success: false, message: words, errors: [words] },
            { status },
          ),
        ),
      );
      this.owner.lookup('service:session').me = me('member', {
        id: MARUF.id,
        name: MARUF.name,
      });
      let closed = false;
      const close = () => (closed = true);
      await render(
        <template>
          <HandBackDialog @fund={{fund}} @onClose={{close}} @now={{now}} />
        </template>,
      );
      await click(`[data-test-hand-back-to="${SHUSIL.id}"] input`);
      await fillIn('[data-test-hand-back-amount]', '80');

      await click('[data-test-save-hand-back]');

      assert.dom('[data-test-hand-back-error]').hasText(words);
      assert.false(closed);
    });
  }
});
