import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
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

  for (const role of ['owner', 'manager', 'member'] as const) {
    test(`lists Home, Meals, Expenses, I paid and Bills to pay, then the seven Home settings pages (${role})`, async function (assert) {
      // GIVEN someone is logged in to "Our Flat", whatever their role
      // WHEN  the shell is shown
      // THEN  it links to Home, Meals, Expenses, I paid and Bills to pay
      //       (Phase 5), then, under "Home settings", to each page
      (this.owner as unknown as { setupRouter(): void }).setupRouter();
      this.owner.lookup('service:session').me = me(role);

      await render(
        <template>
          <AppShell>Page</AppShell>
        </template>,
      );

      const linksIn = (list: string) =>
        [...document.querySelectorAll(`${list} a`)].map((link) => [
          link.textContent?.trim(),
          link.getAttribute('href'),
        ]);
      assert.deepEqual(linksIn('[data-test-nav-main]'), [
        ['Home', '/'],
        ['Meals', '/meals'],
        ['Expenses', '/expenses'],
        ['I paid', '/i-paid'],
        ['Bills to pay', '/bills-to-pay'],
      ]);
      assert.dom('[data-test-nav-settings-title]').hasText('Home settings');
      assert.deepEqual(linksIn('[data-test-nav-settings]'), [
        ['Home & landlord', '/settings/home'],
        ['Rooms', '/settings/rooms'],
        ['Members', '/members'],
        ['Home rules', '/settings/rules'],
        ['Bills', '/settings/bills'],
        ['Funds', '/settings/funds'],
        ['Contacts', '/contacts'],
      ]);
    });
  }
});
