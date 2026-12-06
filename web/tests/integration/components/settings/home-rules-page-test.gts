import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { me } from 'colivo-web/tests/helpers/accounts';
import HomeRulesPage from 'colivo-web/components/settings/home-rules-page';

module('Integration | Component | settings/home-rules-page', function (hooks) {
  setupRenderingTest(hooks);

  for (const [role, seesForm] of [
    ['owner', true],
    ['manager', false],
    ['member', false],
  ] as const) {
    test(`before the rules are saved, only the owner sees choices (${role})`, async function (assert) {
      // GIVEN "Our Flat", whose owner hasn't saved the home rules
      // WHEN  the owner, a manager or a member opens Home rules
      // THEN  the owner gets the form; the others read that there are none
      this.owner.lookup('service:session').me = me(role);

      await render(<template><HomeRulesPage @rules={{null}} /></template>);

      if (seesForm) {
        assert.dom('[data-test-home-rules-form]').exists();
        assert.dom('[data-test-no-rules]').doesNotExist();
      } else {
        assert.dom('[data-test-home-rules-form]').doesNotExist();
        assert
          .dom('[data-test-no-rules]')
          .hasText('No home rules yet. The owner sets them.');
      }
    });
  }
});
