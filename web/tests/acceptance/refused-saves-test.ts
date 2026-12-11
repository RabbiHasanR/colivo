import { module, test } from 'qunit';
import { click, visit } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import { homeRulesApi } from 'colivo-web/tests/helpers/rooms';
import {
  BREAKFAST_ID,
  LUNCH_ID,
  mealDefaultsApi,
  mealSessionsApi,
} from 'colivo-web/tests/helpers/meals';

/** The API refusing a save: 400 with its message. */
function refuse(method: 'put' | 'patch', path: string) {
  const message = 'Not now.';
  return http[method](`*/api/v1/${path}`, () =>
    HttpResponse.json(
      { success: false, message, errors: [message] },
      { status: 400 },
    ),
  );
}

/**
 * A save that would replace a cached read keeps that read when the API
 * refuses it (found in the Phase 3b manual check, 11 Dec 2026): the page
 * still shows it, and so does the page next time.
 */
module('Acceptance | refused saves', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('a refused Home rules save keeps the rules', async function (assert) {
    // GIVEN the owner on Home rules
    // WHEN  they change the rent basis and the API refuses the save, then
    //       go Home and open Home rules again
    // THEN  the rules are shown each time
    worker.use(
      loggedInAs('owner'),
      refuse('put', 'home/rules'),
      ...homeRulesApi(),
      ...mealSessionsApi(),
    );
    await visit('/settings');

    await click('[data-test-rule="rent_basis"] [data-test-choice="equal"]');
    await click('[data-test-save-rules]');
    assert.dom('[data-test-rule="rent_basis"]').exists();
    await visit('/');
    await visit('/settings');

    assert.dom('[data-test-rule="rent_basis"]').exists();
  });

  test('a refused meal sessions save keeps the sessions', async function (assert) {
    // GIVEN the owner on Home rules, Breakfast off
    // WHEN  they turn Breakfast on and the API refuses the save, then go
    //       Home and open Home rules again
    // THEN  the sessions are shown each time
    worker.use(
      loggedInAs('owner'),
      refuse('put', 'meal-sessions'),
      ...homeRulesApi(),
      ...mealSessionsApi(),
    );
    await visit('/settings');

    await click(`[data-test-session="${BREAKFAST_ID}"]`);
    await click('[data-test-save-sessions]');
    assert.dom(`[data-test-session="${LUNCH_ID}"]`).exists();
    await visit('/');
    await visit('/settings');

    assert.dom(`[data-test-session="${LUNCH_ID}"]`).exists();
  });

  test('a refused default meals save keeps the defaults', async function (assert) {
    // GIVEN a member on My profile
    // WHEN  they add a lunch to their default meals and the API refuses the
    //       save, then go Home and open My profile again
    // THEN  their default meals are shown each time
    worker.use(
      loggedInAs('member'),
      refuse('put', 'meal-defaults/me'),
      ...mealDefaultsApi(),
    );
    await visit('/profile');

    await click(`[data-test-my-defaults] [data-test-more="${LUNCH_ID}"]`);
    await click('[data-test-save-my-defaults]');
    assert
      .dom(`[data-test-my-defaults] [data-test-more="${LUNCH_ID}"]`)
      .exists();
    await visit('/');
    await visit('/profile');

    assert
      .dom(`[data-test-my-defaults] [data-test-more="${LUNCH_ID}"]`)
      .exists();
  });
});
