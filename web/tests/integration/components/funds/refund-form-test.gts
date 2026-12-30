import { module, test } from 'qunit';
import {
  click,
  fillIn,
  findAll,
  render,
  select,
  triggerEvent,
} from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { me } from 'colivo-web/tests/helpers/accounts';
import {
  type RefundFields,
  RECEIPT_ID,
  refundEntry,
  saveRefundApi,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  HIJAM,
  HOME_FUND_ID,
  PEOPLE,
  groceryFund,
  holder,
  homeFund,
  GROCERY_FUND_ID,
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import RefundForm from 'colivo-web/components/funds/refund-form';

const texts = (selector: string) =>
  findAll(selector).map((each) => each.textContent?.trim());

module('Integration | Component | funds/refund-form', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('the owner refunds a member, which is not an expense', async function (assert) {
    // GIVEN Rabbi (owner) holds ৳3,120 of the home fund
    // WHEN  he chooses Hijam, ৳500 on 12 Dec by bKash, transaction ID
    //       9XK2M4, adds a receipt and refunds it
    // THEN  Who gets the money? offers everyone but him; it says a refund
    //       isn't an expense and lowers the home fund; one refund is sent
    const funds = [
      groceryFund(),
      homeFund({ holders: [holder(owner, '3120.00', 'owner')] }),
    ];
    const sent: RefundFields[] = [];
    worker.use(
      ...uploadsApi(),
      saveRefundApi((fields) => refundEntry({ id: fields.id }), sent),
    );
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });
    await render(
      <template><RefundForm @funds={{funds}} @members={{PEOPLE}} /></template>,
    );
    assert.deepEqual(texts('[data-test-refund-to] option'), [
      'Choose who gets it',
      'Hijam Shusil',
      'Maruf',
      'Shusil',
    ]);
    assert
      .dom(`[data-test-refund-fund="${HOME_FUND_ID}"]`)
      .hasText('Home fund · you hold ৳3,120');
    assert
      .dom('[data-test-refund-hint]')
      .hasText(
        'Not an expense: it gives a member back money they paid in. It lowers the home fund once they confirm they got it.',
      );

    await select('[data-test-refund-to]', HIJAM.id);
    await fillIn('[data-test-refund-amount]', '500');
    await fillIn('[data-test-refund-date]', '2026-12-12');
    await fillIn('[data-test-refund-ref]', '9XK2M4');
    await triggerEvent('[data-test-refund-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-refund]');

    assert.deepEqual(sent, [
      {
        id: sent[0]!.id,
        fund_id: HOME_FUND_ID,
        member_id: HIJAM.id,
        occurred_on: '2026-12-12',
        amount: '500',
        method: 'bkash',
        transaction_ref: '9XK2M4',
        receipt_id: RECEIPT_ID,
      },
    ]);
  });

  const held = [
    // [the case, his cash of each fund, what is listed, the fund chosen]
    [
      'both',
      { home: '2000.00', grocery: '500.00' },
      ['Home fund · you hold ৳2,000', 'Grocery fund · you hold ৳500'],
      HOME_FUND_ID,
    ],
    [
      'only the home fund',
      { home: '2000.00', grocery: '0.00' },
      ['Home fund · you hold ৳2,000'],
      HOME_FUND_ID,
    ],
    [
      'only the grocery fund',
      { home: '0.00', grocery: '500.00' },
      ['Grocery fund · you hold ৳500'],
      GROCERY_FUND_ID,
    ],
    [
      'the home fund, ৳800 of it locked in a handover',
      { home: '2000.00', grocery: '0.00', locked: '800.00', left: '1200.00' },
      ['Home fund · you hold ৳1,200'],
      HOME_FUND_ID,
    ],
  ] as const;
  for (const [what, cash, listed, chosen] of held) {
    test(`Which fund? lists the funds I hold cash of: ${what}`, async function (assert) {
      // GIVEN Rabbi (owner) holds cash of ${what}
      // WHEN  he opens Refund a member
      // THEN  Which fund? lists ${listed.join(' and ')}, the first chosen
      const home = holder(owner, cash.home, 'owner');
      if ('locked' in cash) {
        home.locked = cash.locked;
        home.can_spend = cash.left;
      }
      const funds = [
        homeFund({ holders: [home] }),
        groceryFund({ holders: [holder(owner, cash.grocery, 'owner')] }),
      ];
      this.owner.lookup('service:session').me = me('owner', { id: owner.id });

      await render(
        <template>
          <RefundForm @funds={{funds}} @members={{PEOPLE}} />
        </template>,
      );

      assert.deepEqual(texts('[data-test-refund-fund]'), [...listed]);
      assert.dom(`[data-test-refund-fund="${chosen}"] input`).isChecked();
    });
  }

  test('the grocery fund chosen, the hint says it lowers it', async function (assert) {
    // GIVEN Rabbi (owner) holds cash of both funds
    // WHEN  he chooses the grocery fund
    // THEN  the hint says the refund lowers the grocery fund
    const funds = [
      homeFund({ holders: [holder(owner, '2000.00', 'owner')] }),
      groceryFund({ holders: [holder(owner, '500.00', 'owner')] }),
    ];
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });
    await render(
      <template><RefundForm @funds={{funds}} @members={{PEOPLE}} /></template>,
    );

    await click(`[data-test-refund-fund="${GROCERY_FUND_ID}"]`);

    assert
      .dom('[data-test-refund-hint]')
      .includesText('It lowers the grocery fund once they confirm');
  });

  test('with no cash in any fund, there is nothing to refund from', async function (assert) {
    // GIVEN Rabbi (owner) holds ৳0 of both funds
    // WHEN  he opens Refund a member
    // THEN  it says "You hold no cash to refund from.", with no form
    const none = [holder(owner, '0.00', 'owner')];
    const funds = [homeFund({ holders: none }), groceryFund({ holders: none })];
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });

    await render(
      <template><RefundForm @funds={{funds}} @members={{PEOPLE}} /></template>,
    );

    assert
      .dom('[data-test-no-cash-to-refund]')
      .hasText('You hold no cash to refund from.');
    assert.dom('[data-test-refund-form]').doesNotExist();
  });
});
