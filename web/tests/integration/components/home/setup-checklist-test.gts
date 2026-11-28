import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { newHomeSetupBody } from 'colivo-web/tests/helpers/accounts';
import SetupChecklist from 'colivo-web/components/home/setup-checklist';

module('Integration | Component | home/setup-checklist', function (hooks) {
  setupRenderingTest(hooks);

  test('shows each step done or not, and how many are done', async function (assert) {
    // GIVEN a new home: only "home created" is done
    // WHEN  the setup checklist is rendered
    // THEN  every step shows with its words, done or not, and "1 of 6 done"
    const steps = newHomeSetupBody.data?.steps ?? [];

    await render(<template><SetupChecklist @steps={{steps}} /></template>);

    assert.dom('[data-test-setup-progress]').hasText('1 of 6 done');
    assert
      .dom('[data-test-setup-step]')
      .exists({ count: 6 }, 'one line per step');
    assert
      .dom('[data-test-setup-step="landlord"]')
      .includesText('Add the landlord and rent');
    assert
      .dom('[data-test-setup-step="home_created"]')
      .hasAttribute('data-test-done')
      .includesText('Home created');
    assert
      .dom('[data-test-setup-step="members"]')
      .doesNotHaveAttribute('data-test-done')
      .includesText('Add members');
    assert
      .dom('[data-test-setup-step="rooms"]')
      .includesText('Add rooms and rent');
    assert.dom('[data-test-setup-step="rules"]').includesText('Set home rules');
    assert.dom('[data-test-setup-step="bills"]').includesText('Add bills');
  });

  test('the rooms and rules steps open Rooms and Home settings', async function (assert) {
    // GIVEN a new home whose rooms and rules aren't done
    // WHEN  the setup checklist is rendered
    // THEN  "Add rooms and rent" starts on Rooms, "Set home rules" on Home settings
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    const steps = newHomeSetupBody.data?.steps ?? [];

    await render(<template><SetupChecklist @steps={{steps}} /></template>);

    assert
      .dom('[data-test-setup-start="rooms"]')
      .hasAttribute('href', '/settings/rooms');
    assert
      .dom('[data-test-setup-start="rules"]')
      .hasAttribute('href', '/settings');
  });

  test('the bills step opens Bills & categories', async function (assert) {
    // GIVEN a new home whose bills step isn't done
    // WHEN  the setup checklist is rendered
    // THEN  "Add bills" starts on Bills & categories
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    const steps = newHomeSetupBody.data?.steps ?? [];

    await render(<template><SetupChecklist @steps={{steps}} /></template>);

    assert
      .dom('[data-test-setup-start="bills"]')
      .hasAttribute('href', '/settings/bills');
  });

  test('the landlord step opens Home & landlord', async function (assert) {
    // GIVEN a new home whose landlord step isn't done
    // WHEN  the setup checklist is rendered
    // THEN  "Add the landlord and rent" starts on Home & landlord
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    const steps = newHomeSetupBody.data?.steps ?? [];

    await render(<template><SetupChecklist @steps={{steps}} /></template>);

    assert
      .dom('[data-test-setup-start="landlord"]')
      .hasAttribute('href', '/settings/home');
  });
});
