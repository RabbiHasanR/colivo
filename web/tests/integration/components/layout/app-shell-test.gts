import { module, test } from 'qunit';
import { click, render, settled } from '@ember/test-helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  contactsApi,
  rahima,
  salma,
  speedNet,
} from 'colivo-web/tests/helpers/contacts';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import AppShell from 'colivo-web/components/layout/app-shell';
import {
  me,
  meIn,
  OUR_FLAT_ID,
  ourFlat,
  twoHomes,
} from 'colivo-web/tests/helpers/accounts';

module('Integration | Component | layout/app-shell', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('menu button opens and closes the sidebar', async function (assert) {
    // GIVEN the Colivo shell (the menu button is for screens below 1024px)
    // WHEN  the menu button is pressed, then pressed again
    // THEN  it opens the sidebar it controls, then closes it
    await render(
      <template>
        <AppShell>Page</AppShell>
      </template>,
    );
    const sidebarId = document
      .querySelector('[data-test-sidebar]')
      ?.getAttribute('id');

    assert
      .dom('[data-test-menu-button]')
      .hasAttribute('aria-controls', sidebarId ?? 'missing');
    assert
      .dom('[data-test-menu-button]')
      .hasAttribute('aria-expanded', 'false');

    await click('[data-test-menu-button]');
    assert.dom('[data-test-menu-button]').hasAttribute('aria-expanded', 'true');
    assert.dom('[data-test-sidebar]').hasAttribute('data-open', 'true');

    await click('[data-test-menu-button]');
    assert
      .dom('[data-test-menu-button]')
      .hasAttribute('aria-expanded', 'false');
    assert.dom('[data-test-sidebar]').hasAttribute('data-open', 'false');
  });

  for (const [name, homes, shown] of [
    ['one home', [ourFlat], false],
    ['two homes', twoHomes, true],
  ] as const) {
    test(`shows the home switcher only for a person in several homes (${name})`, async function (assert) {
      // GIVEN Rabbi is in Our Flat, his only home or one of two
      // WHEN  the shell is shown
      // THEN  it names Our Flat; the name opens a home menu only with two homes
      const session = this.owner.lookup('service:session');
      session.me = meIn(OUR_FLAT_ID, [...homes]);

      await render(
        <template>
          <AppShell>Page</AppShell>
        </template>,
      );

      assert.dom('[data-test-shell-home]').includesText('Our Flat');
      if (shown) assert.dom('[data-test-home-switcher]').exists();
      else assert.dom('[data-test-home-switcher]').doesNotExist();
    });
  }

  test('the name card opens My profile', async function (assert) {
    // GIVEN Rabbi is logged in to Our Flat
    // WHEN  the shell is shown
    // THEN  his name card is a link to My profile
    // LinkTo builds its href only once the router is set up.
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    const session = this.owner.lookup('service:session');
    session.me = meIn(OUR_FLAT_ID, [ourFlat]);

    await render(
      <template>
        <AppShell>Page</AppShell>
      </template>,
    );

    assert.dom('[data-test-nav-profile]').hasAttribute('href', '/profile');
    assert.dom('[data-test-nav-profile]').includesText('Rabbi Hasan');
  });

  test('shows Home settings to the owner and managers, not to a member', async function (assert) {
    // GIVEN the owner, a manager, and then a member, is logged in
    // WHEN  the shell is rendered for each
    // THEN  the owner and the manager see Home settings; the member doesn't
    const session = this.owner.lookup('service:session');
    const shown: Record<string, boolean> = {};
    for (const role of ['owner', 'manager', 'member'] as const) {
      session.me = me(role);
      await render(
        <template>
          <AppShell>Page</AppShell>
        </template>,
      );
      shown[role] = Boolean(document.querySelector('[data-test-nav-settings]'));
    }

    assert.deepEqual(shown, { owner: true, manager: true, member: false });
  });

  test('the Contacts card names the cook and the internet provider, and the past count', async function (assert) {
    // GIVEN Rahima (cook) and SpeedNet (internet) now, and Salma who left
    // WHEN  the shell is rendered for the owner, and then for a member
    // THEN  the owner's card says "Cook Rahima · Internet SpeedNet · 1 past";
    //       the member's has no past count
    const session = this.owner.lookup('service:session');
    const contacts = this.owner.lookup('service:contacts');
    worker.use(...contactsApi([rahima, speedNet, salma]));

    session.me = me('owner');
    await contacts.loadSummary(true);
    await render(
      <template>
        <AppShell>Page</AppShell>
      </template>,
    );
    assert
      .dom('[data-test-contacts-card]')
      .hasText('Contacts Cook Rahima · Internet SpeedNet · 1 past');

    session.me = me('member');
    await contacts.loadSummary(false);
    await settled();
    assert
      .dom('[data-test-contacts-card]')
      .hasText('Contacts Cook Rahima · Internet SpeedNet');
  });
});
