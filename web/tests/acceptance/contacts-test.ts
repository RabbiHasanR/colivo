import { module, test } from 'qunit';
import { click, fillIn, select, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  contactsApi,
  publicContactsApi,
  rahima,
  speedNet,
} from 'colivo-web/tests/helpers/contacts';

module('Acceptance | contacts', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('acceptance: manager adds a cook and sees her on Contacts', async function (assert) {
    // GIVEN a manager of "Our Flat"; SpeedNet is its internet provider
    // WHEN  she opens Contacts and adds Rahima Begum, the cook, with a phone
    // THEN  Rahima is listed with her kind and phone, beside SpeedNet
    worker.use(loggedInAs('manager'), ...contactsApi([speedNet]));

    await visit('/contacts');
    await click('[data-test-add-contact]');
    await select('[data-test-contact-kind]', 'cook');
    await fillIn('[data-test-contact-name]', 'Rahima Begum');
    await fillIn('[data-test-contact-started-on]', '2026-10-01');
    await fillIn('[data-test-method-value="phone-0"]', '01911-223344');
    await click('[data-test-contact-submit]');

    assert.dom('[data-test-contact-row]').exists({ count: 2 });
    assert
      .dom('[data-test-contact-row="Rahima Begum"]')
      .includesText('Cook')
      .includesText('01911-223344');
  });

  test("a member sees current contacts' names and phones", async function (assert) {
    // GIVEN Maruf, a member of "Our Flat"; Rahima Begum is its cook
    // WHEN  he opens Contacts
    // THEN  Rahima is listed with her kind and phone
    worker.use(loggedInAs('member'), ...publicContactsApi([rahima]));

    await visit('/contacts');

    assert
      .dom('[data-test-contact-row="Rahima Begum"]')
      .includesText('Cook')
      .includesText('01911-223344');
  });
});
