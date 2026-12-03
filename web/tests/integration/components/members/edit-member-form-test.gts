import { module, test } from 'qunit';
import { click, fillIn, render } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import { member, owner, type Member } from 'colivo-web/tests/helpers/members';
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

  /** Maruf's form, with what it sends; the API saves everything. */
  async function formFor(maruf: Member) {
    const sent: unknown[] = [];
    worker.use(
      http.patch('*/api/v1/members/:id', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json({
          success: true,
          message: 'Member changed',
          data: maruf,
        });
      }),
    );
    const onSaved = () => {};
    await render(
      <template>
        <EditMemberForm @member={{maruf}} @onSaved={{onSaved}} />
      </template>,
    );
    return sent;
  }

  test('an emptied email is removed; with both emptied it says so and sends nothing', async function (assert) {
    // GIVEN Maruf, with a phone and an email
    // WHEN  the owner empties both and the name and saves; then types the
    //       name and phone again and saves
    // THEN  each missing one is said under its field, and nothing is sent;
    //       then only the email is sent, as removed
    const sent = await formFor(member({ email: 'maruf@example.com' }));

    await fillIn('[data-test-edit-member-name]', ' ');
    await fillIn('[data-test-edit-member-phone]', '');
    await fillIn('[data-test-edit-member-email]', '');
    await click('[data-test-edit-member-submit]');
    assert
      .dom('[data-test-field="name"] [data-test-field-error]')
      .hasText('Name is required.');
    assert
      .dom('[data-test-field="phone"] [data-test-field-error]')
      .hasText('They need a phone or an email to log in.');
    assert.deepEqual(sent, []);

    await fillIn('[data-test-edit-member-name]', 'Maruf');
    await fillIn('[data-test-edit-member-phone]', '+880 1812-345678');
    await click('[data-test-edit-member-submit]');
    assert.deepEqual(sent, [{ email: null }]);
  });

  test('shows why a phone was refused, and keeps what was typed', async function (assert) {
    // GIVEN someone else logs in with 01912 345678: the API answers 409
    // WHEN  the owner saves it as Maruf's phone
    // THEN  the form says so, with the phone still typed
    const taken = 'Someone else logs in with that phone or email.';
    await formFor(member());
    worker.use(
      http.patch('*/api/v1/members/:id', () =>
        HttpResponse.json(
          { success: false, message: taken, errors: [taken] },
          { status: 409 },
        ),
      ),
    );

    await fillIn('[data-test-edit-member-phone]', '01912 345678');
    await click('[data-test-edit-member-submit]');

    assert.dom('[data-test-edit-member-error]').hasText(taken);
    assert.dom('[data-test-edit-member-phone]').hasValue('01912 345678');
  });

  test("a phone and email that can't be changed here are text, with why", async function (assert) {
    // GIVEN Maruf, also in another home; Karim, a past member; and Rabbi, the
    //       owner, himself
    // WHEN  Rabbi opens each one's form
    // THEN  the phone is text, with who can change it and where
    this.owner.lookup('service:session').me = me('owner');
    const locked = { contact_editable: false };
    const cases = [
      [member(locked), 'Only they can change their log-in, from My profile.'],
      [
        member({ ...locked, status: 'inactive' }),
        'Reactivate them to change their log-in.',
      ],
      [{ ...owner, ...locked }, 'Change yours on My profile.'],
    ] as const;

    for (const [who, note] of cases) {
      await formFor(who);
      assert.dom('[data-test-fact="Phone"]').hasText(who.phone!);
      assert.dom('[data-test-contact-note]').hasText(note);
      assert.dom('[data-test-edit-member-phone]').doesNotExist();
      assert.dom('[data-test-edit-member-email]').doesNotExist();
    }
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
