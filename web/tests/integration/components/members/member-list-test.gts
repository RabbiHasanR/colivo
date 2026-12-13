import { module, test } from 'qunit';
import { click, find, findAll, render } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { member, owner, type Member } from 'colivo-web/tests/helpers/members';
import { me, type Role } from 'colivo-web/tests/helpers/accounts';
import MemberList from 'colivo-web/components/members/member-list';

module('Integration | Component | members/member-list', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("shows each member's name, role and status", async function (assert) {
    // GIVEN "Our Flat": its owner, and Maruf, a member
    // WHEN  the members list is rendered
    // THEN  each row shows the name, role and status (the join date is on
    //       the Edit tab: the list has the design's ID column instead)
    const members = [owner, member()];

    await render(<template><MemberList @members={{members}} /></template>);

    assert.dom('[data-test-member-row]').exists({ count: 2 });
    assert
      .dom('[data-test-member-row="Rabbi Hasan"]')
      .includesText('Owner')
      .includesText('Active');
    assert
      .dom('[data-test-member-row="Maruf"]')
      .includesText('Member')
      .includesText('Active');
  });

  test('shows each member\'s ID: its type with ✓, or "ID missing"', async function (assert) {
    // GIVEN the owner gave an NID, Hijam a passport, and Maruf no ID yet
    // WHEN  the members list is rendered
    // THEN  the ID column shows "NID ✓", "Passport ✓" and "ID missing"
    const members = [
      member({ ...owner, id_document_type: 'nid' }),
      member({ id: 'hijam', name: 'Hijam', id_document_type: 'passport' }),
      member(),
    ];

    await render(<template><MemberList @members={{members}} /></template>);

    const idOf = (name: string) =>
      `[data-test-member-row="${name}"] [data-test-member-id]`;
    assert.dom(idOf('Rabbi Hasan')).hasText('NID ✓');
    assert.dom(idOf('Hijam')).hasText('Passport ✓');
    assert.dom(idOf('Maruf')).hasText('ID missing');
  });

  test('offers Deactivate only for members the viewer may deactivate', async function (assert) {
    // GIVEN "Our Flat": the owner, Hijam (a manager) and Maruf (a member)
    // WHEN  the owner, then a manager, looks at the list
    // THEN  nobody can deactivate the owner; the owner can deactivate Hijam
    //       and Maruf; a manager can deactivate Maruf only
    const session = this.owner.lookup('service:session');
    const members = [
      owner,
      member({
        id: '01a1fd00-0000-7000-8000-000000000012',
        name: 'Hijam',
        role: 'manager',
      }),
      member(),
    ];
    const onDeactivate = () => {};
    const offered: Array<[Role, string[]]> = [];

    for (const viewer of ['owner', 'manager'] as const) {
      session.me = me(viewer);
      await render(
        <template>
          <MemberList @members={{members}} @onDeactivate={{onDeactivate}} />
        </template>,
      );
      const names = members
        .map((each) => each.name)
        .filter((name) => find(`[data-test-deactivate="${name}"]`) !== null);
      offered.push([viewer, names]);
    }

    assert.deepEqual(offered, [
      ['owner', ['Hijam', 'Maruf']],
      ['manager', ['Maruf']],
    ]);
  });

  test('the owner gives and takes away the Manager role', async function (assert) {
    // GIVEN "Our Flat": Maruf (a member) and Hijam (a manager)
    // WHEN  the owner looks at the list and presses "Make manager" for Maruf;
    //       then a manager looks at the list
    // THEN  the owner sees the right button for each and Maruf's new role is
    //       sent; a manager sees no role buttons
    const session = this.owner.lookup('service:session');
    const hijam = member({
      id: '01a1fd00-0000-7000-8000-000000000012',
      name: 'Hijam',
      role: 'manager',
    });
    const maruf = member();
    const members = [maruf, hijam];
    const sent: Array<[string, unknown]> = [];
    worker.use(
      http.put('*/api/v1/members/:id/role', async ({ params, request }) => {
        sent.push([String(params['id']), await request.json()]);
        return HttpResponse.json({
          success: true,
          message: 'Role changed',
          data: member({ role: 'manager' }),
        });
      }),
    );
    const changed: Member[] = [];
    const onRoleChanged = (each: Member) => changed.push(each);
    const list = <template>
      <MemberList @members={{members}} @onRoleChanged={{onRoleChanged}} />
    </template>;

    session.me = me('owner');
    await render(list);
    assert.dom('[data-test-role-change="Maruf"]').hasText('Make manager');
    assert.dom('[data-test-role-change="Hijam"]').hasText('Remove manager');
    await click('[data-test-role-change="Maruf"]');
    session.me = me('manager');
    await render(list);

    assert.deepEqual(sent, [[maruf.id, { role: 'manager' }]]);
    assert.deepEqual(
      changed.map((each) => each.role),
      ['manager'],
    );
    assert.strictEqual(findAll('[data-test-role-change]').length, 0);
  });

  test("the owner's row has no role button", async function (assert) {
    // GIVEN the owner of "Our Flat" is looking at the list
    // WHEN  the list shows the owner and Maruf
    // THEN  Maruf's row has a role button; the owner's row has none
    this.owner.lookup('service:session').me = me('owner');
    const members = [owner, member()];
    const onRoleChanged = () => {};

    await render(
      <template>
        <MemberList @members={{members}} @onRoleChanged={{onRoleChanged}} />
      </template>,
    );

    assert.dom('[data-test-role-change="Maruf"]').exists();
    assert.dom('[data-test-role-change="Rabbi Hasan"]').doesNotExist();
  });

  test("a manager can't bring back a past manager", async function (assert) {
    // GIVEN two past members of "Our Flat": Karim, a manager, and Rahim
    // WHEN  a manager looks at them
    // THEN  only Rahim has Reactivate: bringing a manager back is the owner's call
    this.owner.lookup('service:session').me = me('manager');
    const members = [
      member({
        id: '01a1fd00-0000-7000-8000-000000000013',
        name: 'Karim',
        role: 'manager',
        status: 'inactive',
      }),
      member({
        id: '01a1fd00-0000-7000-8000-000000000014',
        name: 'Rahim',
        status: 'inactive',
      }),
    ];
    const onReactivate = () => {};

    await render(
      <template>
        <MemberList @members={{members}} @onReactivate={{onReactivate}} />
      </template>,
    );

    assert.dom('[data-test-reactivate="Rahim"]').exists();
    assert.dom('[data-test-reactivate="Karim"]').doesNotExist();
  });

  test("a manager can't edit the owner's details", async function (assert) {
    // GIVEN "Our Flat": its owner and Maruf
    // WHEN  a manager looks at the list
    // THEN  Maruf's row has Edit; the owner's row doesn't
    this.owner.lookup('service:session').me = me('manager');
    const members = [owner, member()];

    await render(<template><MemberList @members={{members}} /></template>);

    assert.dom('[data-test-edit-member="Maruf"]').exists();
    assert.dom('[data-test-edit-member="Rabbi Hasan"]').doesNotExist();
  });

  test('shows each member\'s room, and "—" for none', async function (assert) {
    // GIVEN the owner in no room, and Maruf in Room B
    // WHEN  the members list is rendered
    // THEN  Maruf's Room is "Room B" and the owner's "—"
    const members = [
      owner,
      member({
        room: {
          id: '01a1fd00-0000-7000-8000-0000000000b2',
          name: 'Room B',
          since: '2026-11-01',
          leaves_on: null,
        },
      }),
    ];

    await render(<template><MemberList @members={{members}} /></template>);

    assert
      .dom('[data-test-member-row="Maruf"] [data-test-member-room-name]')
      .hasText('Room B');
    assert
      .dom('[data-test-member-row="Rabbi Hasan"] [data-test-member-room-name]')
      .hasText('—');
  });

  test('shows each member\'s phone after the name, and "—" for none', async function (assert) {
    // GIVEN the owner with a phone, and Maruf with none (Phase 3b)
    // WHEN  the members list is rendered
    // THEN  the Phone column follows Name; the owner's has his phone and
    //       Maruf's "—"
    const members = [
      owner,
      member({ phone: null, email: 'maruf@example.com' }),
    ];

    await render(<template><MemberList @members={{members}} /></template>);

    const heads = [
      ...document.querySelectorAll('[data-test-member-list] thead th'),
    ].map((head) => head.textContent?.trim());
    assert.deepEqual(heads.slice(0, 2), ['Name', 'Phone']);
    assert
      .dom('[data-test-member-row="Rabbi Hasan"] [data-test-member-phone]')
      .hasText('+8801712345678');
    assert
      .dom('[data-test-member-row="Maruf"] [data-test-member-phone]')
      .hasText('—');
  });

  test('says "Away until 22 Nov" on the row of anyone away today', async function (assert) {
    // GIVEN Maruf is away until 22 Nov; Rabbi isn't away
    // WHEN  the members list is rendered for the owner
    // THEN  Maruf's row says "Away until 22 Nov"; Rabbi's says nothing
    const members = [owner, member({ away_until: '2026-11-22' })];

    await render(<template><MemberList @members={{members}} /></template>);

    assert
      .dom('[data-test-member-row="Maruf"] [data-test-away-until]')
      .hasText('Away until 22 Nov');
    assert
      .dom('[data-test-member-row="Rabbi Hasan"] [data-test-away-until]')
      .doesNotExist();
  });
});
