import { module, test } from 'qunit';
import { click, currentURL, visit } from '@ember/test-helpers';
import { http } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  mealDefaultsApi,
  mealSessionsApi,
  todaysMealsApi,
} from 'colivo-web/tests/helpers/meals';
import { TAB_HOME_KEY } from 'colivo-web/services/current-home';
import {
  homesApi,
  loggedInAs,
  newHomeSetup,
  OUR_FLAT_ID,
} from 'colivo-web/tests/helpers/accounts';
import { billCategoriesApi } from 'colivo-web/tests/helpers/bill-categories';
import {
  publicContactsApi,
  publicHomeApi,
  rahima,
} from 'colivo-web/tests/helpers/contacts';
import {
  entryUpdatesApi,
  waitingEntriesApi,
} from 'colivo-web/tests/helpers/entries';
import { fundsApi } from 'colivo-web/tests/helpers/funds';
import {
  homeSummary,
  homeSummaryApi,
} from 'colivo-web/tests/helpers/home-summary';
import { publicMembersApi } from 'colivo-web/tests/helpers/members';
import {
  homeRulesApi,
  ourRules,
  roomB,
  roomsApi,
} from 'colivo-web/tests/helpers/rooms';

/** Each Home settings link, where it goes, its title and something on it. */
const PAGES = [
  ['landlord', '/settings/home', 'Home & landlord', 'Nurul Hossain'],
  ['rooms', '/settings/rooms', 'Rooms', 'Hijam, Maruf'],
  ['members', '/members', 'Members & roles', 'Rabbi Hasan'],
  ['rules', '/settings/rules', 'Home rules', 'Notice to leave'],
  ['bills', '/settings/bills', 'Bills & categories', 'Landlord rent'],
  ['contacts', '/contacts', 'Contacts', 'Rahima Begum'],
] as const;

module('Acceptance | settings nav', function (hooks) {
  setupApplicationTest(hooks);
  // Home reads today's meals, and Home rules the meal sessions (Phase 3);
  // Home, the funds, its stat cards' summary, my rejected or deleted
  // entries, and those waiting for me (Phase 4).
  setupMsw(
    hooks,
    todaysMealsApi(),
    ...mealSessionsApi(),
    ...mealDefaultsApi(),
    ...fundsApi([]),
    homeSummaryApi(homeSummary()),
    entryUpdatesApi(),
    waitingEntriesApi(),
  );

  test('acceptance: member opens every Home settings page from the sidebar, read-only', async function (assert) {
    // GIVEN Maruf, a member of "Our Flat", which is all set up
    // WHEN  he opens each Home settings page from the sidebar
    // THEN  each opens with its title and what it lists, and no button
    worker.use(
      loggedInAs('member'),
      publicHomeApi(),
      ...roomsApi([roomB]),
      publicMembersApi(),
      ...homeRulesApi(ourRules),
      ...billCategoriesApi(),
      ...publicContactsApi([rahima]),
    );
    await visit('/');

    for (const [link, url, title, shown] of PAGES) {
      await click(`[data-test-nav-${link}]`);

      assert.strictEqual(currentURL(), url);
      assert.dom('main h1').hasText(title);
      assert.dom('main').includesText(shown);
      assert.dom('main button').doesNotExist(`${title} has no button`);
    }
  });

  test('opening /settings lands on Home rules', async function (assert) {
    // GIVEN the owner of "Our Flat", with the home rules saved
    // WHEN  they open /settings, Home rules' address until now
    // THEN  Home rules opens at its own address
    worker.use(loggedInAs('owner'), ...homeRulesApi(ourRules));

    await visit('/settings');

    assert.strictEqual(currentURL(), '/settings/rules');
    assert.dom('main h1').hasText('Home rules');
  });

  test('a member opening Members and Bills makes one request each', async function (assert) {
    // GIVEN Maruf, a member of "Our Flat"
    // WHEN  he opens Members, then Bills
    // THEN  only those two lists are read: no rooms and no contacts, which
    //       only the forms he doesn't get need
    const reads: string[] = [];
    worker.use(
      http.get('*/api/v1/*', ({ request }) => {
        reads.push(new URL(request.url).pathname.replace('/api/v1/', ''));
        return undefined;
      }),
      loggedInAs('member'),
      publicMembersApi(),
      ...billCategoriesApi(),
      ...roomsApi(),
      ...publicContactsApi(),
    );

    await visit('/members');
    await visit('/settings/bills');

    assert.deepEqual(reads, ['me', 'members', 'bill-categories']);
  });

  test('choosing a page closes the phone menu', async function (assert) {
    // GIVEN Maruf on his Home page, with the phone menu open
    // WHEN  he chooses Rooms
    // THEN  Rooms opens and the menu is closed
    worker.use(loggedInAs('member'), ...roomsApi([roomB]));
    await visit('/');
    await click('[data-test-menu-button]');
    assert.dom('[data-test-sidebar]').hasAttribute('data-open', 'true');

    await click('[data-test-nav-rooms]');

    assert.strictEqual(currentURL(), '/settings/rooms');
    assert.dom('[data-test-sidebar]').hasAttribute('data-open', 'false');
  });

  test('switching home closes the phone menu', async function (assert) {
    // GIVEN Rabbi, in "Our Flat" and "Green House", with the phone menu open
    // WHEN  he switches to Green House
    // THEN  Green House opens and the menu is closed
    worker.use(...homesApi(undefined, { loggedIn: true }), newHomeSetup);
    sessionStorage.setItem(TAB_HOME_KEY, OUR_FLAT_ID);
    await visit('/');
    await click('[data-test-menu-button]');

    await click('[data-test-home-switcher]');
    await click('[data-test-home-switch="Green House"]');

    assert.dom('[data-test-shell-home]').includesText('Green House');
    assert.dom('[data-test-sidebar]').hasAttribute('data-open', 'false');
  });
});
