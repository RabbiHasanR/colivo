import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import {
  asPublicMember,
  member,
  owner,
} from 'colivo-web/tests/helpers/members';
import MemberDirectory from 'colivo-web/components/members/member-directory';

module('Integration | Component | members/member-directory', function (hooks) {
  setupRenderingTest(hooks);

  test('lists each member with their phone, room, role and join date', async function (assert) {
    // GIVEN Maruf in Room B since he joined on 21 Nov 2026, and Rabbi, the
    //       owner, who doesn't live in the home and has no phone
    // WHEN  the members are shown to another member
    // THEN  the columns are Name, Phone, Room, Role and Joined; Maruf's row
    //       has his phone, room, role and date; Rabbi's has "—" for the rest
    //       (Phase 3b: the phone, changed from Phase 2's T80.3)
    const people = [
      member({
        room: {
          id: 'room-b',
          name: 'Room B',
          since: '2026-11-21',
          leaves_on: null,
        },
      }),
      { ...owner, joined_on: null, phone: null },
    ].map(asPublicMember);

    await render(<template><MemberDirectory @members={{people}} /></template>);

    const heads = [
      ...document.querySelectorAll('[data-test-member-directory] thead th'),
    ].map((head) => head.textContent?.trim());
    const cells = (name: string) =>
      [
        ...document.querySelectorAll(
          `[data-test-member-row="${name}"] [data-test-cell]`,
        ),
      ].map((cell) => cell.textContent?.trim());
    assert.deepEqual(heads, ['Name', 'Phone', 'Room', 'Role', 'Joined']);
    assert.deepEqual(cells('Maruf'), [
      '+8801812345678',
      'Room B',
      'Member',
      '21 Nov 2026',
    ]);
    assert.deepEqual(cells('Rabbi Hasan'), ['—', '—', 'Owner', '—']);
  });

  test('says "Away until 22 Nov" on the row of anyone away today', async function (assert) {
    // GIVEN Maruf is away until 22 Nov; Rabbi isn't away
    // WHEN  the members are shown to another member
    // THEN  Maruf's row says "Away until 22 Nov"; Rabbi's says nothing
    const people = [member({ away_until: '2026-11-22' }), owner].map(
      asPublicMember,
    );

    await render(<template><MemberDirectory @members={{people}} /></template>);

    assert
      .dom('[data-test-member-row="Maruf"] [data-test-away-until]')
      .hasText('Away until 22 Nov');
    assert
      .dom('[data-test-member-row="Rabbi Hasan"] [data-test-away-until]')
      .doesNotExist();
  });
});
