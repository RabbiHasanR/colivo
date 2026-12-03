import { module, test } from 'qunit';
import { click, fillIn, render } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  asPublic,
  contactsApi,
  rahima,
  salma,
  speedNet,
} from 'colivo-web/tests/helpers/contacts';
import { uploadsApi, viewUrl } from 'colivo-web/tests/helpers/files';
import ContactsPage from 'colivo-web/components/contacts/contacts-page';

module('Integration | Component | contacts/contacts-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('Edit shows "Edit Rahima Begum" with her values and saves the changes', async function (assert) {
    // GIVEN Rahima Begum, the cook, and SpeedNet, read through the app: the
    //       page shows the cached list
    // WHEN  the owner presses Edit on Rahima, changes her note and saves
    // THEN  the form showed her values, the change was sent, and the list
    //       shows her new note
    const sent: unknown[] = [];
    worker.use(
      http.patch('*/api/v1/contacts/:id', async ({ request }) => {
        sent.push(await request.clone().json());
        return undefined;
      }),
      ...contactsApi([rahima, speedNet]),
    );
    const current = await this.owner.lookup('service:contacts').list();
    await render(
      <template>
        <ContactsPage @current={{current}} @canChange={{true}} />
      </template>,
    );

    await click('[data-test-edit-contact="Rahima Begum"]');
    assert.dom('[data-test-contact-form-title]').hasText('Edit Rahima Begum');
    assert.dom('[data-test-contact-name]').hasValue('Rahima Begum');
    assert.dom('[data-test-method-value="phone-0"]').hasValue('01911-223344');
    await fillIn('[data-test-contact-note]', 'Comes at 10 am');
    await click('[data-test-contact-submit]');

    assert.deepEqual(sent, [{ note: 'Comes at 10 am' }], 'only what changed');
    assert
      .dom('[data-test-contact-row="Rahima Begum"]')
      .includesText('Comes at 10 am');
  });

  test('Mark as left asks for the date, then the contact shows under Past', async function (assert) {
    // GIVEN Rahima Begum, the cook, and SpeedNet
    // WHEN  the owner marks Rahima as left on 20 Nov 2026
    // THEN  a dialog asked for the date; Rahima moves to Past, "1 Oct – 20 Nov 2026"
    worker.use(...contactsApi([rahima, speedNet]));
    const current = [rahima, speedNet];
    await render(
      <template>
        <ContactsPage @current={{current}} @canChange={{true}} />
      </template>,
    );

    await click('[data-test-end-contact="Rahima Begum"]');
    assert
      .dom('[data-test-end-contact-dialog]')
      .hasAttribute('aria-label', 'Mark Rahima Begum as left?');
    await fillIn('[data-test-end-contact-on]', '2026-11-20');
    await click('[data-test-end-contact-confirm]');
    await click('[data-test-contacts-tab="past"]');

    assert
      .dom(
        '[data-test-contacts-current] [data-test-contact-row="Rahima Begum"]',
      )
      .doesNotExist();
    assert
      .dom('[data-test-contacts-past] [data-test-contact-row="Rahima Begum"]')
      .includesText('1 Oct – 20 Nov 2026');
  });

  test("a member's Contacts page is read-only: no Past, no buttons", async function (assert) {
    // GIVEN the names, kinds and phones of Rahima and SpeedNet, as a member gets them
    // WHEN  Contacts is rendered for a member
    // THEN  both show with their phones, and there is no Past list, no Edit,
    //       no Mark as left and no Add a contact
    const current = [asPublic(rahima), asPublic(speedNet)];
    await render(
      <template>
        <ContactsPage @current={{current}} @canChange={{false}} />
      </template>,
    );

    assert.dom('[data-test-contact-row]').exists({ count: 2 });
    assert
      .dom('[data-test-contact-row="SpeedNet"]')
      .includesText('09612-000111');
    assert.dom('[data-test-contacts-past]').doesNotExist();
    assert.dom('[data-test-contacts-tab]').doesNotExist();
    assert.dom('[data-test-edit-contact]').doesNotExist();
    assert.dom('[data-test-end-contact]').doesNotExist();
    assert.dom('[data-test-add-contact]').doesNotExist();
  });

  test('shows the bills paid to each contact', async function (assert) {
    // GIVEN Rahima, to whom Cook is paid, and SpeedNet, paid nothing
    // WHEN  Contacts is rendered for the owner
    // THEN  Rahima's "Bills paid to them" says Cook; SpeedNet's is empty
    const current = [{ ...rahima, bills: ['Cook'] }, speedNet];
    await render(
      <template>
        <ContactsPage @current={{current}} @canChange={{true}} />
      </template>,
    );

    assert
      .dom('[data-test-contact-row="Rahima Begum"] [data-test-contact-bills]')
      .hasText('Cook');
    assert
      .dom('[data-test-contact-row="SpeedNet"] [data-test-contact-bills]')
      .hasText('—');
  });

  test("shows each contact's documents by name; View opens one through its link", async function (assert) {
    // GIVEN Rahima with two documents, nid.png and note.pdf
    // WHEN  the owner opens Contacts and presses note.pdf
    // THEN  both names show, and note.pdf opens in a new tab through its link
    worker.use(...uploadsApi());
    const tab = { location: { href: '' } };
    const opened: unknown[] = [];
    const realOpen = window.open.bind(window);
    window.open = ((...args: unknown[]) => {
      opened.push(args);
      return tab;
    }) as typeof window.open;
    const document = (id: string, filename: string, type: string) => ({
      id,
      filename,
      content_type: type,
      size_bytes: 2048,
    });
    const current = [
      {
        ...rahima,
        documents: [
          document('nid', 'nid.png', 'image/png'),
          document('note', 'note.pdf', 'application/pdf'),
        ],
      },
    ];
    await render(
      <template>
        <ContactsPage @current={{current}} @canChange={{true}} />
      </template>,
    );

    try {
      assert
        .dom(
          '[data-test-contact-row="Rahima Begum"] [data-test-contact-documents]',
        )
        .hasText('nid.png · note.pdf');
      await click('[data-test-view-document="note.pdf"]');
    } finally {
      window.open = realOpen;
    }

    assert.strictEqual(opened.length, 1);
    assert.strictEqual(tab.location.href, viewUrl('note'));
  });

  test('starts with "+ Add a contact"; it opens the form, and Cancel closes it', async function (assert) {
    // GIVEN Rahima Begum, the cook
    // WHEN  the owner opens Contacts, presses "+ Add a contact", then Cancel
    // THEN  no form shows at first; the button opens "Add a contact"; Cancel
    //       closes it and the button is back
    const current = [rahima];
    await render(
      <template>
        <ContactsPage @current={{current}} @canChange={{true}} />
      </template>,
    );

    assert.dom('[data-test-contact-form]').doesNotExist();
    await click('[data-test-add-contact]');
    assert.dom('[data-test-contact-form-title]').hasText('Add a contact');
    await click('[data-test-form-cancel]');

    assert.dom('[data-test-contact-form]').doesNotExist();
    assert.dom('[data-test-add-contact]').exists();
  });

  test('Current shows first; Past loads only when its tab is opened', async function (assert) {
    // GIVEN Rahima and SpeedNet now, and Salma who left
    // WHEN  the owner opens Contacts, then the Past tab
    // THEN  Current shows with no past request; opening Past asks once and
    //       lists Salma
    let pastRequests = 0;
    worker.use(
      http.get('*/api/v1/contacts', ({ request }) => {
        if (new URL(request.url).searchParams.get('status') === 'past') {
          pastRequests += 1;
        }
        return undefined;
      }),
      ...contactsApi([rahima, speedNet, salma]),
    );
    const current = [rahima, speedNet];
    await render(
      <template>
        <ContactsPage @current={{current}} @canChange={{true}} />
      </template>,
    );

    assert.dom('[data-test-contacts-current]').exists();
    assert.dom('[data-test-contacts-past]').doesNotExist();
    assert.strictEqual(pastRequests, 0, 'no past request yet');
    await click('[data-test-contacts-tab="past"]');

    assert.strictEqual(pastRequests, 1, 'one past request');
    assert
      .dom('[data-test-contacts-past] [data-test-contact-row="Salma Khatun"]')
      .exists();
    assert.dom('[data-test-contacts-current]').doesNotExist();
  });

  test('Working again: a refusal shows in the dialog, and Cancel changes nothing', async function (assert) {
    // GIVEN Salma under Past; someone else already brought her back (400)
    // WHEN  the owner presses Working again, confirms, then Cancel
    // THEN  the dialog says "They haven't left."; after Cancel it is gone
    //       and Salma is still under Past
    const refusal = "They haven't left.";
    worker.use(
      http.post('*/api/v1/contacts/:id/reactivate', () =>
        HttpResponse.json(
          { success: false, message: refusal, errors: [refusal] },
          { status: 400 },
        ),
      ),
      ...contactsApi([rahima, salma]),
    );
    const current = [rahima];
    await render(
      <template>
        <ContactsPage @current={{current}} @canChange={{true}} />
      </template>,
    );
    await click('[data-test-contacts-tab="past"]');

    await click('[data-test-reactivate-contact="Salma Khatun"]');
    await click('[data-test-reactivate-contact-confirm]');
    assert.dom('[data-test-reactivate-contact-error]').hasText(refusal);
    await click('[data-test-reactivate-contact-cancel]');

    assert.dom('[data-test-reactivate-contact-dialog]').doesNotExist();
    assert
      .dom('[data-test-contacts-past] [data-test-contact-row="Salma Khatun"]')
      .exists();
  });
});
