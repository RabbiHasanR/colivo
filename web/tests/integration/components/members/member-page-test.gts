import { module, test } from 'qunit';
import { findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import { member, owner } from 'colivo-web/tests/helpers/members';
import {
  NEXT_MONTH,
  roomsBody,
  THIS_MONTH,
} from 'colivo-web/tests/helpers/rooms';
import MemberPage from 'colivo-web/components/members/member-page';

const rooms = roomsBody([]);

/** What the viewer may do: Edit, the role and the status. */
function buttons(): string[] {
  const actions =
    '[data-test-edit-this-member], [data-test-role-change], [data-test-deactivate], [data-test-reactivate]';
  return findAll(actions).map((each) => each.textContent.trim());
}

module('Integration | Component | members/member-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("shows a member's details", async function (assert) {
    // GIVEN Maruf in Room B, moving to Room A in December, with a phone and no
    //       email or ID; and Sumi, in no room but sharing the rent
    // WHEN  each one's page is rendered for the owner
    // THEN  Maruf's says each, his plan and "ID missing"; Sumi's says she has
    //       no room and shares the rent
    this.owner.lookup('service:session').me = me('owner');
    const stay = { since: THIS_MONTH, leaves_on: null };
    const maruf = member({
      room: {
        id: 'b',
        name: 'Room B',
        since: THIS_MONTH,
        leaves_on: NEXT_MONTH,
      },
      coming_room: { ...stay, id: 'a', name: 'Room A', since: NEXT_MONTH },
    });
    const sumi = member({ id: 'sumi', name: 'Sumi', shares_rent: true });
    const members = [maruf, sumi];

    await render(
      <template>
        <MemberPage
          @members={{members}}
          @rooms={{rooms}}
          @memberId={{maruf.id}}
        />
      </template>,
    );
    assert.dom('h1').hasText('Maruf');
    assert.dom('[data-test-fact="Phone"]').hasText('+8801812345678');
    assert.dom('[data-test-fact="Email"]').hasText('Not added yet');
    assert.dom('[data-test-fact="Joined on"]').hasText('21 Nov 2026');
    assert.dom('[data-test-fact="Room"]').hasText('Room B');
    assert.dom('[data-test-member-plan]').hasText('Room A from Dec 2026');
    assert.dom('[data-test-fact="Role"]').hasText('Member');
    assert.dom('[data-test-fact="Status"]').hasText('Active');
    assert.dom('[data-test-fact="ID document"]').hasText('ID missing');

    await render(
      <template>
        <MemberPage
          @members={{members}}
          @rooms={{rooms}}
          @memberId={{sumi.id}}
        />
      </template>,
    );
    assert.dom('[data-test-fact="Room"]').hasText('No room · shares the rent');
  });

  test('has only the buttons the viewer may use', async function (assert) {
    // GIVEN a member, a manager, the owner and a past member
    // WHEN  each one's page is rendered for the owner, and for a manager
    // THEN  only the owner changes roles, and only the owner touches a manager's
    //       status; nobody deactivates the owner
    const session = this.owner.lookup('service:session');
    const maruf = member();
    const hijam = member({ id: 'hijam', name: 'Hijam', role: 'manager' });
    const past = member({ id: 'karim', name: 'Karim', status: 'inactive' });
    const members = [owner, maruf, hijam, past];
    const cases = [
      ['owner', maruf, ['Edit', 'Deactivate', 'Make manager']],
      ['owner', hijam, ['Edit', 'Deactivate', 'Remove manager']],
      ['owner', owner, ['Edit']],
      ['owner', past, ['Edit', 'Reactivate', 'Make manager']],
      ['manager', maruf, ['Edit', 'Deactivate']],
      ['manager', hijam, ['Edit']],
      ['manager', owner, []],
      ['manager', past, ['Edit', 'Reactivate']],
    ] as const;

    for (const [role, who, expected] of cases) {
      session.me = me(role);
      await render(
        <template>
          <MemberPage
            @members={{members}}
            @rooms={{rooms}}
            @memberId={{who.id}}
          />
        </template>,
      );
      assert.deepEqual(buttons(), [...expected], `${role} sees ${who.name}`);
    }
  });
});
