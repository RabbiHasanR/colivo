import { module, test } from 'qunit';
import { click, fillIn, render, triggerEvent } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { member, owner, type Member } from 'colivo-web/tests/helpers/members';
import { roomA, roomsBody } from 'colivo-web/tests/helpers/rooms';
import { pngFile, uploadLog, uploadsApi } from 'colivo-web/tests/helpers/files';
import EditMemberForm from 'colivo-web/components/members/edit-member-form';

module('Integration | Component | members/edit-member-form', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("sends a member's new name and join date, then tells the page", async function (assert) {
    // GIVEN Maruf, joined 21 Nov 2026, and an API that saves changes
    // WHEN  the owner opens his edit form, renames him and moves the date to 1 Nov
    // THEN  the form started from his details, the changes are sent to his
    //       member id, and the page is told
    const maruf = member();
    const sent: Array<[string, unknown]> = [];
    worker.use(
      http.patch('*/api/v1/members/:id', async ({ params, request }) => {
        sent.push([String(params['id']), await request.json()]);
        return HttpResponse.json({
          success: true,
          message: 'Member changed',
          data: member({ name: 'Maruf Hossain', joined_on: '2026-11-01' }),
        });
      }),
    );
    let saved: Member | null = null;
    const onSaved = (changed: Member) => (saved = changed);
    await render(
      <template>
        <EditMemberForm @member={{maruf}} @onSaved={{onSaved}} />
      </template>,
    );

    assert.dom('[data-test-edit-member-name]').hasValue('Maruf');
    assert.dom('[data-test-edit-member-joined-on]').hasValue('2026-11-21');
    await fillIn('[data-test-edit-member-name]', 'Maruf Hossain');
    await fillIn('[data-test-edit-member-joined-on]', '2026-11-01');
    await click('[data-test-edit-member-submit]');

    assert.deepEqual(sent, [
      [maruf.id, { name: 'Maruf Hossain', joined_on: '2026-11-01' }],
    ]);
    assert.strictEqual((saved as Member | null)?.name, 'Maruf Hossain');
  });

  test("sets a member's photo from the Edit tab, then tells the page", async function (assert) {
    // GIVEN Maruf has no photo; the API takes uploads and saves photos
    // WHEN  the owner adds a photo on his Edit tab
    // THEN  it is sent as Maruf's photo, and the page is told
    const log = uploadLog();
    const sent: unknown[] = [];
    const maruf = member();
    worker.use(
      ...uploadsApi(log),
      http.put('*/api/v1/members/:id/photo', async ({ params, request }) => {
        sent.push([params['id'], await request.json()]);
        return HttpResponse.json({
          success: true,
          message: 'Photo saved',
          data: member({ photo_url: 'http://storage.test/colivo/view/maruf' }),
        });
      }),
    );
    let saved = 0;
    const onSaved = () => (saved += 1);
    await render(
      <template>
        <EditMemberForm @member={{maruf}} @onSaved={{onSaved}} />
      </template>,
    );

    await triggerEvent('[data-test-member-photo] input', 'change', {
      files: [pngFile('maruf.png')],
    });

    assert.deepEqual(sent, [[maruf.id, { attachment_id: log.uploaded[0] }]]);
    assert.strictEqual(saved, 1);
  });

  test('shows the log-in read-only for a member who is also in another home', async function (assert) {
    // GIVEN Maruf, whose log-in this home may not change (he is in another home)
    // WHEN  the owner opens his Edit tab
    // THEN  his phone and email are shown as text with "Only they can …",
    //       and there is nothing to type in or send
    const maruf = member({
      email: 'maruf@example.com',
      contact_editable: false,
    });
    const onSaved = () => {};
    await render(
      <template>
        <EditMemberForm @member={{maruf}} @onSaved={{onSaved}} />
      </template>,
    );

    assert.dom('[data-test-contact-value="phone"]').hasText('+8801812345678');
    assert
      .dom('[data-test-contact-value="email"]')
      .hasText('maruf@example.com');
    assert
      .dom('[data-test-contact-note]')
      .hasText('Only they can change their log-in, from My profile.');
    assert.dom('[data-test-contact-input]').doesNotExist();
    assert.dom('[data-test-contact-remove]').doesNotExist();
  });

  test('tells the owner to reactivate a past member to change their log-in', async function (assert) {
    // GIVEN Maruf was deactivated, so his log-in can't be changed
    // WHEN  the owner opens his Edit tab
    // THEN  his phone shows as text with "Reactivate them to change their log-in."
    const maruf = member({ status: 'inactive', contact_editable: false });
    const onSaved = () => {};
    await render(
      <template>
        <EditMemberForm @member={{maruf}} @onSaved={{onSaved}} />
      </template>,
    );

    assert.dom('[data-test-contact-value="phone"]').hasText('+8801812345678');
    assert
      .dom('[data-test-contact-note]')
      .hasText('Reactivate them to change their log-in.');
  });

  test("an owner who doesn't live in the home has no Room", async function (assert) {
    // GIVEN Room A, Maruf, who lives in the home, and Rabbi, who only runs it
    // WHEN  each one's Edit form is shown
    // THEN  Maruf's has Room; Rabbi's doesn't
    const maruf = member();
    const rabbi = { ...owner, joined_on: null, move_from: null };
    const rooms = roomsBody([roomA]);
    const onSaved = () => {};

    await render(
      <template>
        <div data-test-maruf><EditMemberForm
            @member={{maruf}}
            @rooms={{rooms}}
            @onSaved={{onSaved}}
          /></div>
        <div data-test-rabbi><EditMemberForm
            @member={{rabbi}}
            @rooms={{rooms}}
            @onSaved={{onSaved}}
          /></div>
      </template>,
    );

    assert.dom('[data-test-maruf] [data-test-room-editor]').exists();
    assert.dom('[data-test-rabbi] [data-test-room-editor]').doesNotExist();
  });

  test('Save stays off until something changes, then sends only that', async function (assert) {
    // GIVEN Maruf's edit form
    // WHEN  it opens, and his name changes to Maruf Hossain and is saved
    // THEN  Save was off at first, and only the name is sent
    const sent: unknown[] = [];
    worker.use(
      http.patch('*/api/v1/members/:id', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json({
          success: true,
          message: 'Member changed',
          data: member({ name: 'Maruf Hossain' }),
        });
      }),
    );
    const maruf = member();
    const onSaved = () => {};
    await render(
      <template>
        <EditMemberForm @member={{maruf}} @onSaved={{onSaved}} />
      </template>,
    );

    assert.dom('[data-test-edit-member-submit]').isDisabled();
    await fillIn('[data-test-edit-member-name]', 'Maruf Hossain');
    assert.dom('[data-test-edit-member-submit]').isEnabled();
    await click('[data-test-edit-member-submit]');

    assert.deepEqual(sent, [{ name: 'Maruf Hossain' }]);
  });
});
