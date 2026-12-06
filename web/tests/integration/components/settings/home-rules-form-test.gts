import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  homeRulesApi,
  ourRules,
  type HomeRules,
} from 'colivo-web/tests/helpers/rooms';
import HomeRulesForm from 'colivo-web/components/settings/home-rules-form';

/** Our Flat shares by room now, and everyone equally from January 2027. */
const withWaitingChange: HomeRules = {
  ...ourRules,
  rent_basis: 'equal',
  rent_basis_change: { rent_basis: 'equal', starts_on: '2027-01-01' },
};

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
    // THEN  By room was shown first, with nothing to say when, and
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
      .includesText('How rent is shared');
    assert.dom('[data-test-rent-starts]').doesNotExist();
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
        rent_basis_from: 'this_month',
        rent_split: 'percent',
        rent_gap_policy: 'home_fund',
      },
    ]);
  });

  test('another way of sharing starts this month, unless next month is chosen', async function (assert) {
    // GIVEN Our Flat's rules, which share rent by room
    // WHEN  the owner chooses Everyone equally, then From next month, and saves
    // THEN  From this month was chosen at first, and next month is sent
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

    await click('[data-test-rule="rent_basis"] [data-test-choice="equal"]');
    assert.dom('[data-test-rent-starts="this_month"]').isChecked();
    await click('[data-test-rent-starts="next_month"]');
    await click('[data-test-save-rules]');

    assert.strictEqual(
      (sent[0] as { rent_basis_from?: string }).rent_basis_from,
      'next_month',
    );
  });

  test('a waiting change is said, and can be brought forward', async function (assert) {
    // GIVEN Our Flat shares by room, with Everyone equally from 1 Jan 2027
    // WHEN  the owner opens Home rules, chooses From this month, and saves
    // THEN  the change was said with its date, and this month is sent
    const sent = savedRulesLog();
    const rules = withWaitingChange;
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
      .dom('[data-test-rent-basis-change]')
      .hasText('From 1 Jan 2027, rent is shared equally.');
    assert.dom('[data-test-rent-starts="next_month"]').isChecked();
    await click('[data-test-rent-starts="this_month"]');
    await click('[data-test-save-rules]');

    const { rent_basis, rent_basis_from } = sent[0] as Record<string, string>;
    assert.deepEqual([rent_basis, rent_basis_from], ['equal', 'this_month']);
  });

  test('changing only the deposit leaves a waiting change alone', async function (assert) {
    // GIVEN Our Flat shares by room, with Everyone equally from 1 Jan 2027
    // WHEN  the owner changes only the deposit and saves
    // THEN  no start is sent, so the API keeps the change as it is
    const sent = savedRulesLog();
    const rules = withWaitingChange;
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

    await click('[data-test-rule="deposit_months"] [data-test-choice="1"]');
    await click('[data-test-save-rules]');

    const body = sent[0] as Record<string, unknown>;
    assert.strictEqual(body['rent_basis'], 'equal');
    assert.notOk('rent_basis_from' in body, 'no start');
  });

  test('saved rules: Save rules stays off until a choice changes, and after saving', async function (assert) {
    // GIVEN Our Flat's rules: 2 months' deposit
    // WHEN  the owner chooses 1 month and saves
    // THEN  Save rules is off at first, on after the choice, off once saved
    worker.use(...homeRulesApi(ourRules));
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

    assert.dom('[data-test-save-rules]').isDisabled();
    await click('[data-test-rule="deposit_months"] [data-test-choice="1"]');
    assert.dom('[data-test-save-rules]').isEnabled();
    await click('[data-test-save-rules]');

    assert.dom('[data-test-save-rules]').isDisabled();
  });

  test('a home with no rules yet can save them as they are shown', async function (assert) {
    // GIVEN a new home, with no rules saved
    // WHEN  the owner opens Home rules and presses Save rules
    // THEN  it was on, and the choices shown are sent
    const sent: unknown[] = [];
    worker.use(
      http.put('*/api/v1/home/rules', async ({ request }) => {
        sent.push(await request.clone().json());
        return undefined;
      }),
      ...homeRulesApi(),
    );
    const onSaved = () => {};
    await render(
      <template>
        <HomeRulesForm
          @rules={{null}}
          @canChange={{true}}
          @onSaved={{onSaved}}
        />
      </template>,
    );

    assert.dom('[data-test-save-rules]').isEnabled();
    await click('[data-test-save-rules]');

    assert.deepEqual(sent, [
      {
        deposit_months: 0,
        notice_months: 0,
        rent_basis: 'by_room',
        rent_split: 'equal',
        rent_gap_policy: 'split_equally',
      },
    ]);
  });
});
