import { module, test } from 'qunit';
import { click, findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import { owner } from 'colivo-web/tests/helpers/members';
import { HIJAM, MARUF, entry } from 'colivo-web/tests/helpers/entries';
import {
  SHUSIL,
  fundsApi,
  groceryFund,
  holder,
  homeFund,
  keeper,
} from 'colivo-web/tests/helpers/funds';
import FundInOut from 'colivo-web/components/funds/fund-in-out';
import YouHoldCard from 'colivo-web/components/funds/you-hold-card';

module('Integration | Component | funds/you-hold-card', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("a holder's Home shows the cash they hold, ways to spend and put money in, and the month's in and out", async function (assert) {
    // GIVEN Shusil (a member) keeps the grocery fund and holds ৳140 of it,
    //       running low; this month Maruf put ৳2,000 in, Hijam spent ৳620
    //       and Rabbi ৳740 from it
    // WHEN  Shusil's Home shows, and he presses + Money put in
    // THEN  the card reads "Grocery fund · you hold ৳140" and that it runs
    //       low; I spent from the fund opens Expenses; the in and out lists
    //       the spends and the money put in, latest first; Details › opens
    //       the Grocery fund tab; + Money put in opens its form
    const putIn = entry({
      id: 'put-in',
      kind: 'fund_in',
      occurred_on: '2026-12-09',
      amount: '2000.00',
      pocket_part: '2000.00',
      fund: 'grocery',
      holder: keeper(SHUSIL),
      note: null,
      status: 'confirmed',
    });
    const spend = (
      id: string,
      day: string,
      who: { id: string; name: string },
      amount: string,
      note: string,
    ) =>
      entry({
        id,
        occurred_on: day,
        member: who,
        amount,
        pocket_part: '0.00',
        shared_part: amount,
        shared_from: 'held',
        fund: 'grocery',
        note,
        status: 'confirmed',
      });
    worker.use(
      ...fundsApi([
        groceryFund({
          total: '140.00',
          running_low: true,
          holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, '140.00')],
          put_in: [putIn],
          put_in_total: '2000.00',
          spent: [
            spend('hijams', '2026-12-10', HIJAM, '620.00', 'Vegetables, eggs'),
            spend('rabbis', '2026-12-09', keeper(owner), '740.00', 'Fish, dal'),
          ],
          spent_total: '1360.00',
        }),
        homeFund(),
      ]),
    );
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    this.owner.lookup('service:session').me = me('member', {
      id: SHUSIL.id,
      name: 'Shusil',
    });
    const funds = this.owner.lookup('service:funds');
    funds.show(await funds.list());

    await render(
      <template>
        <YouHoldCard />
        <FundInOut />
      </template>,
    );

    assert.dom('[data-test-you-hold]').includesText('Grocery fund · you hold');
    assert.dom('[data-test-you-hold] [data-test-held]').hasText('৳140');
    assert
      .dom('[data-test-you-hold]')
      .includesText(
        'Running low. You can spend or give out only the cash you hold.',
      );
    assert.dom('[data-test-spent-from-fund]').hasAttribute('href', '/expenses');
    assert.deepEqual(
      findAll('[data-test-in-out] tbody tr').map((row) =>
        [...row.querySelectorAll('th, td')].map((cell) =>
          cell.textContent?.trim(),
        ),
      ),
      [
        ['10 Dec', 'Vegetables, eggs', 'Hijam', '−৳620'],
        ['9 Dec', 'Fish, dal', 'Rabbi', '−৳740'],
        ['9 Dec', 'Money put in', 'Maruf', '+৳2,000'],
      ],
    );
    assert
      .dom('[data-test-fund-details]')
      .hasAttribute('href', '/expenses/funds');
    await click('[data-test-money-put-in]');
    assert.dom('[data-test-fund-in-amount]').exists();
  });

  const people = [
    // [who is logged in, what the card shows]
    ['Maruf, who holds no fund', MARUF, null],
    ['Shusil, who holds ৳0 of it', SHUSIL, '৳0'],
  ] as const;
  for (const [who, person, held] of people) {
    test(`only a holder sees the card, whatever they hold (${who})`, async function (assert) {
      // GIVEN the grocery fund is held by Rabbi (৳500) and Shusil (৳0)
      // WHEN  ${who} sees Home
      // THEN  ${held ? `the card reads "you hold ${held}"` : 'there is no card'}
      worker.use(
        ...fundsApi([
          groceryFund({
            total: '500.00',
            holders: [holder(owner, '500.00', 'owner'), holder(SHUSIL)],
          }),
          homeFund(),
        ]),
      );
      this.owner.lookup('service:session').me = me('member', {
        id: person.id,
        name: person.name,
      });
      const funds = this.owner.lookup('service:funds');
      funds.show(await funds.list());

      await render(<template><YouHoldCard /></template>);

      if (held) {
        assert.dom('[data-test-you-hold] [data-test-held]').hasText(held);
      } else {
        assert.dom('[data-test-you-hold]').doesNotExist();
      }
    });
  }
});
