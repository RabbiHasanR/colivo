import { module, test } from 'qunit';
import {
  click,
  fillIn,
  find,
  render,
  select,
  triggerEvent,
} from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { member, type Member } from 'colivo-web/tests/helpers/members';
import { me, type Role } from 'colivo-web/tests/helpers/accounts';
import { roomA, roomB, roomsBody } from 'colivo-web/tests/helpers/rooms';
import { pngFile, uploadLog, uploadsApi } from 'colivo-web/tests/helpers/files';
import AddMemberForm from 'colivo-web/components/members/add-member-form';

/** Fill in Maruf: 01812 345678, joining 21 Nov 2026. */
async function fillInMaruf(): Promise<void> {
  await fillIn('[data-test-add-member-name]', 'Maruf');
  await fillIn('[data-test-add-member-contact]', '01812 345678');
  await fillIn('[data-test-add-member-joined-on]', '2026-11-21');
}

module('Integration | Component | members/add-member-form', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('sends the new member, then tells the page', async function (assert) {
    // GIVEN the API adds members
    // WHEN  the owner fills in Maruf and presses "Add member"
    // THEN  his name, phone, join date and role (member) are sent, and the
    //       page is told who was added
    const sent: unknown[] = [];
    worker.use(
      http.post('*/api/v1/members', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(
          { success: true, message: 'Member added', data: member() },
          { status: 201 },
        );
      }),
    );
    let added: Member | null = null;
    const onAdded = (newMember: Member) => (added = newMember);
    await render(<template><AddMemberForm @onAdded={{onAdded}} /></template>);

    await fillInMaruf();
    await click('[data-test-add-member-submit]');

    assert.deepEqual(sent, [
      {
        name: 'Maruf',
        contact: '01812 345678',
        joined_on: '2026-11-21',
        role: 'member',
      },
    ]);
    assert.strictEqual((added as Member | null)?.name, 'Maruf');
  });

  test('after adding, the form is empty for the next member', async function (assert) {
    // GIVEN the API adds members
    // WHEN  the owner fills in Maruf with an ID number and presses "Add member"
    // THEN  name, phone, join date and ID number are empty again
    worker.use(
      http.post('*/api/v1/members', () =>
        HttpResponse.json(
          { success: true, message: 'Member added', data: member() },
          { status: 201 },
        ),
      ),
    );
    const onAdded = () => {};
    await render(<template><AddMemberForm @onAdded={{onAdded}} /></template>);
    await fillInMaruf();
    await fillIn('[data-test-id-number]', '1990123456789');

    await click('[data-test-add-member-submit]');

    assert.dom('[data-test-add-member-name]').hasValue('');
    assert.dom('[data-test-add-member-contact]').hasValue('');
    assert.dom('[data-test-add-member-joined-on]').hasValue('');
    assert.dom('[data-test-id-number]').hasValue('');
  });

  test("sends the member's ID document: type, number, front and back", async function (assert) {
    // GIVEN the API adds members and takes uploads
    // WHEN  the owner fills in Maruf, chooses NID, number 1234567890, and
    //       uploads its front and back
    // THEN  the new member is sent with that ID document
    const log = uploadLog();
    const sent: unknown[] = [];
    worker.use(
      ...uploadsApi(log),
      http.post('*/api/v1/members', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(
          { success: true, message: 'Member added', data: member() },
          { status: 201 },
        );
      }),
    );
    const onAdded = () => {};
    await render(<template><AddMemberForm @onAdded={{onAdded}} /></template>);

    await fillInMaruf();
    await select('[data-test-id-type]', 'nid');
    await fillIn('[data-test-id-number]', '1234567890');
    await triggerEvent('[data-test-id-front] input', 'change', {
      files: [pngFile('front.png')],
    });
    await triggerEvent('[data-test-id-back] input', 'change', {
      files: [pngFile('back.png')],
    });
    await click('[data-test-add-member-submit]');

    const [front, back] = log.uploaded;
    assert.deepEqual((sent[0] as { id_document: unknown }).id_document, {
      doc_type: 'nid',
      number: '1234567890',
      front_id: front,
      back_id: back,
    });
  });

  test("shows the API's words under the ID number", async function (assert) {
    // GIVEN the API refuses an ID document with no number (422)
    // WHEN  the owner adds Maruf with an NID front and no number
    // THEN  the API's words show under ID number
    worker.use(
      ...uploadsApi(),
      http.post('*/api/v1/members', () =>
        HttpResponse.json(
          {
            success: false,
            message: 'Invalid input',
            errors: [
              'body.id_document.number: String should have at least 1 character',
            ],
          },
          { status: 422 },
        ),
      ),
    );
    const onAdded = () => {};
    await render(<template><AddMemberForm @onAdded={{onAdded}} /></template>);

    await fillInMaruf();
    await triggerEvent('[data-test-id-front] input', 'change', {
      files: [pngFile('front.png')],
    });
    await click('[data-test-add-member-submit]');

    assert
      .dom('[data-test-field="id_number"]')
      .includesText('String should have at least 1 character');
  });

  test('offers the Manager role to the owner only', async function (assert) {
    // GIVEN the owner, and then a manager, is logged in
    // WHEN  the add-member form is rendered for each
    // THEN  the owner can choose "Manager"; a manager can't (FR-64)
    const session = this.owner.lookup('service:session');
    const onAdded = () => {};
    const managerChoice = '[data-test-add-member-role] option[value="manager"]';
    const offered: Array<[Role, boolean]> = [];

    for (const role of ['owner', 'manager'] as const) {
      session.me = me(role);
      await render(<template><AddMemberForm @onAdded={{onAdded}} /></template>);
      offered.push([role, find(managerChoice) !== null]);
    }

    assert.deepEqual(offered, [
      ['owner', true],
      ['manager', false],
    ]);
  });

  test('shows why the API refused the member', async function (assert) {
    // GIVEN Maruf is already an active member of this home
    // WHEN  the owner tries to add him again
    // THEN  the form shows the API's 409 message, and the page isn't told
    const refusal = 'Already a member of this home.';
    worker.use(
      http.post('*/api/v1/members', () =>
        HttpResponse.json(
          { success: false, message: refusal, errors: [refusal] },
          { status: 409 },
        ),
      ),
    );
    let added = false;
    const onAdded = () => (added = true);
    await render(<template><AddMemberForm @onAdded={{onAdded}} /></template>);

    await fillInMaruf();
    await click('[data-test-add-member-submit]');

    assert.dom('[data-test-add-member-error]').hasText(refusal);
    assert.false(added);
  });

  test('shows 422 messages under their fields', async function (assert) {
    // GIVEN the API refuses the name and the contact
    // WHEN  the owner tries to add the member
    // THEN  each message shows under its own field
    worker.use(
      http.post('*/api/v1/members', () =>
        HttpResponse.json(
          {
            success: false,
            message: 'Validation Error',
            errors: [
              'body.name: String should have at least 1 character',
              'body.contact: Value error, Enter a phone number or an email.',
            ],
          },
          { status: 422 },
        ),
      ),
    );
    const onAdded = () => {};
    await render(<template><AddMemberForm @onAdded={{onAdded}} /></template>);

    await fillInMaruf();
    await click('[data-test-add-member-submit]');

    assert
      .dom('[data-test-field="name"] [data-test-field-error]')
      .hasText('String should have at least 1 character');
    assert
      .dom('[data-test-field="contact"] [data-test-field-error]')
      .hasText('Value error, Enter a phone number or an email.');
  });

  test('sends the chosen room; a full room says "(full)" and can\'t be chosen', async function (assert) {
    // GIVEN Room A (1 bed, empty) and Room B (2 beds, Hijam and Maruf in it)
    // WHEN  the owner fills in Maruf, chooses Room A and presses "Add member"
    // THEN  Room A's id is sent; Room B is offered as "Room B (full)", disabled
    const sent: Array<Record<string, unknown>> = [];
    worker.use(
      http.post('*/api/v1/members', async ({ request }) => {
        sent.push((await request.json()) as Record<string, unknown>);
        return HttpResponse.json(
          { success: true, message: 'Member added', data: member() },
          { status: 201 },
        );
      }),
    );
    const rooms = roomsBody([roomA, roomB]);
    const onAdded = () => {};
    await render(
      <template>
        <AddMemberForm @rooms={{rooms}} @onAdded={{onAdded}} />
      </template>,
    );

    await fillInMaruf();
    await select('[data-test-add-member-room]', roomA.id);
    await click('[data-test-add-member-submit]');

    assert.strictEqual(sent[0]?.['room_id'], roomA.id);
    assert
      .dom(`[data-test-add-member-room] option[value="${roomB.id}"]`)
      .hasText('Room B (full)')
      .isDisabled();
  });

  test('Add with no name or phone shows what is missing and sends nothing', async function (assert) {
    // GIVEN an empty "Add member" form
    // WHEN  the owner presses "Add member"
    // THEN  the name and phone or email say they are required; nothing sent
    let sent = 0;
    worker.use(
      http.all('*/api/v1/members', () => {
        sent += 1;
        return HttpResponse.json({ success: true, message: 'ok', data: {} });
      }),
    );
    const onAdded = () => {};
    await render(<template><AddMemberForm @onAdded={{onAdded}} /></template>);

    await click('[data-test-add-member-submit]');

    assert.dom('[data-test-field="name"]').includesText('Name is required.');
    assert
      .dom('[data-test-field="contact"]')
      .includesText('Phone or email is required.');
    assert.strictEqual(sent, 0, 'nothing sent');
  });
});
