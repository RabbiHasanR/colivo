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

  test('on Edit, two documents picked together are one save', async function (assert) {
    // GIVEN Rahima's edit form
    // WHEN  the owner picks nid.pdf and note.pdf together
    // THEN  both are listed, saved in one request
    const log = uploadLog();
    const cook = structuredClone(rahima);
    let saves = 0;
    worker.use(
      http.post('*/api/v1/contacts/:id/documents', () => {
        saves += 1;
        return undefined;
      }),
      ...uploadsApi(log),
      ...contactFilesApi([cook], log),
    );
    const onSaved = () => {};
    await render(
      <template>
        <ContactForm @contact={{cook}} @onSaved={{onSaved}} />
      </template>,
    );

    await triggerEvent('[data-test-add-document] input', 'change', {
      files: [pdfFile('nid.pdf'), pdfFile('note.pdf')],
    });

    assert.dom('[data-test-document="nid.pdf"]').exists();
    assert.dom('[data-test-document="note.pdf"]').exists();
    assert.strictEqual(saves, 1, 'one save');
  });

  test('on Add, the photo and documents go with the contact, in one request', async function (assert) {
    // GIVEN the API adds contacts and takes uploads
    // WHEN  the owner fills in SpeedNet, adds a photo and "contract.pdf",
    //       then "Add contact"
    // THEN  one request adds SpeedNet with both files
    const log = uploadLog();
    const sent: Array<Record<string, unknown>> = [];
    const added = structuredClone(speedNet);
    worker.use(
      ...uploadsApi(log),
      http.post('*/api/v1/contacts', async ({ request }) => {
        sent.push((await request.json()) as Record<string, unknown>);
        return HttpResponse.json(
          { success: true, message: 'Contact added', data: added },
          { status: 201 },
        );
      }),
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
    assert
      .dom('[data-test-pending-document="contract.pdf"]')
      .includesText('contract.pdf ✓');
    await click('[data-test-contact-submit]');

    const [photo, contract] = log.uploaded;
    assert.strictEqual(sent.length, 1);
    assert.strictEqual(sent[0]?.['name'], 'SpeedNet');
    assert.strictEqual(sent[0]?.['photo_id'], photo);
    assert.deepEqual(sent[0]?.['document_ids'], [contract]);
    assert.strictEqual((saved as Contact | null)?.id, added.id);
  });

  test('a refused file shows why and keeps the form; Remove drops the picked document', async function (assert) {
    // GIVEN "Add a contact" with Rahima and "nid.pdf", which the API says
    //       hasn't arrived
    // WHEN  the owner presses "Add contact", removes nid.pdf, and tries again
    // THEN  the first shows why and keeps her name; the second sends her
    //       with no document
    const refusal = "The file hasn't arrived; upload it again.";
    const sent: unknown[] = [];
    worker.use(
      ...uploadsApi(),
      http.post('*/api/v1/contacts', async ({ request }) => {
        const { document_ids } = (await request.json()) as {
          document_ids?: string[];
        };
        sent.push(document_ids);
        return document_ids
          ? HttpResponse.json(
              { success: false, message: refusal, errors: [refusal] },
              { status: 400 },
            )
          : HttpResponse.json(
              { success: true, message: 'Contact added', data: rahima },
              { status: 201 },
            );
      }),
    );
    let saved = 0;
    const onSaved = () => (saved += 1);
    await render(<template><ContactForm @onSaved={{onSaved}} /></template>);
    await fillIn('[data-test-contact-name]', 'Rahima Begum');
    await fillIn('[data-test-contact-started-on]', '2026-10-01');
    await triggerEvent('[data-test-add-document] input', 'change', {
      files: [pdfFile('nid.pdf')],
    });

    await click('[data-test-contact-submit]');
    assert.dom('[data-test-contact-error]').hasText(refusal);
    assert.dom('[data-test-contact-name]').hasValue('Rahima Begum');
    assert.strictEqual(saved, 0, 'not added');
    await click('[data-test-remove-pending="nid.pdf"]');
    assert.dom('[data-test-pending-document]').doesNotExist();
    await click('[data-test-contact-submit]');

    assert.strictEqual(sent[1], undefined, 'no document');
    assert.strictEqual(saved, 1);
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
