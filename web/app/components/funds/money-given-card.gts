import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import { fundOf, isNone } from '../../utils/funds';
import { formatTaka } from '../../utils/money';
import HandBackDialog from './hand-back-dialog';

type Shopper = Fund['with_shoppers'][number];

/**
 * Home's "Money given to you" (colivo-design/web/WebMemberHome.html): the
 * grocery money left with me, to spend or hand back (B28). Nothing while
 * none is left.
 */
export default class MoneyGivenCard extends Component {
  @service declare funds: FundsService;
  @service declare session: SessionService;

  @tracked handingBack = false;

  get fund(): Fund | undefined {
    return fundOf(this.funds.shown, 'grocery');
  }

  /** The money given to me, while some is left. */
  get mine(): Shopper | undefined {
    const myId = this.session.me?.membership.id;
    const mine = this.fund?.with_shoppers.find((each) => each.id === myId);
    return mine && !isNone(mine.left) ? mine : undefined;
  }

  /** Spend and Hand back, while some is free to spend. */
  get canSpend(): boolean {
    return Boolean(this.mine && !isNone(this.mine.can_spend));
  }

  get waiting(): boolean {
    return Boolean(this.mine && !isNone(this.mine.handing_back));
  }

  @action handBack(): void {
    this.handingBack = true;
  }

  @action closeHandBack(): void {
    this.handingBack = false;
  }

  <template>
    {{#if this.mine}}
      <section
        aria-label="Money given to you"
        class="overflow-hidden rounded-card bg-tag-grocery-fund text-tag-grocery-fund-ink"
        data-test-money-given
      >
        <h2 class="px-4 pt-3.5 pb-1.5 text-[15px] font-semibold">Money given to
          you</h2>
        <div
          class="flex items-center justify-between gap-2.5 border-t border-tag-grocery-fund-line px-4 py-3"
        >
          <span class="flex flex-col gap-0.5">
            <span
              class="text-sm font-semibold text-tag-grocery-fund-strong"
              data-test-given-for
            >For groceries · {{formatTaka this.mine.left}}</span>
            <span class="text-xs" data-test-given-from>From the grocery fund</span>
            {{#if this.waiting}}
              <span class="text-xs" data-test-handing-back>{{formatTaka
                  this.mine.handing_back
                }}
                handing back · waiting</span>
            {{/if}}
          </span>
          {{#if this.canSpend}}
            <span class="flex flex-wrap items-center gap-3">
              <LinkTo
                @route="authenticated.expenses"
                class="text-[13px] font-semibold"
                data-test-spend-given
              >Spend ›</LinkTo>
              <button
                type="button"
                class="cursor-pointer text-[13px] font-semibold"
                data-test-hand-back
                {{on "click" this.handBack}}
              >Hand back ›</button>
            </span>
          {{/if}}
        </div>
      </section>
      {{#if this.handingBack}}
        {{#if this.fund}}
          <HandBackDialog @fund={{this.fund}} @onClose={{this.closeHandBack}} />
        {{/if}}
      {{/if}}
    {{/if}}
  </template>
}
