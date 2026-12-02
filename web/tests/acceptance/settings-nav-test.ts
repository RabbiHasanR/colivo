import { module, test } from 'qunit';
import { click, currentURL, visit } from '@ember/test-helpers';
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

  test.todo(
    'acceptance: member opens every Home settings page from the sidebar, read-only',
    async function (assert) {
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
    },
  );
});
