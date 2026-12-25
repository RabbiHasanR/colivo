import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { hash } from '@ember/helper';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import type MembersService from '../../services/members';
import type SessionService from '../../services/session';
import { fundOf, heldBy, withShoppers } from '../../utils/funds';
import { formatTaka } from '../../utils/money';
import Button, { buttonClasses } from '../ui/button';
import PutMoneyIn from './put-money-in';

/**
 * Home's "Grocery fund · you hold" card (colivo-design/web/WebKeeperHome.html),
 * for a holder only (B24): the cash they hold, whether it runs low, and
 * ways to spend it or record money put in.
 */
export default class YouHoldCard extends Component {
  @service declare funds: FundsService;
  @service declare members: MembersService;
  @service declare session: SessionService;

  @tracked puttingIn = false;

  /** Whose money's choices: read on opening (B54, B64). */
  @tracked givers: Array<{ id: string; name: string }> = [];

  /** The grocery fund and the cash I hold of it, if I hold it. */
  get holding(): { fund: Fund; cash: string } | undefined {
    const fund = fundOf(this.funds.shown, 'grocery');
    const mine = heldBy(fund, this.session.me?.membership.id ?? '');
    return fund && mine ? { fund, cash: mine.cash } : undefined;
  }

  /** "Plus ৳500 given to Maruf for shopping", while some is out (B29). */
  get givenOut(): string | undefined {
    const out = this.holding && withShoppers(this.holding.fund);
    return out
      ? `Plus ${out.amount} given to ${out.names} for shopping`
      : undefined;
  }

  @action async putMoneyIn(): Promise<void> {
    this.givers = await this.members.current();
    this.puttingIn = true;
  }

  @action closePutMoneyIn(): void {
    this.puttingIn = false;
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
                @route="authenticated.expenses.give"
                class={{(buttonClasses)}}
                data-test-give-for-groceries
              >Give for groceries</LinkTo>
              <LinkTo
                @route="authenticated.expenses.index"
                @query={{hash add="groceries" from="grocery_fund" month=null}}
                class={{buttonClasses "secondary"}}
                data-test-spent-from-fund
              >I spent from the fund</LinkTo>
              <Button
                @variant="secondary"
                data-test-money-put-in
                {{on "click" this.putMoneyIn}}
              >+ Money put in</Button>
            </div>
          </div>
          {{#if holding.fund.running_low}}
            <span class="text-[13px]">Running low. You can spend or give out
              only the cash you hold.</span>
          {{/if}}
        </section>
        {{#if this.puttingIn}}
          <PutMoneyIn
            @fund={{holding.fund}}
            @members={{this.givers}}
            @onClose={{this.closePutMoneyIn}}
          />
        {{/if}}
      {{/if}}
    {{/let}}
  </template>
}
