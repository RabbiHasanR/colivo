import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import {
  click,
  fillIn,
  findAll,
  render,
  select,
  triggerEvent,
} from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { me } from 'colivo-web/tests/helpers/accounts';
import { billsToPay, billsToPayApi } from 'colivo-web/tests/helpers/bills';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  HIJAM,
  MARUF,
  PEOPLE,
  SHUSIL,
  groceryFund,
  holder,
  homeFund,
  shopper,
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
    worker.use(...membersApi(PEOPLE), billsToPayApi(billsToPay()));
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
          <MoveMoneyDialog @move="put" @onClose={{noop}} @onSaved={{noop}} />
        </template>,
      );

      assert.dom('[data-test-payment-form]').exists();
      assert.deepEqual(texts('[data-test-whose-money] option'), [...givers]);
    });
  }

  const ALL = [
    'Put money in',
    'Give money',
    'Hand over cash',
    'Refund a member',
  ];
  const cases = [
    // [who, their role, whether they have money given, what they can do]
    ['the owner', owner, 'owner', false, ALL],
    ['a manager', HIJAM, 'manager', false, ALL],
    ['a keeper', SHUSIL, 'member', false, ALL.slice(0, 3)],
    [
      'a member with money given to them',
      MARUF,
      'member',
      true,
      ['Put money in', 'Hand over cash'],
    ],
    ['a member with none', MARUF, 'member', false, ['Put money in']],
  ] as const;
  for (const [who, person, role, given, moves] of cases) {
    test(`${who} is offered only what they can do`, async function (assert) {
      // GIVEN Rabbi (owner) and Hijam (manager) hold both funds, Shusil
      //       keeps the grocery fund, and Maruf holds nothing
      // WHEN  ${who} opens Move money
      // THEN  What are you doing? offers ${moves.join(', ')}
      if (role === 'member') worker.use(publicMembersApi(PEOPLE));
      const fundsService = this.owner.lookup('service:funds');
      if (given) {
        const [grocery, home] = fundsService.shown!;
        const withMoney = { ...grocery!, with_shoppers: [shopper(MARUF)] };
        fundsService.shown = [withMoney, home!];
      }
      this.owner.lookup('service:session').me = me(role, {
        id: person.id,
        name: person.name,
      });

      await render(
        <template>
          <MoveMoneyDialog @move="put" @onClose={{noop}} @onSaved={{noop}} />
        </template>,
      );

      assert.deepEqual(texts('[data-test-move]'), [...moves]);
    });
  }

  const forms = [
    // [the move, its request, the steps that fill it, its save, its error,
    //  what is typed]
    [
      'put',
      'fund-in',
      async () => {
        await select('[data-test-who-got-it]', HIJAM.id);
        await fillIn('[data-test-payment-amount]', '9000');
        await triggerEvent('[data-test-payment-receipt] input', 'change', {
          files: [pngFile('receipt.png')],
        });
      },
      '[data-test-save-payment]',
      '[data-test-payment-error]',
      {
        '[data-test-who-got-it]': HIJAM.id,
        '[data-test-payment-amount]': '9000',
      },
    ],
    [
      'give',
      'give',
      async () => {
        await select('[data-test-give-to]', MARUF.id);
        await fillIn('[data-test-give-amount]', '9000');
      },
      '[data-test-save-give]',
      '[data-test-give-error]',
      { '[data-test-give-to]': MARUF.id, '[data-test-give-amount]': '9000' },
    ],
    [
      'hand',
      'handover',
      async () => {
        await select('[data-test-hand-to]', HIJAM.id);
        await fillIn('[data-test-hand-amount]', '9000');
      },
      '[data-test-save-hand]',
      '[data-test-hand-error]',
      { '[data-test-hand-to]': HIJAM.id, '[data-test-hand-amount]': '9000' },
    ],
    [
      'refund',
      'refund',
      async () => {
        await select('[data-test-refund-to]', MARUF.id);
        await fillIn('[data-test-refund-amount]', '9000');
        await triggerEvent('[data-test-refund-receipt] input', 'change', {
          files: [pngFile('receipt.png')],
        });
      },
      '[data-test-save-refund]',
      '[data-test-refund-error]',
      {
        '[data-test-refund-to]': MARUF.id,
        '[data-test-refund-amount]': '9000',
      },
    ],
  ] as const;
  for (const [move, address, fill, save, error, typed] of forms) {
    test(`a refused ${move} says why, keeps what was typed and sends the same id again`, async function (assert) {
      // GIVEN the API refuses it: more than Rabbi (owner) holds
      // WHEN  he fills ${move} with ৳9,000 and saves it twice
      // THEN  the form shows the API's words and what he typed; both tries
      //       send one id
      const words = "You can't move more than the cash you hold.";
      const ids: string[] = [];
      worker.use(
        ...uploadsApi(),
        http.post(`*/api/v1/entries/${address}`, async ({ request }) => {
          ids.push(((await request.json()) as { id: string }).id);
          return HttpResponse.json(
            { success: false, message: words, errors: [words] },
            { status: 400 },
          );
        }),
      );
      this.owner.lookup('service:session').me = me('owner', { id: owner.id });
      await render(
        <template>
          <MoveMoneyDialog @move={{move}} @onClose={{noop}} @onSaved={{noop}} />
        </template>,
      );
      await fill();

      await click(save);
      await click(save);

      assert.dom(error).hasText(words);
      for (const [field, value] of Object.entries(typed)) {
        assert.dom(field).hasValue(value);
      }
      assert.strictEqual(ids.length, 2);
      assert.strictEqual(new Set(ids).size, 1, 'one id');
    });
  }

  test('it points to Add expense for money paid to someone outside the home', async function (assert) {
    // GIVEN Rabbi (owner) opens Move money
    // WHEN  the form shows
    // THEN  it says money paid to a shop, the landlord or a company is
    //       recorded on Expenses, with a link that opens Add expense there
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });

    await render(
      <template>
        <MoveMoneyDialog @move="put" @onClose={{noop}} @onSaved={{noop}} />
      </template>,
    );

    assert
      .dom('[data-test-move-use-expenses]')
      .hasText('Paid a shop, the landlord or a company? Use Expenses ›');
    assert
      .dom('[data-test-move-use-expenses] a')
      .hasAttribute('href', '/expenses?add=groceries');
  });
});
