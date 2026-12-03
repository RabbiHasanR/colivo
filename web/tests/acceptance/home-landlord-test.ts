import { module, test } from 'qunit';
import { click, fillIn, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupClock } from 'colivo-web/tests/helpers/clock';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import { homeSavesApi } from 'colivo-web/tests/helpers/contacts';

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
    assert.dom('input').doesNotExist();
  });
});
