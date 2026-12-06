import { module, test } from 'qunit';
import { click, fillIn, render, triggerEvent } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me, meBody } from 'colivo-web/tests/helpers/accounts';
import { pngFile, uploadLog, uploadsApi } from 'colivo-web/tests/helpers/files';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import ProfilePage from 'colivo-web/components/profile/profile-page';

module('Integration | Component | profile/profile-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('shows who you are as text: name, role, member since, phone and email', async function (assert) {
    // GIVEN Rabbi Hasan, the owner, living here since 1 Nov 2026, with a
    //       phone and no email
    // WHEN  My profile is shown
    // THEN  it shows his name, "Owner · member since November 2026", his
    //       phone and "Not added yet" for the email, as text, with no field
    const session = this.owner.lookup('service:session');
    const rabbi = me('owner', { joined_on: '2026-11-01' });
    session.me = {
      ...rabbi,
      person: { phone: '+8801712345678', email: null },
    };

    await render(<template><ProfilePage /></template>);

    assert.dom('[data-test-profile-name]').hasText('Rabbi Hasan');
    assert
      .dom('[data-test-profile-subtitle]')
      .hasText('Owner · member since November 2026');
    assert.dom('[data-test-fact="Phone"]').hasText('+8801712345678');
    assert.dom('[data-test-fact="Email"]').hasText('Not added yet');
    assert.dom('[data-test-profile-name-input]').doesNotExist();
    assert.dom('[data-test-contact-input]').doesNotExist();
  });

  test('the circle adds your photo, which then shows instead of your initials', async function (assert) {
    // GIVEN Maruf has no photo; the API takes uploads and saves photos
    // WHEN  he adds a photo from the circle on My profile
    // THEN  it is sent as his photo, and the circle shows it
    const log = uploadLog();
    const photo = 'http://storage.test/colivo/view/maruf';
    const sent: unknown[] = [];
    worker.use(
      ...uploadsApi(log),
      http.put('*/api/v1/me/photo', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(meBody('member', { photo_url: photo }));
      }),
    );
    const session = this.owner.lookup('service:session');
    session.me = me('member');
    await render(<template><ProfilePage /></template>);

    await triggerEvent('[data-test-person-photo] input', 'change', {
      files: [pngFile('maruf.png')],
    });

    assert.deepEqual(sent, [{ attachment_id: log.uploaded[0] }]);
    assert.dom('[data-test-view-person-photo] img').hasAttribute('src', photo);
  });

  test('Remove, once confirmed, takes your photo off and shows your initials', async function (assert) {
    // GIVEN Maruf has a photo; the API answers /me with it and removes photos
    // WHEN  he opens his photo, presses Remove and confirms
    // THEN  no photo is sent, and his initials show again
    const sent: unknown[] = [];
    const photo = 'http://storage.test/colivo/view/maruf';
    worker.use(
      http.get('*/api/v1/me', () =>
        HttpResponse.json(meBody('member', { photo_url: photo })),
      ),
      http.put('*/api/v1/me/photo', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(meBody('member', { photo_url: null }));
      }),
    );
    const session = this.owner.lookup('service:session');
    session.me = me('member', { photo_url: photo });
    await render(<template><ProfilePage /></template>);

    await click('[data-test-view-person-photo]');
    await click('[data-test-remove-person-photo]');
    await click('[data-test-confirm]');

    assert.deepEqual(sent, [{ attachment_id: null }]);
    assert.dom('[data-test-view-person-photo]').doesNotExist();
    assert.dom('[data-test-person-photo]').exists();
  });

  test('the line under the name shows their room', async function (assert) {
    // GIVEN Rabbi Hasan, owner, in Room A since 1 Nov 2026
    // WHEN  My profile is shown
    // THEN  the line under his name is "Owner · Room A · member since November 2026"
    const session = this.owner.lookup('service:session');
    session.me = me('owner', {
      joined_on: '2026-11-01',
      room: {
        id: '01a1fd00-0000-7000-8000-0000000000b1',
        name: 'Room A',
        since: '2026-11-01',
        leaves_on: null,
      },
    });

    await render(<template><ProfilePage /></template>);

    assert
      .dom('[data-test-profile-subtitle]')
      .hasText('Owner · Room A · member since November 2026');
  });

  test("shows just the role for an owner who doesn't live in the home", async function (assert) {
    // GIVEN Rabbi Hasan owns Our Flat but doesn't live there (no join date)
    // WHEN  My profile is shown
    // THEN  the line under his name is just "Owner"
    const session = this.owner.lookup('service:session');
    session.me = me('owner', { joined_on: null });

    await render(<template><ProfilePage /></template>);

    assert.dom('[data-test-profile-subtitle]').hasText('Owner');
  });

  test('Edit saves your new name and goes back to your details', async function (assert) {
    // GIVEN Rabbi Hasan on My profile; the API saves names
    // WHEN  he presses Edit, changes his name to "Rabbi H." and presses Save
    // THEN  the new name is sent, and My profile shows it, with no field
    const sent: unknown[] = [];
    worker.use(
      http.patch('*/api/v1/me', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(meBody('owner', { name: 'Rabbi H.' }));
      }),
    );
    this.owner.lookup('service:session').me = me('owner');

    await render(<template><ProfilePage /></template>);
    await click('[data-test-edit-profile]');
    await fillIn('[data-test-profile-name-input]', 'Rabbi H.');
    await click('[data-test-profile-name-save]');

    assert.deepEqual(sent, [{ name: 'Rabbi H.' }]);
    assert.dom('[data-test-profile-name]').hasText('Rabbi H.');
    assert.dom('[data-test-profile-name-input]').doesNotExist();
  });

  test('Cancel goes back to your details and sends nothing', async function (assert) {
    // GIVEN Rabbi Hasan on My profile
    // WHEN  he presses Edit, types "Rabbi H." and presses Cancel
    // THEN  his details show his name as it was, and nothing was sent
    const log = requestLog();
    worker.use(log.handler);
    this.owner.lookup('service:session').me = me('owner');
    await render(<template><ProfilePage /></template>);

    await click('[data-test-edit-profile]');
    await fillIn('[data-test-profile-name-input]', 'Rabbi H.');
    await click('[data-test-profile-name-cancel]');

    assert.dom('[data-test-profile-name-input]').doesNotExist();
    assert.dom('[data-test-profile-name]').hasText('Rabbi Hasan');
    assert.deepEqual(await log.sent(), []);
  });

  test('says why a name was refused', async function (assert) {
    // GIVEN Rabbi Hasan on My profile (gap found after the manual check)
    // WHEN  the API refuses his new name: taken (409), or blank (422)
    // THEN  My profile says why: the message, or under the Name field
    const taken = 'Someone in this home already has that name.';
    const blank = 'Value error, String should have at least 1 character';
    const answers = [
      HttpResponse.json(
        { success: false, message: taken, errors: [taken] },
        { status: 409 },
      ),
      HttpResponse.json(
        {
          success: false,
          message: 'Validation Error',
          errors: [`body.name: ${blank}`],
        },
        { status: 422 },
      ),
    ];
    worker.use(http.patch('*/api/v1/me', () => answers.shift()));
    this.owner.lookup('service:session').me = me('owner');
    await render(<template><ProfilePage /></template>);
    await click('[data-test-edit-profile]');

    await fillIn('[data-test-profile-name-input]', 'Maruf');
    await click('[data-test-profile-name-save]');
    assert.dom('[data-test-profile-name-error]').hasText(taken);

    await fillIn('[data-test-profile-name-input]', ' ');
    await click('[data-test-profile-name-save]');
    assert
      .dom('[data-test-profile-name-field] [data-test-field-error]')
      .hasText(blank);
  });

  test('Save stays off until your name changes, and when it is typed back', async function (assert) {
    // GIVEN Rabbi Hasan on My profile
    // WHEN  he types "Rabbi H.", then his name as it was
    // THEN  Save is off at first, on after the change, and off again
    this.owner.lookup('service:session').me = me('owner');
    await render(<template><ProfilePage /></template>);
    await click('[data-test-edit-profile]');

    assert.dom('[data-test-profile-name-save]').isDisabled();
    await fillIn('[data-test-profile-name-input]', 'Rabbi H.');
    assert.dom('[data-test-profile-name-save]').isEnabled();
    await fillIn('[data-test-profile-name-input]', 'Rabbi Hasan');

    assert.dom('[data-test-profile-name-save]').isDisabled();
  });

  test('Save stays off when only a space is added to your name', async function (assert) {
    // GIVEN Rabbi Hasan on My profile
    // WHEN  he types a space after his name
    // THEN  Save stays off: the name is the same
    this.owner.lookup('service:session').me = me('owner');
    await render(<template><ProfilePage /></template>);
    await click('[data-test-edit-profile]');

    await fillIn('[data-test-profile-name-input]', 'Rabbi Hasan ');

    assert.dom('[data-test-profile-name-save]').isDisabled();
  });
});
