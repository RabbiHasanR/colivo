import { module, test } from 'qunit';
import {
  click,
  fillIn,
  render,
  select,
  triggerEvent,
} from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  rahima,
  speedNet,
  type Contact,
} from 'colivo-web/tests/helpers/contacts';
import {
  contactFilesApi,
  pdfFile,
  pngFile,
  uploadLog,
  uploadsApi,
  viewUrl,
} from 'colivo-web/tests/helpers/files';
import ContactForm from 'colivo-web/components/contacts/contact-form';

module('Integration | Component | contacts/contact-form', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('"Add a contact" sends the kind, name, start, account ID, note, phones and emails', async function (assert) {
    // GIVEN the API adds contacts
    // WHEN  the owner fills in SpeedNet: internet, since 1 Jan 2025, customer
    //       ID SN-20417, a note, a support phone and an email, and adds it
    // THEN  all of it is sent, and the page is told which contact was added
    const sent: unknown[] = [];
    worker.use(
      http.post('*/api/v1/contacts', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(
          { success: true, message: 'Contact added', data: speedNet },
          { status: 201 },
        );
      }),
    );
    let saved: Contact | null = null;
    const onSaved = (contact: Contact) => (saved = contact);
    await render(<template><ContactForm @onSaved={{onSaved}} /></template>);

    await select('[data-test-contact-kind]', 'internet');
    await fillIn('[data-test-contact-name]', 'SpeedNet');
    await fillIn('[data-test-contact-started-on]', '2025-01-01');
    await fillIn('[data-test-contact-account]', 'SN-20417');
    await fillIn('[data-test-contact-note]', '40 Mbps');
    await fillIn('[data-test-method-value="phone-0"]', '09612-000111');
    await fillIn('[data-test-method-label="phone-0"]', 'Support');
    await click('[data-test-add-email]');
    await fillIn(
      '[data-test-method-value="email-0"]',
      'support@speednet.example',
    );
    await click('[data-test-contact-submit]');

    assert.deepEqual(sent, [
      {
        kind: 'internet',
        name: 'SpeedNet',
        started_on: '2025-01-01',
        account_ref: 'SN-20417',
        note: '40 Mbps',
        methods: [
          {
            kind: 'phone',
            value: '09612-000111',
            label: 'Support',
            is_primary: true,
          },
          {
            kind: 'email',
            value: 'support@speednet.example',
            label: null,
            is_primary: true,
          },
        ],
      },
    ]);
    assert.strictEqual((saved as Contact | null)?.name, 'SpeedNet');
  });

  test("shows a phone's 422 message under the phones and emails", async function (assert) {
    // GIVEN the API refuses a phone that isn't one (422)
    // WHEN  the owner adds a contact with the phone "12"
    // THEN  the form shows the API's message under the phones and emails
    const notValid = 'Value error, Enter a phone number or an email.';
    worker.use(
      http.post('*/api/v1/contacts', () =>
        HttpResponse.json(
          {
            success: false,
            message: 'Validation Error',
            errors: [`body.methods.0: ${notValid}`],
          },
          { status: 422 },
        ),
      ),
    );
    const onSaved = () => {};
    await render(<template><ContactForm @onSaved={{onSaved}} /></template>);

    await fillIn('[data-test-contact-name]', 'Rahima Begum');
    await fillIn('[data-test-contact-started-on]', '2026-10-01');
    await fillIn('[data-test-method-value="phone-0"]', '12');
    await click('[data-test-contact-submit]');

    assert.dom('[data-test-methods-error]').hasText(notValid);
  });

  test('on Edit, a photo and a document are added at once', async function (assert) {
    // GIVEN Rahima's edit form; the API takes uploads and contact files
    // WHEN  the owner adds her photo, then "note.pdf"
    // THEN  both are on her at once: the photo shows, the document is listed
    const log = uploadLog();
    const cook = structuredClone(rahima);
    worker.use(...uploadsApi(log), ...contactFilesApi([cook], log));
    const onSaved = () => {};
    await render(
      <template>
        <ContactForm @contact={{cook}} @onSaved={{onSaved}} />
      </template>,
    );

    await triggerEvent('[data-test-contact-photo] input', 'change', {
      files: [pngFile('rahima.png')],
    });
    await triggerEvent('[data-test-add-document] input', 'change', {
      files: [pdfFile('note.pdf', 2048)],
    });

    assert
      .dom('[data-test-contact-photo] img')
      .hasAttribute('src', viewUrl(log.uploaded[0]!));
    assert
      .dom('[data-test-document="note.pdf"]')
      .hasText('note.pdf · PDF · 2 KB');
  });

  test('on Add, the photo and documents are added right after the contact is saved', async function (assert) {
    // GIVEN the API adds contacts and takes uploads and contact files
    // WHEN  the owner fills in SpeedNet, adds a photo and "contract.pdf",
    //       then "Add contact"
    // THEN  the contact is added, then its photo and document go to it
    const log = uploadLog();
    const sent: string[] = [];
    const added = structuredClone(speedNet);
    worker.use(
      ...uploadsApi(log),
      http.post('*/api/v1/contacts', () => {
        sent.push('add');
        return HttpResponse.json(
          { success: true, message: 'Contact added', data: added },
          { status: 201 },
        );
      }),
      http.put('*/api/v1/contacts/:id/photo', async ({ params, request }) => {
        const body = (await request.json()) as { attachment_id: string };
        sent.push(`photo ${String(params['id'])} ${body.attachment_id}`);
        return HttpResponse.json({ success: true, message: 'ok', data: added });
      }),
      http.post(
        '*/api/v1/contacts/:id/documents',
        async ({ params, request }) => {
          const body = (await request.json()) as { attachment_id: string };
          sent.push(`document ${String(params['id'])} ${body.attachment_id}`);
          return HttpResponse.json(
            { success: true, message: 'ok', data: added },
            { status: 201 },
          );
        },
      ),
    );
    let saved: Contact | null = null;
    const onSaved = (contact: Contact) => (saved = contact);
    await render(<template><ContactForm @onSaved={{onSaved}} /></template>);

    await fillIn('[data-test-contact-name]', 'SpeedNet');
    await select('[data-test-contact-kind]', 'internet');
    await fillIn('[data-test-contact-started-on]', '2025-01-01');
    await triggerEvent('[data-test-contact-photo] input', 'change', {
      files: [pngFile('speednet.png')],
    });
    await triggerEvent('[data-test-add-document] input', 'change', {
      files: [pdfFile('contract.pdf')],
    });
    assert.dom('[data-test-pending-document]').hasText('contract.pdf ✓');
    await click('[data-test-contact-submit]');

    const [photo, contract] = log.uploaded;
    assert.deepEqual(sent, [
      'add',
      `photo ${added.id} ${photo}`,
      `document ${added.id} ${contract}`,
    ]);
    assert.strictEqual((saved as Contact | null)?.id, added.id);
  });

  test('on Edit, Save stays off until a field changes', async function (assert) {
    // GIVEN Rahima's edit form
    // WHEN  it opens, then her note changes
    // THEN  Save is off at first, and on after the change
    const contact = rahima;
    const onSaved = () => {};
    await render(
      <template>
        <ContactForm @contact={{contact}} @onSaved={{onSaved}} />
      </template>,
    );

    assert.dom('[data-test-contact-submit]').isDisabled();
    await fillIn('[data-test-contact-note]', 'Comes at 10 am');

    assert.dom('[data-test-contact-submit]').isEnabled();
  });

  test('Add with no name or start date shows what is missing and sends nothing', async function (assert) {
    // GIVEN an empty "Add a contact" form
    // WHEN  the owner presses "Add contact"
    // THEN  the name and start date say they are required; nothing sent
    let sent = 0;
    worker.use(
      http.all('*/api/v1/contacts', () => {
        sent += 1;
        return HttpResponse.json({ success: true, message: 'ok', data: {} });
      }),
    );
    const onSaved = () => {};
    await render(<template><ContactForm @onSaved={{onSaved}} /></template>);

    await click('[data-test-contact-submit]');

    assert.dom('[data-test-field="name"]').includesText('Name is required.');
    assert
      .dom('[data-test-field="started_on"]')
      .includesText('Start date is required.');
    assert.strictEqual(sent, 0, 'nothing sent');
  });
});
