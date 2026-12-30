import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import {
  click,
  fillIn,
  findAll,
  render,
  select,
  triggerEvent,
} from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  RECEIPT_ID,
  type CorrectionFields,
  type FundInCorrection,
  type FundInFields,
  correctEntryApi,
  correctionEntry,
  entry,
  entryApi,
  fundInEntry,
  saveFundInApi,
} from 'colivo-web/tests/helpers/entries';
import {
  GROCERY_FUND_ID,
  HIJAM,
  HOME_FUND_ID,
  MARUF,
  groceryFund,
  holder,
  homeFund,
  keeper,
  GROCERY_FUND,
  HOME_FUND,
  SHUSIL,
  SOFA_ID,
  newSofa,
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';
import PutInForm from 'colivo-web/components/funds/put-in-form';

/** Rabbi (owner) and Hijam (manager) hold both funds. */
const holders = [
  holder(owner, '0.00', 'owner'),
  holder(HIJAM, '0.00', 'manager'),
];
const funds = [homeFund({ holders }), groceryFund({ holders })];

module('Integration | Component | funds/put-in-form', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('rent is sent with its amount, method, transaction ID, who got it and a receipt', async function (assert) {
    // GIVEN Maruf (a member) is logged in; Rabbi and Hijam hold the home fund
    // WHEN  for Rent he types ৳3,887.50 on 12 Dec, picks bKash and TrxID
    //       8K2Q91, names Hijam, adds a receipt and sends it
    // THEN  the line says Hijam confirms it; one payment is sent into the
    //       home fund for rent, with those values and a new id
    const sent: FundInFields[] = [];
    worker.use(
      ...uploadsApi(),
      saveFundInApi(
        (fields) => entry({ id: fields.id, kind: 'fund_in' }),
        sent,
      ),
    );
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    await render(<template><PutInForm @funds={{funds}} /></template>);

    await fillIn('[data-test-payment-date]', '2026-12-12');
    await fillIn('[data-test-payment-amount]', '3887.50');
    await fillIn('[data-test-payment-method]', 'bkash');
    await fillIn('[data-test-payment-ref]', '8K2Q91');
    await select('[data-test-who-got-it]', HIJAM.id);
    await triggerEvent('[data-test-payment-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    assert
      .dom('[data-test-payment-who-confirms]')
      .includesText('Hijam confirms it');
    await click('[data-test-save-payment]');

    assert.strictEqual(sent.length, 1);
    const { id, ...fields } = sent[0]!;
    assert.ok(id, 'a new id');
    assert.deepEqual(fields, {
      fund_id: HOME_FUND_ID,
      paid_for: 'rent',
      method: 'bkash',
      transaction_ref: '8K2Q91',
      holder_id: HIJAM.id,
      occurred_on: '2026-12-12',
      amount: '3887.50',
      receipt_id: RECEIPT_ID,
    });
  });

  test("a payment shows the API's refusal", async function (assert) {
    // GIVEN Maruf (a member) is logged in, and an API that refuses the
    //       payment: Hijam no longer holds the home fund
    // WHEN  he sends rent with an amount, Hijam and a receipt
    // THEN  the form shows "Hijam Shusil doesn't hold the home fund."
    worker.use(
      ...uploadsApi(),
      http.post('*/api/v1/entries/fund-in', () =>
        HttpResponse.json(
          {
            success: false,
            message: "Hijam Shusil doesn't hold the home fund.",
            errors: ["Hijam Shusil doesn't hold the home fund."],
          },
          { status: 400 },
        ),
      ),
    );
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    await render(<template><PutInForm @funds={{funds}} /></template>);

    await fillIn('[data-test-payment-amount]', '3887.50');
    await select('[data-test-who-got-it]', HIJAM.id);
    await triggerEvent('[data-test-payment-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-payment]');

    assert
      .dom('[data-test-payment-error]')
      .hasText("Hijam Shusil doesn't hold the home fund.");
  });

  /** Maruf's confirmed ৳1,000 of rent, by bKash, which Hijam got. */
  const rent = entry({
    kind: 'fund_in',
    member: { id: MARUF.id, name: MARUF.name },
    amount: '1000.00',
    pocket_part: '1000.00',
    fund: HOME_FUND,
    holder: { id: HIJAM.id, name: HIJAM.name },
    paid_for: 'rent',
    method: 'bkash',
    transaction_ref: '8K2Q91',
    note: null,
    status: 'confirmed',
    can_correct: true,
  });

  test("a member's correction of a payment keeps who got it, and may change what it was for", async function (assert) {
    // GIVEN Maruf's confirmed ৳1,000 of rent, which Hijam got
    // WHEN  he corrects its purpose to a general payment, "Wrong purpose"
    // THEN  only Hijam is shown as who got it; one correction is sent with
    //       a new id, the new purpose, Hijam and the reason
    const sent: CorrectionFields[] = [];
    worker.use(
      correctEntryApi(() => correctionEntry(), sent),
      entryApi(rent),
    );
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    await render(
      <template><PutInForm @funds={{funds}} @entry={{rent}} /></template>,
    );

    assert.dom('[data-test-who-got-it] option').exists({ count: 1 });
    assert.dom('[data-test-who-got-it]').hasValue(HIJAM.id);
    assert.dom('[data-test-save-payment]').hasText('Send correction');
    await click('[data-test-payment-purpose="general"]');
    await fillIn('[data-test-payment-reason]', 'Wrong purpose');
    await click('[data-test-save-payment]');

    assert.strictEqual(sent.length, 1);
    const { id, ...fields } = sent[0]!;
    assert.ok(id, 'a new id');
    assert.deepEqual(fields, {
      kind: 'fund_in',
      occurred_on: '2026-12-12',
      amount: '1000',
      receipt_id: RECEIPT_ID,
      paid_for: 'general',
      method: 'bkash',
      transaction_ref: '8K2Q91',
      holder_id: HIJAM.id,
      reason: 'Wrong purpose',
    });
  });

  test("the owner's correction may change who got it, and never makes up a method", async function (assert) {
    // GIVEN Maruf's confirmed ৳1,000 for the grocery fund, which doesn't
    //       say how it was paid
    // WHEN  Rabbi (owner) corrects who got it from Hijam to himself
    // THEN  there is no purpose to choose; the correction names Rabbi and
    //       still no method
    const sent: CorrectionFields[] = [];
    const putIn = entry({
      ...rent,
      fund: GROCERY_FUND,
      paid_for: null,
      method: null,
      transaction_ref: null,
    });
    worker.use(
      correctEntryApi(() => correctionEntry({ status: 'confirmed' }), sent),
    );
    this.owner.lookup('service:session').me = me('owner');
    await render(
      <template><PutInForm @funds={{funds}} @entry={{putIn}} /></template>,
    );

    assert.dom('[data-test-payment-purpose]').doesNotExist();
    assert.dom('[data-test-save-payment]').hasText('Save correction');
    await select('[data-test-who-got-it]', owner.id);
    await fillIn('[data-test-payment-reason]', 'Rabbi got it');
    await click('[data-test-save-payment]');

    const [{ holder_id, method } = {}] = sent as FundInCorrection[];
    assert.deepEqual(
      { holder_id, method },
      { holder_id: owner.id, method: null },
    );
  });

  const texts = (selector: string) =>
    findAll(selector).map((each) => each.textContent?.trim());

  test('the fund comes first, and only the home fund asks what the money is for', async function (assert) {
    // GIVEN Maruf (a member) is logged in; Rabbi and Hijam hold both funds
    // WHEN  he chooses the grocery fund, ৳2,000 on 12 Dec by Nagad, and
    //       that Rabbi got it, with a receipt, and saves
    // THEN  Which fund? starts on the home fund, which asked what it is
    //       for, starting on rent; the grocery fund doesn't ask; what is
    //       sent names no purpose
    const sent: FundInFields[] = [];
    worker.use(
      ...uploadsApi(),
      saveFundInApi((fields) => fundInEntry({ id: fields.id }), sent),
    );
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    await render(<template><PutInForm @funds={{funds}} /></template>);
    assert.deepEqual(texts('[data-test-put-in-fund]'), [
      'Home fund',
      'Grocery fund',
    ]);
    assert.dom(`[data-test-put-in-fund="${HOME_FUND_ID}"] input`).isChecked();
    assert.dom('[data-test-payment-purpose="rent"] input').isChecked();

    await click(`[data-test-put-in-fund="${GROCERY_FUND_ID}"]`);
    assert.dom('[data-test-payment-purpose]').doesNotExist();
    await select('[data-test-who-got-it]', owner.id);
    await fillIn('[data-test-payment-amount]', '2000');
    await fillIn('[data-test-payment-date]', '2026-12-12');
    await select('[data-test-payment-method]', 'nagad');
    await triggerEvent('[data-test-payment-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-payment]');

    assert.deepEqual(sent, [
      {
        id: sent[0]!.id,
        fund_id: GROCERY_FUND_ID,
        holder_id: owner.id,
        occurred_on: '2026-12-12',
        amount: '2000',
        method: 'nagad',
        receipt_id: RECEIPT_ID,
      },
    ]);
  });

  test('Something else asks for the words, and sends them as a general payment', async function (assert) {
    // GIVEN Maruf (a member) typed ৳1,000 for the home fund, which Hijam
    //       got, with a receipt
    // WHEN  he chooses Something else and saves, then says "New sofa" and
    //       saves again
    // THEN  first it asks what it is for, and nothing is sent; then one
    //       general payment is sent with his words
    const sent: FundInFields[] = [];
    worker.use(
      ...uploadsApi(),
      saveFundInApi((fields) => fundInEntry({ id: fields.id }), sent),
    );
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    await render(<template><PutInForm @funds={{funds}} /></template>);
    await select('[data-test-who-got-it]', HIJAM.id);
    await fillIn('[data-test-payment-amount]', '1000');
    await triggerEvent('[data-test-payment-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });

    await click('[data-test-payment-purpose="other"]');
    await click('[data-test-save-payment]');
    assert
      .dom('[data-test-field="note"] [data-test-field-error]')
      .hasText('Say what it is for.');
    await fillIn('[data-test-payment-words]', 'New sofa');
    await click('[data-test-save-payment]');

    assert.deepEqual(
      sent.map(({ paid_for, note }) => ({ paid_for, note })),
      [{ paid_for: 'general', note: 'New sofa' }],
    );
  });

  /** Maruf's ৳1,000 for a sofa, in his own words, which Hijam got. */
  const sofa = fundInEntry({
    fund: HOME_FUND,
    paid_for: 'general',
    note: 'Sofa',
  });
  const changes = [
    // [how it is changed, the payment, the request's address]
    ['an edit', { ...sofa, can_edit: true }, 'entries/:id'],
    [
      'a correction',
      { ...sofa, status: 'confirmed', can_correct: true },
      'entries/:id/corrections',
    ],
  ] as const;
  for (const [how, paid, address] of changes) {
    test(`${how} of a payment in someone's own words starts from them`, async function (assert) {
      // GIVEN Maruf's ৳1,000 for "Sofa", which Hijam got
      // WHEN  he changes the words to "Sofa and rug" in ${how}
      // THEN  the words started as "Sofa"; it is sent as a general payment
      //       with the new ones
      const sent: Array<{ paid_for: string; note: string }> = [];
      worker.use(
        http.all(`*/api/v1/${address}`, async ({ request }) => {
          sent.push((await request.json()) as (typeof sent)[number]);
          return HttpResponse.json({
            success: true,
            message: 'Entry saved',
            data: { ...paid, funds: null, spent: null },
          });
        }),
        entryApi(paid),
      );
      this.owner.lookup('service:session').me = me('member', {
        id: MARUF.id,
        name: MARUF.name,
      });
      await render(
        <template><PutInForm @funds={{funds}} @entry={{paid}} /></template>,
      );
      assert.dom('[data-test-payment-words]').hasValue('Sofa');

      await fillIn('[data-test-payment-words]', 'Sofa and rug');
      await fillIn('[data-test-payment-reason]', 'Bought both');
      await click('[data-test-save-payment]');

      assert.deepEqual(
        sent.map(({ paid_for, note }) => ({ paid_for, note })),
        [{ paid_for: 'general', note: 'Sofa and rug' }],
      );
    });
  }

  test('money put in by cash asks for no transaction ID, and sends none', async function (assert) {
    // GIVEN Maruf (a member) typed ৳1,000 of rent by bKash, transaction ID
    //       8K2Q91, which Hijam got, with a receipt
    // WHEN  he chooses Cash instead, and saves
    // THEN  Transaction ID is gone, and the payment is sent without one
    const sent: FundInFields[] = [];
    worker.use(
      ...uploadsApi(),
      saveFundInApi((fields) => fundInEntry({ id: fields.id }), sent),
    );
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    await render(<template><PutInForm @funds={{funds}} /></template>);
    await fillIn('[data-test-payment-ref]', '8K2Q91');
    await select('[data-test-who-got-it]', HIJAM.id);
    await fillIn('[data-test-payment-amount]', '1000');
    await triggerEvent('[data-test-payment-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });

    await select('[data-test-payment-method]', 'cash');
    assert.dom('[data-test-payment-ref]').doesNotExist();
    await click('[data-test-save-payment]');

    const [{ method, transaction_ref } = {}] = sent;
    assert.deepEqual(
      { method, transaction_ref },
      { method: 'cash', transaction_ref: undefined },
    );
  });

  const turns = [
    // [whose money, who got it, who confirms]
    [MARUF, null, 'The one who got it confirms it before it counts.'],
    [owner, owner, 'Saved right away: you got it.'],
    [MARUF, owner, 'Saved right away: you got it.'],
    [owner, HIJAM, 'Hijam confirms it before it counts.'],
    [HIJAM, HIJAM, 'Hijam confirms it before it counts.'],
    [MARUF, HIJAM, 'Maruf confirms it first, then Hijam.'],
  ] as const;
  for (const [giver, getter, words] of turns) {
    test(`says who confirms ${giver.name}'s money when ${getter?.name ?? 'no one yet'} got it`, async function (assert) {
      // GIVEN Rabbi (owner) puts money in; Maruf and Hijam live here too
      // WHEN  he chooses ${giver.name}'s money and ${getter?.name} got it
      // THEN  under Save it reads "${words}"
      const members = [keeper(owner), keeper(HIJAM), keeper(MARUF)];
      this.owner.lookup('service:session').me = me('owner', { id: owner.id });
      await render(
        <template>
          <PutInForm @funds={{funds}} @members={{members}} />
        </template>,
      );

      await select('[data-test-whose-money]', giver.id);
      if (getter) await select('[data-test-who-got-it]', getter.id);

      assert.dom('[data-test-payment-who-confirms]').hasText(words);
    });
  }

  /** Fill in the rest of the form: ৳3,000 of cash Rabbi got, and a receipt. */
  const fillTheRest = async () => {
    await select('[data-test-who-got-it]', owner.id);
    await fillIn('[data-test-payment-amount]', '3000');
    await fillIn('[data-test-payment-date]', '2026-12-30');
    await select('[data-test-payment-method]', 'cash');
    await triggerEvent('[data-test-payment-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
  };

  test('money put in can make a new fund, which asks its name and not what it is for', async function (assert) {
    // GIVEN Rabbi (owner) is logged in; Shusil keeps the home fund, which
    //       Rabbi and Hijam (manager) hold too
    // WHEN  he chooses + New fund, names it "New sofa", and puts in ৳3,000
    //       of cash he got himself
    // THEN  it doesn't ask what the money is for, and offers Rabbi and Hijam
    //       only; the fund's name is sent with the money, and no fund's id
    const sent: FundInFields[] = [];
    worker.use(
      ...uploadsApi(),
      saveFundInApi((fields) => fundInEntry({ id: fields.id }), sent),
    );
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });
    const kept = [homeFund({ holders: [...holders, holder(SHUSIL)] })];
    await render(<template><PutInForm @funds={{kept}} /></template>);
    assert.deepEqual(texts('[data-test-put-in-fund]'), [
      'Home fund',
      '+ New fund',
    ]);

    await click('[data-test-put-in-fund="new"]');
    assert.dom('[data-test-payment-purpose]').doesNotExist();
    assert.deepEqual(texts('[data-test-who-got-it] option'), [
      'Choose who got it',
      'Me · owner',
      'Hijam Shusil · manager',
    ]);
    await fillIn('[data-test-new-fund-name]', 'New sofa');
    await fillTheRest();
    await click('[data-test-save-payment]');

    assert.deepEqual(sent, [
      {
        id: sent[0]!.id,
        new_fund: { name: 'New sofa' },
        holder_id: owner.id,
        occurred_on: '2026-12-30',
        amount: '3000',
        method: 'cash',
        receipt_id: RECEIPT_ID,
      },
    ]);
  });

  test('money put in a new fund with no name asks for it, and nothing is sent', async function (assert) {
    // GIVEN Rabbi (owner) filled in the form for + New fund, but no name
    // WHEN  he saves it
    // THEN  it says "Name the new fund.", and nothing is sent
    const sent: FundInFields[] = [];
    worker.use(
      ...uploadsApi(),
      saveFundInApi((fields) => fundInEntry({ id: fields.id }), sent),
    );
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });
    await render(<template><PutInForm @funds={{funds}} /></template>);
    await click('[data-test-put-in-fund="new"]');
    await fillTheRest();

    await click('[data-test-save-payment]');

    assert
      .dom('[data-test-field="new_fund"]')
      .includesText('Name the new fund.');
    assert.deepEqual(sent, []);
  });

  test('a name in use is refused, and what was typed stays', async function (assert) {
    // GIVEN the home has a fund called New sofa
    // WHEN  Rabbi (owner) puts ৳3,000 in + New fund called "New sofa"
    // THEN  the form says there's already one; the name and amount stay
    const message = "There's already a fund called New sofa.";
    worker.use(
      ...uploadsApi(),
      http.post('*/api/v1/entries/fund-in', () =>
        HttpResponse.json(
          { success: false, message, errors: [message] },
          { status: 409 },
        ),
      ),
    );
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });
    await render(<template><PutInForm @funds={{funds}} /></template>);
    await click('[data-test-put-in-fund="new"]');
    await fillIn('[data-test-new-fund-name]', 'New sofa');
    await fillTheRest();

    await click('[data-test-save-payment]');

    assert.dom('[data-test-payment-error]').hasText(message);
    assert.dom('[data-test-new-fund-name]').hasValue('New sofa');
    assert.dom('[data-test-payment-amount]').hasValue('3000');
  });

  test("a member puts money into a fund the home made, but can't make one", async function (assert) {
    // GIVEN Maruf (a member) is logged in, and the home made New sofa
    // WHEN  he opens the form and chooses New sofa
    // THEN  it is the last of Which fund?, with no + New fund, and doesn't
    //       ask what the money is for
    const three = [...funds, newSofa({ holders })];
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    await render(<template><PutInForm @funds={{three}} /></template>);

    assert.deepEqual(texts('[data-test-put-in-fund]'), [
      'Home fund',
      'Grocery fund',
      'New sofa',
    ]);
    await click(`[data-test-put-in-fund="${SOFA_ID}"]`);
    assert.dom('[data-test-payment-purpose]').doesNotExist();
  });
});
