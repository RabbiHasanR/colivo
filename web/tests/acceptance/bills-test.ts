import { module, test } from 'qunit';
import { click, fillIn, select, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  billCategory,
  billCategoriesApi,
  paidToRahima,
} from 'colivo-web/tests/helpers/bill-categories';
import { contactsApi, rahima } from 'colivo-web/tests/helpers/contacts';

module('Acceptance | bills', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('acceptance: manager adds a bill with an estimate paid to the cook', async function (assert) {
    // GIVEN a manager of "Our Flat", with Rahima Begum, the cook
    // WHEN  she opens Bills & categories and adds Cook: postpaid, ৳2,500
    //       every month, paid to Rahima
    // THEN  Cook is listed with "৳2,500" and "Rahima Begum · 01911-223344"
    worker.use(
      loggedInAs('manager'),
      ...billCategoriesApi(undefined, [paidToRahima]),
      ...contactsApi([rahima]),
    );

    await visit('/settings/bills');
    await click('[data-test-add-bill]');
    await fillIn('[data-test-bill-name]', 'Cook');
    await select('[data-test-bill-class]', 'postpaid');
    await fillIn('[data-test-bill-estimate]', '2500');
    await select('[data-test-bill-paid-to]', rahima.id);
    await click('[data-test-bill-submit]');

    assert
      .dom('[data-test-bill-row="Cook"]')
      .includesText('৳2,500')
      .includesText('Rahima Begum · 01911-223344');
  });

  test('Bills reads the contacts only for a form', async function (assert) {
    // GIVEN Cook, paid to Rahima; the contacts weren't read yet
    // WHEN  the owner opens Bills, presses "+ Add a bill" and Cancel, then
    //       Edit on Cook
    // THEN  only the bills are read at first; the first form reads the
    //       contacts once, the second uses them, and Paid to has Rahima
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...billCategoriesApi(
        [billCategory({ paid_to: paidToRahima })],
        [paidToRahima],
      ),
      ...contactsApi([rahima]),
    );

    await visit('/settings/bills');
    const opened = await log.sent();
    assert.true(opened.includes('GET bill-categories'));
    assert.notOk(opened.some((each) => each.startsWith('GET contacts')));

    log.clear();
    await click('[data-test-add-bill]');
    assert.dom('[data-test-bill-paid-to]').includesText('Rahima Begum');
    await click('[data-test-form-cancel]');
    await click('[data-test-edit-bill="Cook"]');

    assert.dom('[data-test-bill-paid-to]').hasValue(rahima.id);
    assert.deepEqual(await log.sent(), ['GET contacts?status=current']);
  });

  test("a bill's form reads nothing when Contacts was just opened", async function (assert) {
    // GIVEN the owner has just opened Contacts, then Bills
    // WHEN  they press "+ Add a bill"
    // THEN  the form opens with no request
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...billCategoriesApi(),
      ...contactsApi([rahima]),
    );
    await visit('/contacts');
    await visit('/settings/bills');
    log.clear();

    await click('[data-test-add-bill]');

    assert.dom('[data-test-bill-paid-to]').includesText('Rahima Begum');
    assert.deepEqual(await log.sent(), []);
  });

  test('Contacts is read again after a bill paid to someone changed', async function (assert) {
    // GIVEN the owner opened Contacts and Bills a moment ago; Cook is paid to
    //       Rahima, and Gas to nobody
    // WHEN  they change Gas's estimate and open Contacts; then rename Cook and
    //       open Contacts
    // THEN  Contacts reads nothing the first time, and once the second: it
    //       lists the bills each contact is paid
    const log = requestLog();
    const gas = billCategory({ id: 'gas', name: 'Gas', paid_to: null });
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...billCategoriesApi(
        [billCategory({ paid_to: paidToRahima }), gas],
        [paidToRahima],
      ),
      ...contactsApi([rahima]),
    );
    await visit('/contacts');
    const contactReads = async () =>
      (await log.sent()).filter((each) => each.startsWith('GET contacts'))
        .length;

    for (const [name, field, value, reads] of [
      ['Gas', '[data-test-bill-estimate]', '900', 0],
      ['Cook', '[data-test-bill-name]', 'Cooking', 1],
    ] as const) {
      await visit('/settings/bills');
      await click(`[data-test-edit-bill="${name}"]`);
      log.clear();
      await fillIn(field, value);
      await click('[data-test-bill-submit]');
      await visit('/contacts');
      assert.strictEqual(await contactReads(), reads, name);
    }
  });

  test('the × closes the add form and a Remove dialog, saving nothing', async function (assert) {
    // GIVEN the owner on Bills, with Cook
    // WHEN  they open "+ Add a bill", type a name and press ×; then open
    //       Cook's Remove bill and press ×
    // THEN  each popup closes, Cook is still there, and nothing is saved
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...billCategoriesApi([billCategory()]),
      ...contactsApi([rahima]),
    );
    await visit('/settings/bills');

    await click('[data-test-add-bill]');
    await fillIn('[data-test-bill-name]', 'Gas');
    await click('[data-test-dialog-close]');
    assert.dom('dialog').doesNotExist();
    await click('[data-test-edit-bill="Cook"]');
    await click('[data-test-remove-bill]');
    await click('[data-test-dialog-close]');

    assert.dom('dialog').doesNotExist();
    assert.dom('[data-test-bill-row="Cook"]').exists();
    const saves = (await log.sent()).filter((each) => !each.startsWith('GET'));
    assert.deepEqual(saves, []);
  });
});
