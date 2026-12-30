import Component from '@glimmer/component';
import { hash } from '@ember/helper';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import { fundOf, givenFor, heldBy, withShoppers } from '../../utils/funds';
import { formatTaka } from '../../utils/money';
import { buttonClasses } from '../ui/button';

/**
 * Home's "Grocery fund · you hold" card (colivo-design/web/WebKeeperHome.html),
 * for a holder only (B24): the cash they hold, whether it runs low, and
 * ways to give it, spend it or record money put in (Phase 5, B72).
 */
export default class YouHoldCard extends Component {
  @service declare funds: FundsService;
  @service declare session: SessionService;

  /** The grocery fund and the cash I hold of it, if I hold it. */
  get holding(): { fund: Fund; cash: string } | undefined {
    const fund = fundOf(this.funds.shown, 'grocery');
    const mine = heldBy(fund, this.session.me?.membership.id ?? '');
    return fund && mine ? { fund, cash: mine.cash } : undefined;
  }

  /**
   * "Plus ৳500 given to Maruf for shopping", while some is out (B29); "for
   * shopping" only when it is all for groceries (Phase 5, B150).
   */
  get givenOut(): string | undefined {
    const { fund } = this.holding ?? {};
    const out = fund && withShoppers(fund);
    if (!out) return undefined;
    const isShopping = fund.with_shoppers.every(
      (each) => givenFor(each) === 'groceries',
    );
    const line = `Plus ${out.amount} given to ${out.names}`;
    return isShopping ? `${line} for shopping` : line;
  }

  <template>
    {{#let this.holding as |holding|}}
      {{#if holding}}
        <section
          aria-label="Grocery fund"
          class="flex flex-col gap-3 rounded-card bg-tag-grocery-fund p-5 text-tag-grocery-fund-ink"
          data-test-you-hold
        >
          <div class="flex flex-wrap items-center justify-between gap-4">
            <div class="flex flex-col gap-1">
              <span class="text-[13px]">Grocery fund · you hold</span>
              <span
                class="font-display text-[32px] font-semibold tabular-nums"
                data-test-held
              >{{formatTaka holding.cash}}</span>
              {{#if this.givenOut}}
                <span class="text-[13px]" data-test-given-out>
                  {{this.givenOut}}
                </span>
              {{/if}}
            </div>
            <div class="flex flex-wrap gap-2">
              <LinkTo
                @route="authenticated.funds"
                @query={{hash move="give" month=null}}
                class={{(buttonClasses)}}
                data-test-give-for-groceries
              >Give for groceries</LinkTo>
              <LinkTo
                @route="authenticated.expenses.index"
                @query={{hash add="groceries" from="grocery" month=null}}
                class={{buttonClasses "secondary"}}
                data-test-spent-from-fund
              >I spent from the fund</LinkTo>
              <LinkTo
                @route="authenticated.funds"
                @query={{hash fund="grocery" move="put" month=null}}
                class={{buttonClasses "secondary"}}
                data-test-money-put-in
              >+ Money put in</LinkTo>
            </div>
          </div>
          {{#if holding.fund.running_low}}
            <span class="text-[13px]">Running low. You can spend or give out
              only the cash you hold.</span>
          {{/if}}
        </section>
      {{/if}}
    {{/let}}
  </template>
}
