import { module, test } from 'qunit';
import { setupTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  billCategoriesApi,
  billCategory,
} from 'colivo-web/tests/helpers/bill-categories';
import { billsToPayApi } from 'colivo-web/tests/helpers/bills';
import {
  contactsApi,
  homeDetails,
  homeSavesApi,
  rahima,
  rentChangesApi,
} from 'colivo-web/tests/helpers/contacts';
import {
  entry,
  giveEntry,
  groceries,
  saveGiveApi,
  saveGroceriesApi,
} from 'colivo-web/tests/helpers/entries';
import {
  HOME_FUND_ID,
  MARUF,
  fundsApi,
  HOME_FUND,
} from 'colivo-web/tests/helpers/funds';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import type EntriesService from 'colivo-web/services/entries';
import type FundsService from 'colivo-web/services/funds';
import type HomeDetailsService from 'colivo-web/services/home-details';

const cook = billCategory();

module('Unit | Service | bills', function (hooks) {
  setupTest(hooks);
  setupMsw(hooks);

  for (const what of ['one of our bills', 'a contact'] as const) {
    test(`the bills to pay are read again once ${what} is renamed`, async function (assert) {
      // GIVEN the bills to pay were read for Add expense less than a minute
      //       ago
      // WHEN  the owner renames the cook's bill, or the cook, then the bills
      //       to pay are asked for again
      // THEN  they are read again, as they say both names
      const log = requestLog();
      worker.use(
        log.handler,
        billsToPayApi(),
        ...billCategoriesApi([cook]),
        ...contactsApi([rahima]),
      );
      const bills = this.owner.lookup('service:bills');
      await bills.toPayNow();
      if (what === 'one of our bills') {
        const billCategories = this.owner.lookup('service:bill-categories');
        await billCategories.update(cook.id, { name: 'Cook and cleaner' });
      } else {
        const contacts = this.owner.lookup('service:contacts');
        await contacts.update(rahima.id, { name: 'Rahima Khatun' });
      }
      log.clear();

      await bills.toPayNow();

      assert.deepEqual(await log.sent(), ['GET bills/to-pay']);
    });
  }

  type Lookup = (name: string) => unknown;
  const changes: Array<[string, (lookup: Lookup) => Promise<unknown>]> = [
    // [what was done, how]
    [
      'money given from the home fund',
      (lookup) =>
        (lookup('service:entries') as EntriesService).give({
          id: '01a1fd00-0000-7000-8000-0000000e0001',
          fund_id: HOME_FUND_ID,
          member_id: MARUF.id,
          occurred_on: '2026-12-12',
          amount: '800',
          note: 'Plumber',
        }),
    ],
    [
      'groceries paid from the home fund',
      (lookup) =>
        (lookup('service:entries') as EntriesService).saveGroceries(
          groceries({ paid_from: 'held', fund_id: HOME_FUND_ID }),
        ),
    ],
    [
      "the landlord's rent changed from a month",
      (lookup) =>
        (lookup('service:home-details') as HomeDetailsService).changeRent({
          starts_on: '2026-12-01',
          amount: '16000',
          reason: 'New lease',
        }),
    ],
    [
      "the landlord's rent corrected",
      (lookup) =>
        (lookup('service:home-details') as HomeDetailsService).change({
          rent: '16000',
        }),
    ],
    [
      'the landlord is renamed',
      (lookup) =>
        (lookup('service:home-details') as HomeDetailsService).saveLandlord({
          name: 'Nurul Haque',
          methods: [],
        }),
    ],
    [
      "a fund's keepers changed",
      (lookup) =>
        (lookup('service:funds') as FundsService).setKeepers(HOME_FUND_ID, [
          MARUF.id,
        ]),
    ],
  ];
  for (const [what, change] of changes) {
    test(`To pay is read again after ${what}`, async function (assert) {
      // GIVEN To pay was read less than a minute ago
      // WHEN  ${what}, then To pay is asked for again
      // THEN  it is read again: it says what the home fund has, who can pay
      //       from it, and the landlord's rent
      const log = requestLog();
      worker.use(
        log.handler,
        billsToPayApi(),
        saveGiveApi((fields) => giveEntry({ id: fields.id, fund: HOME_FUND })),
        saveGroceriesApi(() => entry({ shared_from: 'held', fund: HOME_FUND })),
        ...homeSavesApi(homeDetails()),
        ...rentChangesApi(),
        ...fundsApi(),
      );
      const bills = this.owner.lookup('service:bills');
      await bills.toPayIn();
      await change((name) => this.owner.lookup(name as 'service:bills'));
      log.clear();

      await bills.toPayIn();

      assert.deepEqual(await log.sent(), ['GET bills/to-pay']);
    });
  }
});
