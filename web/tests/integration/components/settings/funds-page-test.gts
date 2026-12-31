import { module, test } from 'qunit';
import { click, fillIn, findAll, render } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import {
  HOME_FUND_ID,
  MARUF,
  PEOPLE,
  SHUSIL,
  fundsApi,
  groceryFund,
  holder,
  homeFund,
  keeper,
  GROCERY_FUND_ID,
  SOFA_ID,
  closeFundApi,
  newSofa,
  renameFundApi,
} from 'colivo-web/tests/helpers/funds';
import FundsPage from 'colivo-web/components/settings/funds-page';

/** The chips of a fund, as they read. */
const chipsOf = (id: string) =>
  findAll(`[data-test-fund="${id}"] [data-test-keeper]`).map((chip) =>
    chip.textContent?.trim(),
  );

module('Integration | Component | settings/funds-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('the page and its card are called Fund keepers', async function (assert) {
    // GIVEN both funds
    // WHEN  Home settings → Fund keepers is shown
    // THEN  its title and its card read Fund keepers (B55)
    const funds = [groceryFund(), homeFund()];

    await render(
      <template>
        <FundsPage @funds={{funds}} @members={{PEOPLE}} @canChange={{false}} />
      </template>,
    );

    assert.dom('h1').hasText('Fund keepers');
    assert.dom('[data-test-funds-card-title]').hasText('Fund keepers');
  });

  test("the owner sees each fund's keepers and the members to add, and toggles them", async function (assert) {
    // GIVEN Maruf keeps the grocery fund; Shusil and Maruf are members,
    //       Hijam a manager
    // WHEN  the owner opens the page and presses "+ Shusil" under the
    //       grocery fund, then "✓ Maruf"
    // THEN  each fund offers Maruf and Shusil (not the owner or Hijam), with
    //       ✓ on its keepers; the presses turn Shusil on and Maruf off; the
    //       note and Save show
    const funds = [groceryFund({ keepers: [keeper(MARUF)] }), homeFund()];

    await render(
      <template>
        <FundsPage @funds={{funds}} @members={{PEOPLE}} @canChange={{true}} />
      </template>,
    );

    assert.deepEqual(chipsOf(GROCERY_FUND_ID), ['✓ Maruf', '+ Shusil']);
    assert.deepEqual(chipsOf(HOME_FUND_ID), ['+ Maruf', '+ Shusil']);
    assert
      .dom('[data-test-funds-note]')
      .hasText(
        "The owner and every manager can always hold every fund. Fund keepers receive and confirm money paid to them, spend or give out only the cash they hold, and hand it to other holders. Someone who still holds cash can't be removed until they hand it over.",
      );
    assert.dom('[data-test-save-keepers]').hasText('Save');

    await click(
      `[data-test-fund="${GROCERY_FUND_ID}"] [data-test-keeper="${SHUSIL.id}"]`,
    );
    await click(
      `[data-test-fund="${GROCERY_FUND_ID}"] [data-test-keeper="${MARUF.id}"]`,
    );

    assert.deepEqual(chipsOf(GROCERY_FUND_ID), ['+ Maruf', '✓ Shusil']);
    assert
      .dom(
        `[data-test-fund="${GROCERY_FUND_ID}"] [data-test-keeper="${SHUSIL.id}"]`,
      )
      .hasAria('pressed', 'true');
  });

  test("a keeper's chip says what they hold of the fund, and can't be pressed while they hold any", async function (assert) {
    // GIVEN Shusil keeps the grocery fund and still holds ৳140 of it; Maruf
    //       keeps the home fund and holds nothing
    // WHEN  the owner opens the page
    // THEN  Shusil's chip reads "✓ Shusil · holds ৳140" and can't be
    //       pressed; Maruf's can
    const funds = [
      groceryFund({
        keepers: [keeper(SHUSIL)],
        holders: [holder(SHUSIL, '140.00')],
      }),
      homeFund({ keepers: [keeper(MARUF)], holders: [holder(MARUF)] }),
    ];
    const members = PEOPLE.map((each) =>
      each.id === SHUSIL.id ? { ...each, still_holds: '140.00' } : each,
    );

    await render(
      <template>
        <FundsPage @funds={{funds}} @members={{members}} @canChange={{true}} />
      </template>,
    );

    assert.deepEqual(chipsOf(GROCERY_FUND_ID), [
      '+ Maruf',
      '✓ Shusil · holds ৳140',
    ]);
    assert
      .dom(
        `[data-test-fund="${GROCERY_FUND_ID}"] [data-test-keeper="${SHUSIL.id}"]`,
      )
      .isDisabled();
    assert
      .dom(
        `[data-test-fund="${HOME_FUND_ID}"] [data-test-keeper="${MARUF.id}"]`,
      )
      .isNotDisabled();
  });

  test('Save sends only the funds whose keepers changed, and nothing when none did', async function (assert) {
    // GIVEN nobody keeps either fund
    // WHEN  the owner saves with no change; then presses "+ Maruf" under the
    //       home fund and saves
    // THEN  the first Save sends nothing; the second sends only the home
    //       fund's keepers, Maruf
    const log = requestLog();
    const sent: Record<string, string[]> = {};
    worker.use(log.handler, ...fundsApi(undefined, sent));
    const funds = [groceryFund(), homeFund()];
    await render(
      <template>
        <FundsPage @funds={{funds}} @members={{PEOPLE}} @canChange={{true}} />
      </template>,
    );

    await click('[data-test-save-keepers]');
    assert.deepEqual(await log.sent(), []);
    await click(
      `[data-test-fund="${HOME_FUND_ID}"] [data-test-keeper="${MARUF.id}"]`,
    );
    await click('[data-test-save-keepers]');

    assert.deepEqual(sent, { [HOME_FUND_ID]: [MARUF.id] });
    assert.deepEqual(await log.sent(), [`PUT funds/${HOME_FUND_ID}/keepers`]);
  });

  test("someone who can't change keepers sees each fund's keepers, with nothing to press", async function (assert) {
    // GIVEN Maruf keeps the grocery fund; nobody keeps the home fund
    // WHEN  someone who can't change keepers (a member) opens the page
    // THEN  the grocery fund reads "✓ Maruf" and the home fund "No fund
    //       keepers yet.", with no button and no Save
    const funds = [groceryFund({ keepers: [keeper(MARUF)] }), homeFund()];

    await render(
      <template>
        <FundsPage @funds={{funds}} @members={{PEOPLE}} @canChange={{false}} />
      </template>,
    );

    assert.deepEqual(chipsOf(GROCERY_FUND_ID), ['✓ Maruf']);
    assert
      .dom(`[data-test-fund="${HOME_FUND_ID}"] [data-test-no-keepers]`)
      .hasText('No fund keepers yet.');
    assert.dom('[data-test-fund] button').doesNotExist();
    assert.dom('[data-test-save-keepers]').doesNotExist();
  });

  const refusals = [
    [400, "Shusil isn't a current member."],
    [403, 'Only the owner can do this.'],
    [404, 'Member not found.'],
  ] as const;
  for (const [status, message] of refusals) {
    test(`shows the API's refusal on Save and keeps the chosen keepers (${status})`, async function (assert) {
      // GIVEN the API refuses the keepers: ${message}
      // WHEN  the owner presses "+ Shusil" under the grocery fund and saves
      // THEN  the page shows the API's words, and Shusil stays chosen
      worker.use(
        http.put('*/api/v1/funds/:id/keepers', () =>
          HttpResponse.json(
            { success: false, message, errors: [message] },
            { status },
          ),
        ),
      );
      const funds = [groceryFund(), homeFund()];
      await render(
        <template>
          <FundsPage @funds={{funds}} @members={{PEOPLE}} @canChange={{true}} />
        </template>,
      );

      await click(
        `[data-test-fund="${GROCERY_FUND_ID}"] [data-test-keeper="${SHUSIL.id}"]`,
      );
      await click('[data-test-save-keepers]');

      assert.dom('[data-test-funds-error]').hasText(message);
      assert
        .dom(
          `[data-test-fund="${GROCERY_FUND_ID}"] [data-test-keeper="${SHUSIL.id}"]`,
        )
        .hasText('✓ Shusil');
    });
  }

  /** Each section's label, without its hint. */
  const labels = () =>
    findAll('[data-test-fund-label]').map((label) => label.textContent?.trim());

  test('a member sees a fund the home made and its keepers, with nothing to change', async function (assert) {
    // GIVEN the home made New sofa, which Maruf keeps
    // WHEN  someone who can't change funds (a member) opens the page
    // THEN  its section comes last and reads "✓ Maruf", with no Rename or
    //       Close fund
    const funds = [
      groceryFund(),
      homeFund(),
      newSofa({ keepers: [keeper(MARUF)] }),
    ];

    await render(
      <template>
        <FundsPage @funds={{funds}} @members={{PEOPLE}} @canChange={{false}} />
      </template>,
    );

    assert.deepEqual(labels(), [
      'Fund keepers of the grocery fund',
      'Fund keepers of the home fund',
      'Fund keepers of New sofa',
    ]);
    assert.deepEqual(chipsOf(SOFA_ID), ['✓ Maruf']);
    assert.dom('[data-test-rename-fund]').doesNotExist();
    assert.dom('[data-test-close-fund]').doesNotExist();
  });

  test('the keepers of a fund the home made are chosen and saved as the others', async function (assert) {
    // GIVEN the home made New sofa, which nobody keeps
    // WHEN  the owner presses "+ Shusil" under it and saves
    // THEN  its keepers are sent: Shusil
    const sent: Record<string, string[]> = {};
    const funds = [groceryFund(), homeFund(), newSofa()];
    worker.use(...fundsApi(funds, sent));
    await render(
      <template>
        <FundsPage @funds={{funds}} @members={{PEOPLE}} @canChange={{true}} />
      </template>,
    );

    await click(
      `[data-test-fund="${SOFA_ID}"] [data-test-keeper="${SHUSIL.id}"]`,
    );
    await click('[data-test-save-keepers]');

    assert.deepEqual(sent, { [SOFA_ID]: [SHUSIL.id] });
  });

  test('a fund the home made is renamed in a popup, and shows its new name', async function (assert) {
    // GIVEN the home made New sofa
    // WHEN  the owner presses Rename, the one on New sofa, and saves "Sofa
    //       and table"
    // THEN  the popup starts on its name; the new one is sent, the popup
    //       closes, and the page says it
    const sofa = newSofa();
    const sent: string[] = [];
    worker.use(
      ...fundsApi([groceryFund(), homeFund(), sofa]),
      renameFundApi(sofa, sent),
    );
    const funds = await this.owner.lookup('service:funds').list();
    await render(
      <template>
        <FundsPage @funds={{funds}} @members={{PEOPLE}} @canChange={{true}} />
      </template>,
    );
    assert.dom('[data-test-rename-fund]').exists({ count: 1 });

    await click(`[data-test-fund="${SOFA_ID}"] [data-test-rename-fund]`);
    assert.dom('[data-test-rename-fund-dialog] h2').hasText('Rename fund');
    assert.dom('[data-test-fund-name]').hasValue('New sofa');
    await fillIn('[data-test-fund-name]', 'Sofa and table');
    await click('[data-test-save-fund-name]');

    assert.deepEqual(sent, ['Sofa and table']);
    assert.dom('[data-test-rename-fund-dialog]').doesNotExist();
    assert.strictEqual(labels()[2], 'Fund keepers of Sofa and table');
  });

  test('a name in use is refused in the popup, which stays open', async function (assert) {
    // GIVEN the home made New sofa, and has another fund called Trip
    // WHEN  the owner renames New sofa to "Trip"
    // THEN  the popup says there's already one, with "Trip" still in it
    const message = "There's already a fund called Trip.";
    worker.use(
      http.put('*/api/v1/funds/:id', () =>
        HttpResponse.json(
          { success: false, message, errors: [message] },
          { status: 409 },
        ),
      ),
    );
    const funds = [groceryFund(), homeFund(), newSofa()];
    await render(
      <template>
        <FundsPage @funds={{funds}} @members={{PEOPLE}} @canChange={{true}} />
      </template>,
    );
    await click('[data-test-rename-fund]');
    await fillIn('[data-test-fund-name]', 'Trip');

    await click('[data-test-save-fund-name]');

    assert.dom('[data-test-fund-name-error]').hasText(message);
    assert.dom('[data-test-fund-name]').hasValue('Trip');
  });

  test('closing a fund the home made says what happens, then takes it off the page', async function (assert) {
    // GIVEN the home made New sofa, which is empty
    // WHEN  the owner presses Close fund, and Close fund again in the popup
    // THEN  the popup says what closing does; then New sofa is gone
    const sofa = newSofa();
    worker.use(
      ...fundsApi([groceryFund(), homeFund(), sofa]),
      closeFundApi(sofa),
    );
    const funds = await this.owner.lookup('service:funds').list();
    await render(
      <template>
        <FundsPage @funds={{funds}} @members={{PEOPLE}} @canChange={{true}} />
      </template>,
    );
    assert.dom('[data-test-close-fund]').exists({ count: 1 });

    await click('[data-test-close-fund]');
    assert.dom('[data-test-close-fund-dialog] h2').hasText('Close New sofa?');
    assert
      .dom('[data-test-close-fund-dialog] p')
      .hasText(
        "It leaves Funds and takes no more money. Its entries stay, and its name is free again. You can't open it again. What it paid for can't be returned or changed after that.",
      );
    assert.dom('[data-test-confirm]').hasText('Close fund');
    await click('[data-test-confirm]');

    assert.dom('[data-test-close-fund-dialog]').doesNotExist();
    assert.dom(`[data-test-fund="${SOFA_ID}"]`).doesNotExist();
    assert.dom('[data-test-fund]').exists({ count: 2 });
  });

  test("a fund that can't close yet says why in the popup, and stays", async function (assert) {
    // GIVEN the home made New sofa, which still has ৳3,000
    // WHEN  the owner closes it
    // THEN  the popup says to move the money first, and New sofa stays
    const message =
      'New sofa still has ৳3,000. Move it to another fund or refund it first.';
    worker.use(
      http.post('*/api/v1/funds/:id/close', () =>
        HttpResponse.json(
          { success: false, message, errors: [message] },
          { status: 400 },
        ),
      ),
    );
    const funds = [groceryFund(), homeFund(), newSofa({ total: '3000.00' })];
    await render(
      <template>
        <FundsPage @funds={{funds}} @members={{PEOPLE}} @canChange={{true}} />
      </template>,
    );
    await click('[data-test-close-fund]');

    await click('[data-test-confirm]');

    assert.dom('[data-test-confirm-error]').hasText(message);
    assert.dom(`[data-test-fund="${SOFA_ID}"]`).exists();
  });
});
