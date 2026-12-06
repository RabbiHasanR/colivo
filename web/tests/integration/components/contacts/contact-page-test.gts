import { module, test } from 'qunit';
import { findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw } from 'colivo-web/tests/helpers/msw';
import {
  asPublic,
  nurul,
  rahima,
  salma,
} from 'colivo-web/tests/helpers/contacts';
import { viewUrl } from 'colivo-web/tests/helpers/files';
import ContactPage from 'colivo-web/components/contacts/contact-page';

/** The words on everything that can be pressed, but the way back. */
function buttons(): string[] {
  return findAll('button, a:not([data-test-back-to-contacts])').map((each) =>
    each.textContent.trim(),
  );
}

module('Integration | Component | contacts/contact-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('shows the owner everything about a contact', async function (assert) {
    // GIVEN Rahima, the cook, paid for Cook, with an account ID and a note
    // WHEN  her page is rendered for the owner
    // THEN  it shows each, with Edit, Mark as left and + Add document
    const cook = {
      ...rahima,
      account_ref: 'A-12',
      note: 'Comes at 10 am',
      bills: ['Cook', 'Gas'],
    };
    await render(
      <template>
        <ContactPage @contact={{cook}} @canChange={{true}} />
      </template>,
    );

    assert.dom('h1').hasText('Rahima Begum');
    for (const [label, value] of [
      ['Kind', 'Cook'],
      ['Since', '1 Oct 2026'],
      ['Account ID', 'A-12'],
      ['Note', 'Comes at 10 am'],
      ['Bills paid to them', 'Cook, Gas'],
    ]) {
      assert.dom(`[data-test-fact="${label}"]`).hasText(value!);
    }
    assert.dom('[data-test-method="phone"]').includesText('01911-223344');
    assert.deepEqual(buttons(), ['Edit', 'Mark as left']);
    assert.dom('[data-test-add-document]').exists();
  });

  test('a member sees the photo, name, kind and phones, with nothing to change', async function (assert) {
    // GIVEN Rahima as a member gets her, with a photo
    // WHEN  her page is rendered for a member
    // THEN  it shows those; the only button opens the photo
    const cook = asPublic({ ...rahima, photo_url: viewUrl('rahima') });
    await render(
      <template>
        <ContactPage @contact={{cook}} @canChange={{false}} />
      </template>,
    );

    assert.dom('[data-test-fact="Kind"]').hasText('Cook');
    assert.dom('[data-test-method="phone"]').includesText('01911-223344');
    assert.dom('[data-test-fact]').exists({ count: 1 });
    assert.dom('[data-test-add-document]').doesNotExist();
    assert.dom('button').exists({ count: 1 });
    assert.dom('[data-test-view-person-photo]').exists();
  });

  test('the landlord is changed on Home & landlord, and a past contact only comes back', async function (assert) {
    // GIVEN Nurul, the landlord, and Salma, a cook who left
    // WHEN  each one's page is rendered for the owner
    // THEN  Nurul's has only the link to Home & landlord; Salma's has her
    //       dates and only Working again; neither has a file to add
    await render(
      <template>
        <ContactPage @contact={{nurul}} @canChange={{true}} />
      </template>,
    );
    assert.deepEqual(buttons(), ['Edit on Home & landlord']);
    assert.dom('input[type="file"]').doesNotExist();

    await render(
      <template>
        <ContactPage @contact={{salma}} @canChange={{true}} />
      </template>,
    );
    assert.dom('[data-test-fact="Worked here"]').exists();
    assert.deepEqual(buttons(), ['Working again']);
    assert.dom('input[type="file"]').doesNotExist();
  });
});
