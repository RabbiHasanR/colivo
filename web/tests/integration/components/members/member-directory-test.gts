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

  test('lists each member with their room, role and join date', async function (assert) {
    // GIVEN Maruf in Room B since he joined on 21 Nov 2026, and Rabbi, the
    //       owner, who doesn't live in the home
    // WHEN  the members are shown to another member
    // THEN  Maruf's row has his room, role and date; Rabbi's has "—" for both
    const people = [
      member({
        room: {
          id: 'room-b',
          name: 'Room B',
          since: '2026-11-21',
          leaves_on: null,
        },
      }),
      { ...owner, joined_on: null },
    ].map(asPublicMember);

    await render(<template><MemberDirectory @members={{people}} /></template>);

    const cells = (name: string) =>
      [
        ...document.querySelectorAll(
          `[data-test-member-row="${name}"] [data-test-cell]`,
        ),
      ].map((cell) => cell.textContent?.trim());
    assert.deepEqual(cells('Maruf'), ['Room B', 'Member', '21 Nov 2026']);
    assert.deepEqual(cells('Rabbi Hasan'), ['—', 'Owner', '—']);
  });
});
