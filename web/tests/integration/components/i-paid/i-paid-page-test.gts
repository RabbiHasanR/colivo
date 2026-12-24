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
import {
  entriesMonth,
  entry,
  saveFundInApi,
  saveGroceriesApi,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  HIJAM,
  MARUF,
  groceryFund,
  holder,
  homeFund,
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';
import {
  COOK,
  COOK_BILL_ID,
  billsToPay,
  billsToPayApi,
  payBillApi,
  toPayLine,
} from 'colivo-web/tests/helpers/bills';
import IPaidPage from 'colivo-web/components/i-paid/i-paid-page';

/** Rabbi (owner) and Hijam (manager) hold both funds. */
const holders = [
  holder(owner, '0.00', 'owner'),
  holder(HIJAM, '0.00', 'manager'),
];
const funds = [groceryFund({ holders }), homeFund({ holders })];

const texts = (selector: string) =>
  findAll(selector).map((each) => each.textContent?.trim());

module('Integration | Component | i-paid/i-paid-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('lists every purpose; Groceries I bought shows Add groceries, Rent the payment form and A bill I paid the bill form', async function (assert) {
    // GIVEN Maruf (a member) is logged in
    // WHEN  he opens I paid, picks Groceries I bought, then Rent, then A
    //       bill I paid
    // THEN  What did you pay for? lists Rent, Prepaid utilities, Postpaid
    //       utilities, General payment, Put into grocery fund, Groceries I
    //       bought and A bill I paid (no Deposit); Groceries I bought shows
    //       Add groceries; Rent shows the payment form; A bill I paid shows
    //       the bill form
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    await render(<template><IPaidPage @funds={{funds}} /></template>);

    assert.deepEqual(texts('[data-test-purpose]'), [
      'Rent',
      'Prepaid utilities',
      'Postpaid utilities',
      'General payment',
      'Put into grocery fund',
      'Groceries I bought',
      'A bill I paid',
    ]);
    await click('[data-test-purpose="groceries"]');
    assert.dom('[data-test-add-groceries]').exists();
    assert.dom('[data-test-payment-form]').doesNotExist();

    await click('[data-test-purpose="rent"]');
    assert.dom('[data-test-payment-form]').exists();
    assert.dom('[data-test-add-groceries]').doesNotExist();

    await click('[data-test-purpose="bill"]');
    assert.dom('[data-test-pay-bill-choice]').exists();
    assert.dom('[data-test-payment-form]').doesNotExist();
  });

  test('says who confirms for a member, and "Saved right away" when the owner got it', async function (assert) {
    // GIVEN Maruf (a member) is logged in; then Rabbi (owner)
    // WHEN  Maruf names Hijam as who got his rent; Rabbi names himself
    // THEN  Maruf's form says Hijam confirms it and sends for confirmation;
    //       Rabbi's says it is saved right away and saves
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    await render(<template><IPaidPage @funds={{funds}} /></template>);
    await click('[data-test-purpose="rent"]');
    await click(`[data-test-who-got-it="${HIJAM.id}"]`);
    assert
      .dom('[data-test-payment-who-confirms]')
      .hasText('Hijam confirms it before it counts.');
    assert.dom('[data-test-save-payment]').hasText('Send for confirmation');

    this.owner.lookup('service:session').me = me('owner');
    await render(<template><IPaidPage @funds={{funds}} /></template>);
    await click('[data-test-purpose="rent"]');
    await click(`[data-test-who-got-it="${owner.id}"]`);
    assert
      .dom('[data-test-payment-who-confirms]')
      .hasText('Saved right away: you got it.');
    assert.dom('[data-test-save-payment]').hasText('Save');
  });

  test('My recent lists my entries this month, latest first, with their status and a link to each', async function (assert) {
    // GIVEN this month Maruf reported rent on 12 Dec (waiting), bought
    //       groceries on 10 Dec (confirmed) and put money in the grocery
    //       fund on 8 Dec (rejected: money not received); Hijam bought
    //       groceries on 11 Dec; Maruf is logged in
    // WHEN  he opens I paid
    // THEN  My recent lists his three, latest first: date, what for,
    //       amount and status, each linking to its entry page
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    const month = entriesMonth({
      entries: [
        entry({
          id: 'rent',
          kind: 'fund_in',
          occurred_on: '2026-12-12',
          amount: '3887.50',
          fund: 'home',
          paid_for: 'rent',
          method: 'bkash',
        }),
        entry({
          id: 'hijams',
          occurred_on: '2026-12-11',
          member: { id: HIJAM.id, name: HIJAM.name },
        }),
        entry({
          id: 'groceries',
          occurred_on: '2026-12-10',
          status: 'confirmed',
        }),
        entry({
          id: 'put-in',
          kind: 'fund_in',
          occurred_on: '2026-12-08',
          amount: '2000.00',
          fund: 'grocery',
          status: 'rejected',
          reject_reason: 'not_received',
        }),
      ],
    });
    await render(
      <template><IPaidPage @funds={{funds}} @month={{month}} /></template>,
    );

    assert.deepEqual(
      findAll('[data-test-recent-entry]').map((row) =>
        [...row.querySelectorAll('td')].map((cell) => cell.textContent?.trim()),
      ),
      [
        ['12 Dec', 'Rent', '৳3,887.50', 'Waiting'],
        ['10 Dec', 'Groceries I bought', '৳450', 'Confirmed'],
        [
          '8 Dec',
          'Put into grocery fund',
          '৳2,000',
          'Rejected · Money not received',
        ],
      ],
    );
    assert.deepEqual(
      findAll('[data-test-recent-entry] a').map((link) =>
        link.getAttribute('href'),
      ),
      [
        '/expenses/entries/rent',
        '/expenses/entries/groceries',
        '/expenses/entries/put-in',
      ],
    );
  });

  test('a payment saved joins My recent at the top, and the form starts again', async function (assert) {
    // GIVEN Maruf (a member) is on I paid, with nothing this month yet
    // WHEN  he sends ৳3,887.50 of rent on 12 Dec to Hijam, with a receipt
    // THEN  My recent lists it, waiting; the form's amount is empty again
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    worker.use(
      ...uploadsApi(),
      saveFundInApi((fields) =>
        entry({
          id: fields.id,
          kind: 'fund_in',
          occurred_on: fields.occurred_on,
          amount: '3887.50',
          fund: 'home',
          paid_for: 'rent',
          method: 'bkash',
        }),
      ),
    );
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    const month = entriesMonth();
    await render(
      <template><IPaidPage @funds={{funds}} @month={{month}} /></template>,
    );

    await click('[data-test-purpose="rent"]');
    await fillIn('[data-test-payment-date]', '2026-12-12');
    await fillIn('[data-test-payment-amount]', '3887.50');
    await click(`[data-test-who-got-it="${HIJAM.id}"]`);
    await triggerEvent('[data-test-payment-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-payment]');

    assert.deepEqual(
      findAll('[data-test-recent-entry]').map((row) =>
        [...row.querySelectorAll('td')].map((cell) => cell.textContent?.trim()),
      ),
      [['12 Dec', 'Rent', '৳3,887.50', 'Waiting']],
    );
    assert.dom('[data-test-payment-amount]').hasValue('');
  });

  test('groceries saved here join My recent too, and their form starts again', async function (assert) {
    // GIVEN Maruf (a member) is on I paid, with nothing this month yet
    // WHEN  under Groceries I bought he saves ৳450 of groceries on 12 Dec
    // THEN  My recent lists them, waiting; the amount is empty again
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    worker.use(
      ...uploadsApi(),
      saveGroceriesApi((fields) =>
        entry({ id: fields.id, occurred_on: fields.occurred_on }),
      ),
    );
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    const month = entriesMonth();
    await render(
      <template><IPaidPage @funds={{funds}} @month={{month}} /></template>,
    );

    await click('[data-test-purpose="groceries"]');
    await fillIn('[data-test-groceries-date]', '2026-12-12');
    await fillIn('[data-test-groceries-amount]', '450');
    await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-groceries]');

    assert.deepEqual(
      findAll('[data-test-recent-entry]').map((row) =>
        [...row.querySelectorAll('td')].map((cell) => cell.textContent?.trim()),
      ),
      [['12 Dec', 'Groceries I bought', '৳450', 'Waiting']],
    );
    assert.dom('[data-test-groceries-amount]').hasValue('');
  });

  test('a bill paid here joins My recent, named by its bill', async function (assert) {
    // GIVEN Maruf (a member) is on I paid, with nothing this month yet; the
    //       cook's ৳2,500 is left to pay
    // WHEN  he picks A bill I paid and sends ৳1,600 of the cook's bill on
    //       12 Dec from his pocket, with a receipt
    // THEN  My recent lists it: 12 Dec, Cook, ৳1,600, Waiting
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    worker.use(
      ...uploadsApi(),
      payBillApi((fields) =>
        entry({
          id: fields.id,
          kind: 'bill',
          occurred_on: fields.occurred_on,
          amount: '1600.00',
          bill_category: COOK,
          note: null,
        }),
      ),
    );
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    this.owner.lookup('service:funds').shown = funds;
    const toPay = billsToPay({ lines: [toPayLine()] });
    worker.use(billsToPayApi(toPay));
    this.owner.lookup('service:bills').toPay = toPay;
    const month = entriesMonth();
    await render(
      <template><IPaidPage @funds={{funds}} @month={{month}} /></template>,
    );

    await click('[data-test-purpose="bill"]');
    await fillIn('[data-test-pay-bill-choice]', COOK_BILL_ID);
    await fillIn('[data-test-pay-bill-date]', '2026-12-12');
    await fillIn('[data-test-pay-bill-amount]', '1600');
    await triggerEvent('[data-test-pay-bill-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-pay-bill]');

    assert.deepEqual(
      findAll('[data-test-recent-entry]').map((row) =>
        [...row.querySelectorAll('td')].map((cell) => cell.textContent?.trim()),
      ),
      [['12 Dec', 'Cook', '৳1,600', 'Waiting']],
    );
  });
});
