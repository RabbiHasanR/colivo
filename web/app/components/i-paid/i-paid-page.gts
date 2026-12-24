import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import type { BillCategory } from '../../services/bill-categories';
import type { EntriesMonth, Entry, PaidFor } from '../../services/entries';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import { dayMonth } from '../../utils/dates';
import { placeOf } from '../../utils/entries';
import { fundOf } from '../../utils/funds';
import { formatTaka } from '../../utils/money';
import {
  BILL_WORDS,
  GROCERIES_WORDS,
  GROCERY_FUND_WORDS,
  paidForText,
  purposeText,
} from '../../utils/payments';
import { eq } from '../../utils/template';
import AddGroceries from '../expenses/add-groceries';
import EntryStatus from '../expenses/entry-status';
import Card from '../ui/card';
import { choiceClasses } from '../ui/choice-classes';
import PayBillPage from './pay-bill-page';
import PaymentForm from './payment-form';

/** What a payment into the home fund can be for, in the design's order. */
const PAID_FOR: PaidFor[] = ['rent', 'prepaid', 'postpaid', 'general'];

/** I paid's purposes: the home fund's four, Phase 4's two, then bills (B4, B24). */
const PURPOSES = [
  ...PAID_FOR.map((value) => ({ value, label: paidForText(value) })),
  { value: 'grocery_fund', label: GROCERY_FUND_WORDS },
  { value: 'groceries', label: GROCERIES_WORDS },
  { value: 'bill', label: BILL_WORDS },
];

interface IPaidPageSignature {
  Args: {
    /** The home's funds: their holders are who can get the money. */
    funds: Fund[];
    /** Bought by's choices on Groceries I bought: the owner and managers. */
    members?: Array<{ id: string; name: string }>;
    /**
     * This month's entries, for My recent, and what each member can spend,
     * for Groceries I bought's Paid from.
     */
    month?: EntriesMonth;
    /** A bill I paid's bills paid on the spot, and whom they were paid to. */
    categories?: BillCategory[];
    contacts?: Array<{ id: string; name: string }>;
  };
}

/**
 * I paid (colivo-design/web/WebIPaid.html): one page for everything I pay
 * (B4). A purpose for the home fund or the grocery fund opens the payment
 * form; Groceries I bought opens Phase 4's Add groceries; A bill I paid
 * opens I paid a bill (B24).
 */
export default class IPaidPage extends Component<IPaidPageSignature> {
  @service declare session: SessionService;

  /** General payment is the design's first choice. */
  @tracked purpose = 'general';

  readonly purposes = PURPOSES;
  readonly dayMonth = dayMonth;
  readonly formatTaka = formatTaka;
  readonly purposeText = purposeText;

  /** Payments saved here, which the month as read doesn't have yet. */
  @tracked saved: Entry[] = [];

  /** My recent: my payments and groceries this month, latest first (B5). */
  get recent(): Entry[] {
    const myId = this.session.me?.membership.id;
    const listed = this.saved.reduce(
      (entries, entry) => entries.toSpliced(placeOf(entry, entries), 0, entry),
      this.args.month?.entries ?? [],
    );
    return listed.filter(
      (entry) =>
        ['fund_in', 'grocery', 'bill'].includes(entry.kind) &&
        entry.member.id === myId,
    );
  }

  get isGroceries(): boolean {
    return this.purpose === 'groceries';
  }

  get isBill(): boolean {
    return this.purpose === 'bill';
  }

  /** The fund a payment goes into, and what it is for. */
  get payment(): { fund: Fund | undefined; paidFor: PaidFor | undefined } {
    const paidFor = PAID_FOR.find((each) => each === this.purpose);
    const kind = paidFor ? 'home' : 'grocery';
    return { fund: fundOf(this.args.funds, kind), paidFor };
  }

  @action keep(entry: Entry): void {
    this.saved = [...this.saved, entry];
  }

  @action choose(purpose: string): void {
    this.purpose = purpose;
  }

  <template>
    <header class="flex flex-col gap-1">
      <p class="text-[13px] text-muted">One page for everything you pay · a
        receipt is always required</p>
      <h1 class="text-3xl font-semibold">I paid</h1>
    </header>
    <div class="flex flex-wrap items-start gap-4">
      <div class="flex min-w-0 flex-[999_1_600px] flex-col gap-4">
        <Card class="flex min-w-0 flex-col" aria-label="New entry">
          <h2 class="px-4 pt-3.5 pb-1.5 text-base font-semibold">New entry</h2>
          <div class="flex flex-col gap-3.5 px-4 pt-1 pb-4">
            <fieldset class="flex min-w-0 flex-col gap-1.5">
              <legend class="pb-1.5 text-xs text-muted">What did you pay for?</legend>
              <div class="flex flex-wrap gap-1.5">
                {{#each this.purposes as |purpose|}}
                  <label
                    class={{choiceClasses (eq purpose.value this.purpose)}}
                    data-test-purpose={{purpose.value}}
                  >
                    <input
                      type="radio"
                      class="sr-only"
                      name="purpose"
                      value={{purpose.value}}
                      checked={{eq purpose.value this.purpose}}
                      {{on "change" (fn this.choose purpose.value)}}
                    />
                    {{purpose.label}}
                  </label>
                {{/each}}
              </div>
            </fieldset>
            {{#if this.isGroceries}}
              <AddGroceries
                @members={{@members}}
                @spendableBy={{@month.spendable_by}}
                @onSaved={{this.keep}}
              />
            {{else if this.isBill}}
              <PayBillPage
                @categories={{@categories}}
                @contacts={{@contacts}}
                @onSaved={{this.keep}}
              />
            {{else if this.payment.fund}}
              <PaymentForm
                @fund={{this.payment.fund}}
                @paidFor={{this.payment.paidFor}}
                @onSaved={{this.keep}}
              />
            {{/if}}
          </div>
        </Card>
      </div>
      <div class="flex min-w-0 flex-[1_1_320px] flex-col gap-4">
        <Card class="flex min-w-0 flex-col" aria-label="My recent">
          <h2 class="px-4 pt-3.5 pb-1.5 text-base font-semibold">My recent</h2>
          <table class="w-full text-sm" data-test-my-recent>
            <thead class="text-left text-xs text-muted">
              <tr>
                <th class="px-4 py-2 font-medium">Date</th>
                <th class="px-2 py-2 font-medium">For</th>
                <th class="px-2 py-2 text-right font-medium">Amount</th>
                <th class="px-4 py-2 font-medium">Status</th>
              </tr>
            </thead>
            <tbody>
              {{#each this.recent key="id" as |entry|}}
                <tr
                  class="border-t border-divider"
                  data-test-recent-entry={{entry.id}}
                >
                  <td class="px-4 py-2.5">{{this.dayMonth
                      entry.occurred_on
                    }}</td>
                  <td class="px-2 py-2.5"><LinkTo
                      @route="authenticated.expenses.entry"
                      @model={{entry.id}}
                      class="text-primary hover:text-primary-hover"
                    >{{this.purposeText entry}}</LinkTo></td>
                  <td class="px-2 py-2.5 text-right">{{this.formatTaka
                      entry.amount
                    }}</td>
                  <td class="px-4 py-2.5"><EntryStatus @entry={{entry}} /></td>
                </tr>
              {{/each}}
            </tbody>
          </table>
        </Card>
      </div>
    </div>
  </template>
}
