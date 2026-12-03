import { module, test } from 'qunit';
import { click, currentURL, fillIn, visit } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  member,
  membersApi,
  owner,
  publicMembersApi,
} from 'colivo-web/tests/helpers/members';

module('Acceptance | members', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('owner adds a member', async function (assert) {
    // GIVEN the owner of "Our Flat" is logged in; only they are a member
    // WHEN  they open Members, press "+ Add a member" and Cancel, then press it
    //       again and add Maruf by phone, joining 21 Nov 2026
    // THEN  the form is there only once the button is pressed, and goes after
    //       Cancel and after the save; Maruf shows in the members list
    worker.use(loggedInAs('owner'), ...membersApi());

    await visit('/members');
    assert.dom('[data-test-add-member-form]').doesNotExist();
    await click('[data-test-add-member]');
    assert.dom('[data-test-add-member-form]').exists();
    await click('[data-test-form-cancel]');
    assert.dom('[data-test-add-member-form]').doesNotExist();
    await click('[data-test-add-member]');
    await fillIn('[data-test-add-member-name]', 'Maruf');
    await fillIn('[data-test-add-member-contact]', '01812 345678');
    await fillIn('[data-test-add-member-joined-on]', '2026-11-21');
    await click('[data-test-add-member-submit]');

    assert.dom('[data-test-member-row]').exists({ count: 2 });
    assert.dom('[data-test-member-row="Maruf"]').exists();
    assert.dom('[data-test-add-member-form]').doesNotExist();
  });

  test('adding someone already in this home shows "Already a member of this home"', async function (assert) {
    // GIVEN the owner of "Our Flat" is logged in, and Maruf is already a member
    // WHEN  they add Maruf's phone again
    // THEN  the form says he's already a member, and the list doesn't change
    const refusal = 'Already a member of this home.';
    worker.use(
      loggedInAs('owner'),
      http.post('*/api/v1/members', () =>
        HttpResponse.json(
          { success: false, message: refusal, errors: [refusal] },
          { status: 409 },
        ),
      ),
      ...membersApi([owner, member({ name: 'Maruf' })]),
    );

    await visit('/members');
    await click('[data-test-add-member]');
    await fillIn('[data-test-add-member-name]', 'Maruf');
    await fillIn('[data-test-add-member-contact]', '01812 345678');
    await fillIn('[data-test-add-member-joined-on]', '2026-11-21');
    await click('[data-test-add-member-submit]');

    assert.dom('[data-test-add-member-error]').hasText(refusal);
    assert.dom('[data-test-member-row]').exists({ count: 2 });
  });

  test('Edit in the table opens the form on their page; Cancel sends nothing', async function (assert) {
    // GIVEN the owner and Maruf; the API would save any change
    // WHEN  the owner presses Edit on Maruf, changes his name, then Cancel
    // THEN  his page opened with the form, showing his details; after Cancel
    //       his details are shown as they were, and nothing was sent
    let sent = 0;
    worker.use(
      loggedInAs('owner'),
      ...membersApi([owner, member()]),
      http.patch('*/api/v1/members/:id', () => {
        sent += 1;
        return HttpResponse.json({ success: true, message: 'Changed' });
      }),
    );

    await visit('/members');
    await click('[data-test-edit-member="Maruf"]');
    assert.strictEqual(currentURL(), `/members/${member().id}/edit`);
    assert.dom('[data-test-edit-member-name]').hasValue('Maruf');
    await fillIn('[data-test-edit-member-name]', 'Maruf Hossain');
    await click('[data-test-edit-member-cancel]');

    assert.strictEqual(currentURL(), `/members/${member().id}`);
    assert.dom('[data-test-edit-member-form]').doesNotExist();
    assert.dom('main h1').hasText('Maruf');
    assert.strictEqual(sent, 0);
  });

  test('editing another member starts from their details', async function (assert) {
    // GIVEN the owner, Maruf and Hijam
    // WHEN  the owner edits Maruf, types a new name, goes back to Members and
    //       presses Edit on Hijam
    // THEN  the form shows Hijam's name, not what was typed for Maruf
    const hijam = member({
      id: '01a1fd00-0000-7000-8000-000000000011',
      name: 'Hijam Shusil',
      phone: '+8801912345678',
    });
    worker.use(loggedInAs('owner'), ...membersApi([owner, member(), hijam]));

    await visit('/members');
    await click('[data-test-edit-member="Maruf"]');
    await fillIn('[data-test-edit-member-name]', 'Maruf Hossain');
    await click('[data-test-back-to-members]');
    await click('[data-test-edit-member="Hijam Shusil"]');

    assert.dom('main h1').hasText('Hijam Shusil');
    assert.dom('[data-test-edit-member-name]').hasValue('Hijam Shusil');
  });

  test('a manager who lost the role stays on Members, now read-only', async function (assert) {
    // GIVEN Hijam is a manager on Members; meanwhile the owner makes him a member
    // WHEN  he tries to add a member and the API answers 403
    // THEN  he is still on Members, which now only lists the members
    const NOT_ALLOWED = 'Only the owner or a manager can do this.';
    worker.use(loggedInAs('manager'), ...membersApi());
    await visit('/members');
    worker.use(
      loggedInAs('member'),
      publicMembersApi(),
      http.post('*/api/v1/members', () =>
        HttpResponse.json(
          { success: false, message: NOT_ALLOWED, errors: [NOT_ALLOWED] },
          { status: 403 },
        ),
      ),
    );

    await click('[data-test-add-member]');
    await fillIn('[data-test-add-member-name]', 'Maruf');
    await fillIn('[data-test-add-member-contact]', '01812 345678');
    await fillIn('[data-test-add-member-joined-on]', '2026-11-21');
    await click('[data-test-add-member-submit]');

    assert.strictEqual(currentURL(), '/members');
    assert.dom('[data-test-member-row="Maruf"]').exists();
    assert.dom('main form, main button').doesNotExist();
  });

  test("after changing a member's phone, the form stays open on the new phone", async function (assert) {
    // GIVEN the owner of "Our Flat" and Maruf, who logs in with 01812 345678
    // WHEN  the owner changes Maruf's phone on his page, with the code
    // THEN  the form is still open on Maruf and shows the new phone
    worker.use(loggedInAs('owner'), ...membersApi([owner, member()]));

    await visit('/members');
    await click('[data-test-edit-member="Maruf"]');
    await fillIn('[data-test-contact-input="phone"]', '+8801912345678');
    await click('[data-test-contact-send-code="phone"]');
    await fillIn(
      '[data-test-contact-row="phone"] [data-test-code-field]',
      '123456',
    );
    await click('[data-test-contact-save="phone"]');

    assert.dom('main h1').hasText('Maruf');
    assert.dom('[data-test-contact-input="phone"]').hasValue('+8801912345678');
  });

  test('owner adds an email to a member with a code', async function (assert) {
    // GIVEN the owner of "Our Flat" and Maruf, who logs in with a phone
    // WHEN  the owner opens Edit on Maruf, types his email, sends a code,
    //       types it and saves
    // THEN  the form shows Maruf's phone and his new email
    worker.use(loggedInAs('owner'), ...membersApi([owner, member()]));

    await visit('/members');
    await click('[data-test-edit-member="Maruf"]');
    await fillIn('[data-test-contact-input="email"]', 'maruf@example.com');
    await click('[data-test-contact-send-code="email"]');
    await fillIn(
      '[data-test-contact-row="email"] [data-test-code-field]',
      '123456',
    );
    await click('[data-test-contact-save="email"]');

    assert.dom('main h1').hasText('Maruf');
    assert.dom('[data-test-contact-input="phone"]').hasValue('+8801812345678');
    assert
      .dom('[data-test-contact-input="email"]')
      .hasValue('maruf@example.com');
  });
});
