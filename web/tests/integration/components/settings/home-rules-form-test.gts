import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { ourRules, type HomeRules } from 'colivo-web/tests/helpers/rooms';
import HomeRulesForm from 'colivo-web/components/settings/home-rules-form';

/** Collects the bodies `PUT /home/rules` is sent; answers like the API. */
function savedRulesLog(): unknown[] {
  const sent: unknown[] = [];
  worker.use(
    http.put('*/api/v1/home/rules', async ({ request }) => {
      const fields = (await request.json()) as Omit<HomeRules, 'starts_on'>;
      sent.push(fields);
      return HttpResponse.json({
        success: true,
        message: 'Home rules saved',
        data: { ...fields, starts_on: '2026-11-21' },
      });
    }),
  );
  return sent;
}

module('Integration | Component | settings/home-rules-form', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('shows the saved choices and saves new ones', async function (assert) {
    // GIVEN Our Flat's rules: 2 months' deposit and notice, shared equally
    // WHEN  the owner chooses a 1-month deposit and presses Save rules
    // THEN  the saved choices were shown, and the new rules are sent
    const sent: unknown[] = [];
    worker.use(
      http.put('*/api/v1/home/rules', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json({
          success: true,
          message: 'Home rules saved',
          data: { ...ourRules, deposit_months: 1 },
        });
      }),
    );
    let saved: HomeRules | null = null;
    const onSaved = (rules: HomeRules) => (saved = rules);
    const rules = ourRules;
    await render(
      <template>
        <HomeRulesForm
          @rules={{rules}}
          @canChange={{true}}
          @onSaved={{onSaved}}
        />
      </template>,
    );

    assert
      .dom('[data-test-rule="deposit_months"] [data-test-choice="2"]')
      .isChecked();
    assert
      .dom('[data-test-rule="notice_months"] [data-test-choice="2"]')
      .isChecked();
    assert
      .dom('[data-test-rule="rent_split"] [data-test-choice="equal"]')
      .isChecked();
    assert
      .dom(
        '[data-test-rule="rent_gap_policy"] [data-test-choice="split_equally"]',
      )
      .isChecked();
    await click('[data-test-rule="deposit_months"] [data-test-choice="1"]');
    await click('[data-test-save-rules]');

    assert.deepEqual(sent, [
      {
        deposit_months: 1,
        notice_months: 2,
        rent_basis: 'by_room',
        rent_split: 'equal',
        rent_gap_policy: 'split_equally',
      },
    ]);
    assert.strictEqual((saved as HomeRules | null)?.deposit_months, 1);
  });

  test('a manager sees the rules without Save rules', async function (assert) {
    // GIVEN Our Flat's rules, and a manager looking at them
    // WHEN  the rules form is rendered without the right to change them
    // THEN  the choices show but can't be changed, and there is no Save rules
    const rules = ourRules;
    const onSaved = () => {};
    await render(
      <template>
        <HomeRulesForm
          @rules={{rules}}
          @canChange={{false}}
          @onSaved={{onSaved}}
        />
      </template>,
    );

    assert
      .dom('[data-test-rule="deposit_months"] [data-test-choice="2"]')
      .isChecked();
    assert
      .dom('[data-test-rule="deposit_months"] [data-test-choice="1"]')
      .isDisabled();
    assert.dom('[data-test-save-rules]').doesNotExist();
  });

  test('"How rent is shared" shows the saved way and saves Everyone equally', async function (assert) {
    // GIVEN Our Flat's rules, which share rent by room
    // WHEN  the owner chooses Everyone equally and presses Save rules
    // THEN  By room was shown first, with when a change applies, and
    //       Everyone equally is sent
    const sent = savedRulesLog();
    const rules = ourRules;
    const onSaved = () => {};
    await render(
      <template>
        <HomeRulesForm
          @rules={{rules}}
          @canChange={{true}}
          @onSaved={{onSaved}}
        />
      </template>,
    );

    assert
      .dom('[data-test-rule="rent_basis"] [data-test-choice="by_room"]')
      .isChecked();
    assert
      .dom('[data-test-rule="rent_basis"]')
      .includesText('How rent is shared')
      .includesText('Changes apply from the 1st of next month');
    await click('[data-test-rule="rent_basis"] [data-test-choice="equal"]');
    await click('[data-test-save-rules]');

    assert.strictEqual(
      (sent[0] as { rent_basis?: string } | undefined)?.rent_basis,
      'equal',
    );
  });

  test('choosing Everyone equally hides the rent-change rules and keeps them', async function (assert) {
    // GIVEN Our Flat's rules: by room, rent changes shared by percent, and
    //       gaps covered by the home fund
    // WHEN  the owner chooses Everyone equally and presses Save rules
    // THEN  "When the landlord changes rent" and "If members pay less than
    //       the landlord" are hidden, and their saved choices are still sent
    const sent = savedRulesLog();
    const rules: HomeRules = {
      ...ourRules,
      rent_split: 'percent',
      rent_gap_policy: 'home_fund',
    };
    const onSaved = () => {};
    await render(
      <template>
        <HomeRulesForm
          @rules={{rules}}
          @canChange={{true}}
          @onSaved={{onSaved}}
        />
      </template>,
    );

    await click('[data-test-rule="rent_basis"] [data-test-choice="equal"]');
    assert.dom('[data-test-rule="rent_split"]').doesNotExist();
    assert.dom('[data-test-rule="rent_gap_policy"]').doesNotExist();
    await click('[data-test-save-rules]');

    assert.deepEqual(sent, [
      {
        deposit_months: 2,
        notice_months: 2,
        rent_basis: 'equal',
        rent_split: 'percent',
        rent_gap_policy: 'home_fund',
      },
    ]);
  });
});
