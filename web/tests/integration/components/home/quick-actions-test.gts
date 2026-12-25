import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { me } from 'colivo-web/tests/helpers/accounts';
import QuickActions from 'colivo-web/components/home/quick-actions';

module('Integration | Component | home/quick-actions', function (hooks) {
  setupRenderingTest(hooks);

  test('Quick actions has To pay for every role', async function (assert) {
    // GIVEN the owner, a manager or a member is on Home
    // WHEN  Quick actions shows
    // THEN  it links to Expenses → To pay
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    for (const role of ['owner', 'manager', 'member'] as const) {
      this.owner.lookup('service:session').me = me(role);
      await render(<template><QuickActions /></template>);

      assert
        .dom('[data-test-quick-to-pay]')
        .hasAttribute('href', '/expenses?tab=to-pay', role);
    }
  });
});
