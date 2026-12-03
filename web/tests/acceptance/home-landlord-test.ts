import { module, test } from 'qunit';
import { click, fillIn, triggerEvent, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupClock } from 'colivo-web/tests/helpers/clock';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import { billsApi } from 'colivo-web/tests/helpers/bills';
import {
  contactsApi,
  homeDetails,
  homeSavesApi,
  nurul,
  rahima,
} from 'colivo-web/tests/helpers/contacts';
import {
  homeApi,
  pngFile,
  uploadLog,
  uploadsApi,
  viewUrl,
} from 'colivo-web/tests/helpers/files';
import { roomA, roomB, roomsApi } from 'colivo-web/tests/helpers/rooms';

/** Home & landlord: text, and a form for the card being edited (group 14). */
module('Acceptance | home & landlord', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);
  const clock = setupClock(hooks);

  test('acceptance: owner changes the home, then adds the landlord, with one request each', async function (assert) {
    // GIVEN the owner opened Home & landlord two minutes ago: Our Flat, with
    //       no address, rent or landlord yet
    // WHEN  they edit the home's address and rent and save, then add the
    //       landlord Nurul with his phone and save
    // THEN  each save is one request with no read after it, and both cards
    //       are text again, showing what was saved
    const log = requestLog();
    worker.use(log.handler, loggedInAs('owner'), ...homeSavesApi());
    await visit('/settings/home');
    log.clear();
    clock.forward(2);

    await click('[data-test-edit-home]');
    await fillIn('[data-test-home-address]', 'House 12, Mirpur');
    await fillIn('[data-test-home-rent]', '15645');
    await click('[data-test-home-save]');
    assert.deepEqual(await log.sent(), ['PATCH home']);

    log.clear();
    await click('[data-test-edit-landlord]');
    await fillIn('[data-test-landlord-name]', 'Nurul Hossain');
    await fillIn('[data-test-method-value="phone-0"]', '01711-234567');
    await click('[data-test-landlord-save]');
    assert.deepEqual(await log.sent(), ['PUT home/landlord']);

    assert.dom('[data-test-fact="Address"]').hasText('House 12, Mirpur');
    assert.dom('[data-test-fact="Monthly rent"]').hasText('৳15,645');
    assert.dom('[data-test-fact="Landlord name"]').hasText('Nurul Hossain');
    assert
      .dom('[data-test-landlord-method="phone"]')
      .includesText('01711-234567');
    assert.dom('input:not([type="file"])').doesNotExist();
  });

  test('a landlord added after Contacts was read shows there with no request, and Bills is read again', async function (assert) {
    // GIVEN the owner opened Contacts (the cook only) and Bills, and has no
    //       landlord yet
    // WHEN  they add the landlord Nurul, then open Contacts and Bills
    // THEN  Contacts lists him with no request; Bills is read once, for its
    //       "Paid to"
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...homeSavesApi(),
      ...contactsApi([rahima]),
      ...billsApi(),
    );
    await visit('/contacts');
    await visit('/settings/bills');
    await visit('/settings/home');

    await click('[data-test-edit-landlord]');
    await fillIn('[data-test-landlord-name]', 'Nurul Hossain');
    await click('[data-test-landlord-save]');
    log.clear();
    await visit('/contacts');
    assert.dom('[data-test-contact-row="Nurul Hossain"]').exists();
    assert.deepEqual(await log.sent(), []);

    await visit('/settings/bills');
    assert.deepEqual(await log.sent(), ['GET bill-categories']);
  });

  test('a new home name shows in the sidebar with only that save', async function (assert) {
    // GIVEN the owner of Our Flat on Home & landlord
    // WHEN  they rename it to Lake View
    // THEN  the sidebar says Lake View, and only the save was sent
    const log = requestLog();
    worker.use(log.handler, loggedInAs('owner'), ...homeSavesApi());
    await visit('/settings/home');
    log.clear();

    await click('[data-test-edit-home]');
    await fillIn('[data-test-home-name]', 'Lake View');
    await click('[data-test-home-save]');

    assert.dom('[data-test-shell-home]').hasText('Lake View');
    assert.deepEqual(await log.sent(), ['PATCH home']);
  });

  test('Rooms is read again after a new rent, not after a new address', async function (assert) {
    // GIVEN the owner opened Rooms, then Home & landlord
    // WHEN  they change the address and open Rooms, then change the rent and
    //       open Rooms again
    // THEN  the first time Rooms makes no request; the second time, one
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...homeSavesApi(),
      ...roomsApi([roomA, roomB]),
    );
    const change = async (field: string, value: string) => {
      await visit('/settings/home');
      await click('[data-test-edit-home]');
      await fillIn(`[data-test-home-${field}]`, value);
      await click('[data-test-home-save]');
      log.clear();
      await visit('/settings/rooms');
    };
    await visit('/settings/rooms');

    await change('address', 'House 12, Mirpur');
    assert.deepEqual(await log.sent(), []);

    await change('rent', '15645');
    assert.deepEqual(await log.sent(), ['GET rooms']);
  });

  test("a new lease start shows as the landlord's on Contacts with no request", async function (assert) {
    // GIVEN the owner opened Contacts: the landlord Nurul, since 1 Sep 2025
    // WHEN  they set the lease start to 1 Jan 2025 and open Contacts again
    // THEN  Nurul is since 1 Jan 2025, with no request
    const landlord = { ...nurul, started_on: '2025-09-01' };
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...homeSavesApi(homeDetails({ landlord })),
      ...contactsApi([landlord]),
    );
    await visit('/contacts');
    await visit('/settings/home');

    await click('[data-test-edit-home]');
    await fillIn('[data-test-home-lease]', '2025-01-01');
    await click('[data-test-home-save]');
    log.clear();
    await visit('/contacts');

    assert
      .dom('[data-test-contact-row="Nurul Hossain"]')
      .includesText('Since 1 Jan 2025');
    assert.deepEqual(await log.sent(), []);
  });

  test('three home photos picked at once are one save, with no read', async function (assert) {
    // GIVEN the owner opened Home & landlord two minutes ago; no photos yet
    // WHEN  they pick three photos with the "+" tile
    // THEN  each file is started, then one save adds them all, in order
    const log = requestLog();
    const files = uploadLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...uploadsApi(files),
      ...homeApi(homeDetails()),
    );
    await visit('/settings/home');
    log.clear();
    clock.forward(2);

    await triggerEvent('[data-test-add-home-photo] input', 'change', {
      files: ['front.png', 'kitchen.png', 'roof.png'].map((name) =>
        pngFile(name),
      ),
    });

    assert.deepEqual(await log.sent(), [
      'POST attachments',
      'POST attachments',
      'POST attachments',
      'POST home/photos',
    ]);
    const shown = [...document.querySelectorAll('[data-test-home-photo]')].map(
      (each) => each.getAttribute('src'),
    );
    const picked = ['front.png', 'kitchen.png', 'roof.png'].map((name) =>
      viewUrl(files.started.find((each) => each.filename === name)!.id),
    );
    assert.deepEqual(shown, picked);
  });
});
