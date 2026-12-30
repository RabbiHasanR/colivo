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
  type HandoverFields,
  RECEIPT_ID,
  handoverEntry,
  saveHandoverApi,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  GROCERY_FUND_ID,
  HOME_FUND_ID,
  MARUF,
  SHUSIL,
  groceryFund,
  holder,
  homeFund,
  shopper,
  SOFA_ID,
  newSofa,
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import HandForm from 'colivo-web/components/funds/hand-form';

const texts = (selector: string) =>
  findAll(selector).map((each) => each.textContent?.trim());

/** 10 am in Dhaka on 12 Dec 2026. */
const now = new Date('2026-12-12T04:00:00Z');

module('Integration | Component | funds/hand-form', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('a keeper hands cash of a fund to another holder, with a photo', async function (assert) {
    // GIVEN Shusil keeps both funds, with ৳1,000 of the home fund and ৳140
    //       of the grocery fund; Rabbi (owner) holds both
    // WHEN  they open Hand over cash on the grocery fund, choose the home
    //       fund instead, Rabbi, ৳1,000 and a photo, and hand it over
    // THEN  Which fund? starts on the grocery fund; they aren't asked where
    //       it goes; it says what they hold and offers Rabbi only; one
    //       handover of cash held is sent, with the photo
    const funds = [
      groceryFund({
        holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, '140.00')],
      }),
      homeFund({
        holders: [holder(owner, '3120.00', 'owner'), holder(SHUSIL, '1000.00')],
      }),
    ];
    const sent: HandoverFields[] = [];
    worker.use(
      ...uploadsApi(),
      saveHandoverApi((fields) => handoverEntry({ id: fields.id }), sent),
    );
    this.owner.lookup('service:session').me = me('member', {
      id: SHUSIL.id,
      name: SHUSIL.name,
    });
    await render(
      <template>
        <HandForm @funds={{funds}} @from="grocery" @now={{now}} />
      </template>,
    );
    assert.deepEqual(texts('[data-test-fund-choice]'), [
      'Home fund',
      'Grocery fund',
    ]);
    assert
      .dom(`[data-test-fund-choice="${GROCERY_FUND_ID}"] input`)
      .isChecked();

    await click(`[data-test-fund-choice="${HOME_FUND_ID}"]`);
    assert.dom('[data-test-hand-where]').doesNotExist();
    assert
      .dom('[data-test-you-hold]')
      .hasText('You hold ৳1,000 of the home fund.');
    assert.deepEqual(texts('[data-test-hand-to] option'), [
      'Choose who gets it',
      'Rabbi Hasan · owner',
    ]);
    await select('[data-test-hand-to]', owner.id);
    await fillIn('[data-test-hand-amount]', '1000');
    await triggerEvent('[data-test-hand-photo] input', 'change', {
      files: [pngFile('handover.png')],
    });
    await click('[data-test-save-hand]');

    assert.deepEqual(sent, [
      {
        id: sent[0]!.id,
        fund_id: HOME_FUND_ID,
        holder_id: owner.id,
        from: 'held',
        occurred_on: '2026-12-12',
        amount: '1000',
        receipt_id: RECEIPT_ID,
      },
    ]);
  });

  const given = [
    // [the fund it was given from, its id, its words]
    ['grocery', GROCERY_FUND_ID, 'grocery fund'],
    ['home', HOME_FUND_ID, 'home fund'],
  ] as const;
  for (const [kind, fundId, name] of given) {
    test(`money given to me from the ${name} goes back to one of its holders`, async function (assert) {
      // GIVEN Maruf holds no fund and has ৳80 left of money given to him
      //       from the ${name}; Rabbi (owner) and Shusil hold it
      // WHEN  he opens Hand over cash, chooses Shusil and ৳80, and hands
      //       it back
      // THEN  Which fund? is not asked, as there is one choice; it says
      //       what he has, and Hand back; one hand-back of money given is
      //       sent
      const fundOf = kind === 'home' ? homeFund : groceryFund;
      const funds = [
        fundOf({
          holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, '1500.00')],
          with_shoppers: [
            shopper(MARUF, '500.00', { left: '80.00', can_spend: '80.00' }),
          ],
        }),
      ];
      const sent: HandoverFields[] = [];
      worker.use(
        saveHandoverApi((fields) => handoverEntry({ id: fields.id }), sent),
      );
      this.owner.lookup('service:session').me = me('member', {
        id: MARUF.id,
        name: MARUF.name,
      });
      await render(
        <template><HandForm @funds={{funds}} @now={{now}} /></template>,
      );
      assert.dom('[data-test-fund-choice]').doesNotExist();
      assert
        .dom('[data-test-you-hold]')
        .hasText(`You have ৳80 of the ${name} money given to you.`);
      assert.dom('[data-test-save-hand]').hasText('Hand back');

      await select('[data-test-hand-to]', SHUSIL.id);
      await fillIn('[data-test-hand-amount]', '80');
      await click('[data-test-save-hand]');

      assert.deepEqual(sent, [
        {
          id: sent[0]!.id,
          fund_id: fundId,
          holder_id: SHUSIL.id,
          from: 'given',
          occurred_on: '2026-12-12',
          amount: '80',
        },
      ]);
    });
  }

  test('money given to me goes by the name of its fund', async function (assert) {
    // GIVEN Maruf keeps the home fund and was given ৳80 of the grocery fund and
    //       ৳300 of New sofa
    // WHEN  he opens Hand over cash on New sofa's
    // THEN  Which fund? names each: "New sofa money given to you" is chosen
    const given = { with_shoppers: [shopper(MARUF, '300.00')] };
    const funds = [
      groceryFund({ with_shoppers: [shopper(MARUF, '80.00')] }),
      homeFund({ holders: [holder(MARUF, '1000.00')] }),
      newSofa(given),
    ];
    const from = `${SOFA_ID}-given`;
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });

    await render(
      <template><HandForm @funds={{funds}} @from={{from}} /></template>,
    );

    assert.deepEqual(texts('[data-test-fund-choice]'), [
      'Home fund',
      'Grocery fund money given to you',
      'New sofa money given to you',
    ]);
    assert.dom(`[data-test-fund-choice="${from}"] input`).isChecked();
  });

  test('the owner moves cash into the other fund, and can keep it', async function (assert) {
    // GIVEN Rabbi (owner) holds ৳300 of the grocery fund; Shusil keeps the
    //       grocery fund and Maruf the home fund
    // WHEN  he opens Hand over cash on the grocery fund, chooses the Home
    //       fund, himself and ৳300, and hands it over
    // THEN  Who gets the money? offers the home fund's holders, him too; it
    //       says it is saved right away; one move into the home fund is sent
    const funds = [
      groceryFund({
        holders: [holder(owner, '300.00', 'owner'), holder(SHUSIL, '140.00')],
      }),
      homeFund({
        holders: [holder(owner, '3120.00', 'owner'), holder(MARUF, '1000.00')],
      }),
    ];
    const sent: HandoverFields[] = [];
    worker.use(
      saveHandoverApi((fields) => handoverEntry({ id: fields.id }), sent),
    );
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });
    await render(
      <template>
        <HandForm @funds={{funds}} @from="grocery" @now={{now}} />
      </template>,
    );
    assert.deepEqual(texts('[data-test-hand-where]'), [
      'Same fund',
      'Home fund',
      '+ New fund',
    ]);

    await click(`[data-test-hand-where="${HOME_FUND_ID}"]`);
    assert.deepEqual(texts('[data-test-hand-to] option'), [
      'Choose who gets it',
      'Me · owner',
      'Maruf · fund keeper',
    ]);
    await select('[data-test-hand-to]', owner.id);
    assert
      .dom('[data-test-hand-who-confirms]')
      .hasText('Saved right away: you keep it.');
    await fillIn('[data-test-hand-amount]', '300');
    await click('[data-test-save-hand]');

    assert.deepEqual(sent, [
      {
        id: sent[0]!.id,
        fund_id: GROCERY_FUND_ID,
        to_fund_id: HOME_FUND_ID,
        holder_id: owner.id,
        from: 'held',
        occurred_on: '2026-12-12',
        amount: '300',
      },
    ]);
  });

  const places = [
    // [where, its choice, who gets it, what is sent for it]
    [
      'New sofa, a fund the home made',
      SOFA_ID,
      SHUSIL.id,
      { to_fund_id: SOFA_ID },
    ],
    ['a new fund', 'new', owner.id, { new_fund: { name: 'Trip' } }],
  ] as const;
  for (const [what, place, holderId, goes] of places) {
    test(`Where does it go? lists every other fund and + New fund: ${what}`, async function (assert) {
      // GIVEN Rabbi (owner) holds ৳3,120 of the home fund; Shusil keeps New
      //       sofa, which the home made
      // WHEN  he hands ৳500 of the home fund over to ${what}
      // THEN  he could choose the same fund, the grocery fund, New sofa or
      //       a new one; the one chosen is sent
      const holders = [holder(owner, '3120.00', 'owner')];
      const funds = [
        groceryFund({ holders: [holder(owner, '0.00', 'owner')] }),
        homeFund({ holders }),
        newSofa({ holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL)] }),
      ];
      const sent: HandoverFields[] = [];
      worker.use(
        saveHandoverApi((fields) => handoverEntry({ id: fields.id }), sent),
      );
      this.owner.lookup('service:session').me = me('owner', { id: owner.id });
      await render(
        <template>
          <HandForm @funds={{funds}} @from="home" @now={{now}} />
        </template>,
      );
      assert.deepEqual(texts('[data-test-hand-where]'), [
        'Same fund',
        'Grocery fund',
        'New sofa',
        '+ New fund',
      ]);

      await click(`[data-test-hand-where="${place}"]`);
      if (place === 'new') await fillIn('[data-test-new-fund-name]', 'Trip');
      await select('[data-test-hand-to]', holderId);
      await fillIn('[data-test-hand-amount]', '500');
      await click('[data-test-save-hand]');

      assert.deepEqual(sent, [
        {
          id: sent[0]!.id,
          fund_id: HOME_FUND_ID,
          ...goes,
          holder_id: holderId,
          from: 'held',
          occurred_on: '2026-12-12',
          amount: '500',
        },
      ]);
    });
  }

  test('cash handed to a new fund with no name asks for it, and nothing is sent', async function (assert) {
    // GIVEN Rabbi (owner) holds ৳3,120 of the home fund, and chose + New
    //       fund, himself and ৳500, but no name
    // WHEN  he hands it over
    // THEN  it says "Name the new fund.", and nothing is sent
    const funds = [homeFund({ holders: [holder(owner, '3120.00', 'owner')] })];
    const sent: HandoverFields[] = [];
    worker.use(
      saveHandoverApi((fields) => handoverEntry({ id: fields.id }), sent),
    );
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });
    await render(<template><HandForm @funds={{funds}} /></template>);
    await click('[data-test-hand-where="new"]');
    await select('[data-test-hand-to]', owner.id);
    await fillIn('[data-test-hand-amount]', '500');

    await click('[data-test-save-hand]');

    assert
      .dom('[data-test-field="new_fund"]')
      .includesText('Name the new fund.');
    assert.deepEqual(sent, []);
  });
});
