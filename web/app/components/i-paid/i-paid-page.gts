import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import type { EntriesMonth, PaidFor } from '../../services/entries';
import type { Fund } from '../../services/funds';
import { fundOf } from '../../utils/funds';
import { paidForText } from '../../utils/payments';
import { eq } from '../../utils/template';
import AddGroceries from '../expenses/add-groceries';
import Card from '../ui/card';
import { choiceClasses } from '../ui/choice-classes';
import PaymentForm from './payment-form';

/** What a payment into the home fund can be for, in the design's order. */
const PAID_FOR: PaidFor[] = ['rent', 'prepaid', 'postpaid', 'general'];

/** I paid's purposes: the home fund's four, then Phase 4's two (B4). */
const PURPOSES = [
  ...PAID_FOR.map((value) => ({ value, label: paidForText(value) })),
  { value: 'grocery_fund', label: 'Put into grocery fund' },
  { value: 'groceries', label: 'Groceries I bought' },
];

interface IPaidPageSignature {
  Args: {
    /** The home's funds: their holders are who can get the money. */
    funds: Fund[];
    /** Bought by's choices on Groceries I bought: the owner and managers. */
    members?: Array<{ id: string; name: string }>;
    /** What each member can spend, for Groceries I bought's Paid from. */
    spendableBy?: EntriesMonth['spendable_by'];
  };
}

/**
 * I paid (colivo-design/web/WebIPaid.html): one page for everything I pay
 * (B4). A purpose for the home fund or the grocery fund opens the payment
 * form; Groceries I bought opens Phase 4's Add groceries.
 */
export default class IPaidPage extends Component<IPaidPageSignature> {
  /** General payment is the design's first choice. */
  @tracked purpose = 'general';

  readonly purposes = PURPOSES;

  get isGroceries(): boolean {
    return this.purpose === 'groceries';
  }

  /** The fund a payment goes into, and what it is for. */
  get payment(): { fund: Fund | undefined; paidFor: PaidFor | undefined } {
    const paidFor = PAID_FOR.find((each) => each === this.purpose);
    const kind = paidFor ? 'home' : 'grocery';
    return { fund: fundOf(this.args.funds, kind), paidFor };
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
          <AddGroceries @members={{@members}} @spendableBy={{@spendableBy}} />
        {{else if this.payment.fund}}
          <PaymentForm
            @fund={{this.payment.fund}}
            @paidFor={{this.payment.paidFor}}
          />
        {{/if}}
      </div>
    </Card>
  </template>
}
