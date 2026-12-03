import { module, test } from 'qunit';
import {
  click,
  fillIn,
  findAll,
  render,
  select,
  triggerEvent,
} from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import {
  pngFile,
  uploadLog,
  uploadsApi,
  viewUrl,
} from 'colivo-web/tests/helpers/files';
import { me } from 'colivo-web/tests/helpers/accounts';
import { member, owner } from 'colivo-web/tests/helpers/members';
import {
  NEXT_MONTH,
  roomA,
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

  test('his photo is changed and removed in its popup, or added on the circle', async function (assert) {
    // GIVEN Sumi with no photo, and Maruf with one
    // WHEN  the owner adds Sumi's on the circle; then opens Maruf's, changes
    //       it, and removes it after a confirm
    // THEN  each is sent as that member's photo, and the removal as none
    this.owner.lookup('service:session').me = me('owner');
    const log = uploadLog();
    const sent: unknown[] = [];
    const maruf = member({ photo_url: viewUrl('maruf') });
    const sumi = member({ id: 'sumi', name: 'Sumi' });
    const members = [maruf, sumi];
    worker.use(
      ...uploadsApi(log),
      http.put('*/api/v1/members/:id/photo', async ({ params, request }) => {
        sent.push([params['id'], await request.json()]);
        return HttpResponse.json({
          success: true,
          message: 'Photo saved',
          data: maruf,
        });
      }),
    );
    const pick = { files: [pngFile('new.png')] };
    await render(
      <template>
        <MemberPage
          @members={{members}}
          @rooms={{rooms}}
          @memberId={{sumi.id}}
        />
      </template>,
    );
    await triggerEvent('[data-test-member-photo] input', 'change', pick);

    await render(
      <template>
        <MemberPage
          @members={{members}}
          @rooms={{rooms}}
          @memberId={{maruf.id}}
        />
      </template>,
    );
    await click('[data-test-view-member-photo]');
    await triggerEvent('[data-test-member-photo] input', 'change', pick);
    await click('[data-test-remove-member-photo]');
    await click('[data-test-confirm]');

    assert.deepEqual(sent, [
      ['sumi', { attachment_id: log.uploaded[0] }],
      [maruf.id, { attachment_id: log.uploaded[1] }],
      [maruf.id, { attachment_id: null }],
    ]);
    assert.dom('dialog').doesNotExist();
  });

  test('Change room and Change ID open in popups that close once saved', async function (assert) {
    // GIVEN Maruf in no room, with a NID, and Room A with a free bed
    // WHEN  the owner opens Change room and Cancel; then moves him to Room A;
    //       then opens Change ID and saves a passport
    // THEN  Cancel sends nothing; each save is one request and closes its popup
    this.owner.lookup('service:session').me = me('owner');
    const log = requestLog();
    const maruf = member({ id_document_type: 'nid' });
    const members = [maruf];
    const withRoomA = roomsBody([roomA]);
    const answer = () =>
      HttpResponse.json({ success: true, message: 'Saved', data: maruf });
    worker.use(
      log.handler,
      ...uploadsApi(),
      http.put('*/api/v1/members/:id/room', answer),
      http.put('*/api/v1/members/:id/id-document', answer),
    );
    await render(
      <template>
        <MemberPage
          @members={{members}}
          @rooms={{withRoomA}}
          @memberId={{maruf.id}}
        />
      </template>,
    );

    await click('[data-test-change-room]');
    await click('[data-test-change-cancel]');
    assert.dom('dialog').doesNotExist();
    assert.deepEqual(await log.sent(), []);
    await click('[data-test-change-room]');
    await select('[data-test-member-room]', roomA.id);
    await click('[data-test-move-member]');
    assert.dom('dialog').doesNotExist();

    await click('[data-test-change-id]');
    await select('[data-test-id-type]', 'passport');
    await fillIn('[data-test-id-number]', 'A1234567');
    await triggerEvent('[data-test-id-front] input', 'change', {
      files: [pngFile('passport.png')],
    });
    await click('[data-test-id-document-save]');
    assert.dom('dialog').doesNotExist();

    assert.deepEqual(await log.sent(), [
      `PUT members/${maruf.id}/room`,
      'POST attachments',
      `PUT members/${maruf.id}/id-document`,
    ]);
  });

  test('opens the images of their current ID', async function (assert) {
    // GIVEN Maruf has a NID, front and back
    // WHEN  the owner presses View on his page
    // THEN  the dialog shows both through their links
    this.owner.lookup('service:session').me = me('owner');
    worker.use(
      http.get('*/api/v1/members/:id/id-document', () =>
        HttpResponse.json({
          success: true,
          message: 'ID document',
          data: {
            id: 'doc',
            doc_type: 'nid',
            number: '1990123456789',
            front_url: viewUrl('front'),
            back_url: viewUrl('back'),
            created_at: '2026-11-21T10:00:00Z',
          },
        }),
      ),
    );
    const maruf = member({ id_document_type: 'nid' });
    const members = [maruf];
    await render(
      <template>
        <MemberPage
          @members={{members}}
          @rooms={{rooms}}
          @memberId={{maruf.id}}
        />
      </template>,
    );

    await click('[data-test-id-document-view]');

    for (const side of ['front', 'back']) {
      assert
        .dom(`[data-test-id-image="${side}"]`)
        .hasAttribute('src', viewUrl(side));
    }
  });

  test('who may not edit them only looks', async function (assert) {
    // GIVEN the owner, with a photo, in Room A, and no ID
    // WHEN  Hijam, a manager, opens the owner's page and clicks the photo
    // THEN  it opens with nothing to change, and the room and ID can't be
    //       changed either; someone who doesn't live here has no Change room
    const session = this.owner.lookup('service:session');
    const rabbi = {
      ...owner,
      photo_url: viewUrl('rabbi'),
      room: { id: 'a', name: 'Room A', since: THIS_MONTH, leaves_on: null },
    };
    const members = [rabbi];
    const away = [{ ...owner, joined_on: null, move_from: null }];
    const changes =
      '[data-test-member-photo], [data-test-remove-member-photo], [data-test-change-room], [data-test-change-id]';
    session.me = me('manager');
    await render(
      <template>
        <MemberPage
          @members={{members}}
          @rooms={{rooms}}
          @memberId={{rabbi.id}}
        />
      </template>,
    );
    await click('[data-test-view-member-photo]');
    assert.dom('[data-test-photo-dialog] img').exists();
    assert.dom(changes).doesNotExist();

    session.me = me('owner');
    await render(
      <template>
        <MemberPage @members={{away}} @rooms={{rooms}} @memberId={{owner.id}} />
      </template>,
    );
    assert.dom('[data-test-change-id]').hasText('Add ID');
    assert.dom('[data-test-change-room]').doesNotExist();
  });
});
