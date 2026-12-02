import { module, test } from 'qunit';
import { click, currentURL, visit } from '@ember/test-helpers';
import { http } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { loggedInAs } from 'colivo-web/tests/helpers/accounts';
import { billsApi } from 'colivo-web/tests/helpers/bills';
import {
  publicContactsApi,
  publicHomeApi,
  rahima,
} from 'colivo-web/tests/helpers/contacts';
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
  setupMsw(hooks);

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
      ...billsApi(),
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
      ...billsApi(),
      ...roomsApi(),
      ...publicContactsApi(),
    );

    await visit('/members');
    await visit('/settings/bills');

    assert.deepEqual(reads, ['me', 'members', 'bill-categories']);
  });
});
