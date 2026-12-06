import { module, test } from 'qunit';
import { click, currentURL, visit } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  loggedInAs,
  me,
  newHomeSetup,
} from 'colivo-web/tests/helpers/accounts';
import { membersApi } from 'colivo-web/tests/helpers/members';

module('Acceptance | home', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('owner starts "Add members" from the setup checklist', async function (assert) {
    // GIVEN the owner of a new home is logged in
    // WHEN  they press "Start ›" on the "Add members" step
    // THEN  Members opens; every step not done has a "Start ›"
    worker.use(loggedInAs('owner'), ...membersApi());

    await visit('/');
    // Every step not done has its page now (Phase 2).
    assert.dom('[data-test-setup-start]').exists({ count: 5 });
    assert.dom('[data-test-setup-start="home_created"]').doesNotExist();
    await click('[data-test-setup-start="members"]');

    assert.strictEqual(currentURL(), '/members');
  });

  test('owner opens Members from the empty "Today\'s meals"', async function (assert) {
    // GIVEN the owner of a new home is logged in; only they live there
    // WHEN  they press "Add members" on the empty "Today's meals"
    // THEN  Members opens
    worker.use(loggedInAs('owner'), ...membersApi());

    await visit('/');
    await click('[data-test-empty-state="meals"] [data-test-add-members]');

    assert.strictEqual(currentURL(), '/members');
  });

  test('a member is not offered "Add members"', async function (assert) {
    // GIVEN Maruf, a member (not the owner or a manager), is logged in
    // WHEN  he opens his home page
    // THEN  "Today's meals" has no "Add members"
    worker.use(loggedInAs('member'));

    await visit('/');

    assert.dom('[data-test-empty-state="meals"]').exists();
    assert.dom('[data-test-add-members]').doesNotExist();
  });

  test('a home whose setup is done asks for no checklist', async function (assert) {
    // GIVEN the owner of a home whose setup is done
    // WHEN  they open Home
    // THEN  no checklist is asked for or shown
    let checklistRequests = 0;
    const owner = me('owner');
    worker.use(
      http.get('*/api/v1/me', () =>
        HttpResponse.json({
          success: true,
          message: 'Logged in',
          data: { ...owner, home: { ...owner.home, setup_done: true } },
        }),
      ),
      http.get('*/api/v1/home/setup', () => {
        checklistRequests += 1;
        return undefined;
      }),
    );

    await visit('/');

    assert.strictEqual(checklistRequests, 0, 'no checklist request');
    assert.dom('[data-test-setup-checklist]').doesNotExist();
  });
});
