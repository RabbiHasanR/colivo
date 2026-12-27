import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn, hash } from '@ember/helper';
import { on } from '@ember/modifier';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import { fundOf, givenFor, handingBackText, isNone } from '../../utils/funds';
import { dayMonth } from '../../utils/dates';
import { formatTaka } from '../../utils/money';
import HandBackDialog from './hand-back-dialog';

type Shopper = Fund['with_shoppers'][number];

/** The money given to me from a fund, while some is left. */
function leftWith(fund: Fund | undefined, myId: string | undefined) {
  const mine = fund?.with_shoppers.find((each) => each.id === myId);
  return mine && !isNone(mine.left) ? mine : undefined;
}

/**
 * Home's "Money given to you" (colivo-design/web/WebMemberHome.html): the
 * grocery money left with me, to spend or hand back (B28), and the home
 * fund money given for a bill, to pay it or hand it back (Phase 5, B26,
 * B27). Nothing while
 * none is left.
 */
export default class MoneyGivenCard extends Component {
  @service declare funds: FundsService;
  @service declare session: SessionService;

  /** The fund the money is being handed back to, while the dialog is open. */
  @tracked handingBack: Fund | null = null;

  get fund(): Fund | undefined {
    return fundOf(this.funds.shown, 'grocery');
  }

  /** The grocery money given to me, while some is left. */
  get mine(): Shopper | undefined {
    return leftWith(this.fund, this.session.me?.membership.id);
  }

  /** The home fund money given to me, while some is left. */
  get forBill(): Shopper | undefined {
    return leftWith(this.homeFund, this.session.me?.membership.id);
  }

  /** The bill Pay › pays: one the home owes, or none, by its words. */
  get billId(): string | null {
    return this.forBill?.bill?.id ?? null;
  }

  /** What it was given for in words, when that is no bill we owe (B68). */
  get words(): string | null {
    return this.forBill?.given_for ?? null;
  }

  /** "From the home fund · due 31 Dec". */
  get forBillFrom(): string {
    const due = this.forBill?.bill?.due_on;
    return due
      ? `From the home fund · due ${dayMonth(due)}`
      : 'From the home fund';
  }

  get shows(): boolean {
    return Boolean(this.mine ?? this.forBill);
  }

  get homeFund(): Fund | undefined {
    return fundOf(this.funds.shown, 'home');
  }

  get canPayBill(): boolean {
    return Boolean(this.forBill && !isNone(this.forBill.can_spend));
  }

  /** Spend and Hand back, while some is free to spend. */
  get canSpend(): boolean {
    return Boolean(this.mine && !isNone(this.mine.can_spend));
  }

  get waiting(): boolean {
    return Boolean(this.mine && !isNone(this.mine.handing_back));
  }

  @action handBack(fund: Fund | undefined): void {
    this.handingBack = fund ?? null;
  }

  @action closeHandBack(): void {
    this.handingBack = null;
  }

  <template>
    {{#if this.shows}}
      <section
        aria-label="Money given to you"
        class="overflow-hidden rounded-card bg-tag-grocery-fund text-tag-grocery-fund-ink"
        data-test-money-given
      >
        <h2 class="px-4 pt-3.5 pb-1.5 text-[15px] font-semibold">Money given to
          you</h2>
        {{#if this.mine}}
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
                <span class="text-xs" data-test-handing-back>{{handingBackText
                    this.mine.handing_back
                  }}</span>
              {{/if}}
            </span>
            {{#if this.canSpend}}
              <span class="flex flex-wrap items-center gap-3">
                <LinkTo
                  @route="authenticated.expenses.index"
                  @query={{hash add="groceries" from="given" month=null}}
                  class="text-[13px] font-semibold"
                  data-test-spend-given
                >Spend ›</LinkTo>
                <button
                  type="button"
                  class="cursor-pointer text-[13px] font-semibold"
                  data-test-hand-back
                  {{on "click" (fn this.handBack this.fund)}}
                >Hand back ›</button>
              </span>
            {{/if}}
          </div>
        {{/if}}
        {{#if this.forBill}}
          <div
            class="flex items-center justify-between gap-2.5 border-t border-tag-grocery-fund-line px-4 py-3"
          >
            <span class="flex flex-col gap-0.5">
              <span
                class="text-sm font-semibold text-tag-grocery-fund-strong"
                data-test-given-for-bill
              >{{givenFor this.forBill}}
                ·
                {{formatTaka this.forBill.left}}</span>
              <span
                class="text-xs"
                data-test-given-from-bill
              >{{this.forBillFrom}}</span>
            </span>
            {{#if this.canPayBill}}
              <span class="flex shrink-0 flex-col items-end gap-1.5">
                <LinkTo
                  @route="authenticated.expenses.index"
                  @query={{hash
                    add="bill"
                    bill=this.billId
                    name=this.words
                    from="given"
                    month=null
                  }}
                  class="text-[13px] font-semibold"
                  data-test-pay-given
                >Pay ›</LinkTo>
                <button
                  type="button"
                  class="cursor-pointer text-[13px] font-semibold"
                  data-test-hand-back-bill
                  {{on "click" (fn this.handBack this.homeFund)}}
                >Hand back ›</button>
              </span>
            {{/if}}
          </div>
        {{/if}}
      </section>
      {{#if this.handingBack}}
        <HandBackDialog
          @fund={{this.handingBack}}
          @onClose={{this.closeHandBack}}
        />
      {{/if}}
    {{/if}}
  </template>
}
