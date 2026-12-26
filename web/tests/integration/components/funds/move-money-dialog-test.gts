import { module, test } from 'qunit';
import { findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { me } from 'colivo-web/tests/helpers/accounts';
import {
  HIJAM,
  MARUF,
  PEOPLE,
  SHUSIL,
  groceryFund,
  holder,
  homeFund,
} from 'colivo-web/tests/helpers/funds';
import {
  membersApi,
  owner,
  publicMembersApi,
} from 'colivo-web/tests/helpers/members';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import MoveMoneyDialog from 'colivo-web/components/funds/move-money-dialog';

const texts = (selector: string) =>
  findAll(selector).map((each) => each.textContent?.trim());

const noop = () => {};

module('Integration | Component | funds/move-money-dialog', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  hooks.beforeEach(function () {
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    // Rabbi (owner) and Hijam (manager) hold both funds, Shusil keeps the
    // grocery fund, and Maruf holds nothing.
    const staff = [
      holder(owner, '3120.00', 'owner'),
      holder(HIJAM, '1000.00', 'manager'),
    ];
    this.owner.lookup('service:funds').shown = [
      groceryFund({ holders: [...staff, holder(SHUSIL, '500.00')] }),
      homeFund({ holders: staff }),
    ];
    worker.use(...membersApi(PEOPLE));
  });

  const people = [
    // [who, their role, whose money they choose from]
    [owner, 'owner', ['Mine', 'Hijam Shusil', 'Maruf', 'Shusil']],
    [HIJAM, 'manager', ['Mine', 'Maruf', 'Rabbi Hasan', 'Shusil']],
    [SHUSIL, 'member', ['Mine', 'Hijam Shusil', 'Maruf', 'Rabbi Hasan']],
    [MARUF, 'member', []],
  ] as const;
  for (const [person, role, givers] of people) {
    test(`Whose money is it? is asked of those who hold a fund only (${person.name})`, async function (assert) {
      // GIVEN Rabbi (owner) and Hijam (manager) hold both funds, Shusil
      //       keeps the grocery fund, and Maruf holds nothing
      // WHEN  ${person.name} opens Move money
      // THEN  Whose money is it? offers ${givers.join(', ') || 'nothing: it is not asked'}
      if (role === 'member') worker.use(publicMembersApi(PEOPLE));
      this.owner.lookup('service:session').me = me(role, {
        id: person.id,
        name: person.name,
      });

      await render(
        <template>
          <MoveMoneyDialog @onClose={{noop}} @onSaved={{noop}} />
        </template>,
      );

      assert.dom('[data-test-payment-form]').exists();
      assert.deepEqual(texts('[data-test-whose-money] option'), [...givers]);
    });
  }
});
