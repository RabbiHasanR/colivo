import { module, test } from 'qunit';
import { click, findAll, render } from '@ember/test-helpers';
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
} from 'colivo-web/tests/helpers/funds';
import FundsPage from 'colivo-web/components/settings/funds-page';

/** The chips of a fund ("grocery", "home"), as they read. */
const chipsOf = (kind: string) =>
  findAll(`[data-test-fund="${kind}"] [data-test-keeper]`).map((chip) =>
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

    assert.deepEqual(chipsOf('grocery'), ['✓ Maruf', '+ Shusil']);
    assert.deepEqual(chipsOf('home'), ['+ Maruf', '+ Shusil']);
    assert
      .dom('[data-test-funds-note]')
      .hasText(
        "The owner and every manager can always hold both funds. Fund keepers receive and confirm money paid to them, spend or give out only the cash they hold, and hand it to other holders. Someone who still holds cash can't be removed until they hand it over.",
      );
    assert.dom('[data-test-save-keepers]').hasText('Save');

    await click(`[data-test-fund="grocery"] [data-test-keeper="${SHUSIL.id}"]`);
    await click(`[data-test-fund="grocery"] [data-test-keeper="${MARUF.id}"]`);

    assert.deepEqual(chipsOf('grocery'), ['+ Maruf', '✓ Shusil']);
    assert
      .dom(`[data-test-fund="grocery"] [data-test-keeper="${SHUSIL.id}"]`)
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

    assert.deepEqual(chipsOf('grocery'), ['+ Maruf', '✓ Shusil · holds ৳140']);
    assert
      .dom(`[data-test-fund="grocery"] [data-test-keeper="${SHUSIL.id}"]`)
      .isDisabled();
    assert
      .dom(`[data-test-fund="home"] [data-test-keeper="${MARUF.id}"]`)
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
    await click(`[data-test-fund="home"] [data-test-keeper="${MARUF.id}"]`);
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

    assert.deepEqual(chipsOf('grocery'), ['✓ Maruf']);
    assert
      .dom('[data-test-fund="home"] [data-test-no-keepers]')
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
        `[data-test-fund="grocery"] [data-test-keeper="${SHUSIL.id}"]`,
      );
      await click('[data-test-save-keepers]');

      assert.dom('[data-test-funds-error]').hasText(message);
      assert
        .dom(`[data-test-fund="grocery"] [data-test-keeper="${SHUSIL.id}"]`)
        .hasText('✓ Shusil');
    });
  }
});
