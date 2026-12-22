import Component from '@glimmer/component';
import type { Fund } from '../../services/funds';
import { fundOf } from '../../utils/funds';
import Card from '../ui/card';
import RecordPaymentForm from './record-payment-form';

interface RecordPaymentPageSignature {
  Args: {
    /** The home's funds: the home fund's holders receive payments. */
    funds: Fund[];
    /** The home's current members: whose payment it is. */
    members: Array<{ id: string; name: string }>;
  };
}

/**
 * Record a payment (colivo-design/web/WebPayments.html): the owner or a
 * manager records a payment for any current member (B6).
 */
export default class RecordPaymentPage extends Component<RecordPaymentPageSignature> {
  get homeFund(): Fund | undefined {
    return fundOf(this.args.funds, 'home');
  }

  <template>
    <header class="flex flex-col gap-1">
      <p class="text-[13px] text-muted">Money a member gave the manager · saved
        right away for managers and the owner</p>
      <h1 class="text-3xl font-semibold">Record a payment</h1>
    </header>
    <div class="flex flex-wrap items-start gap-4">
      <div class="flex min-w-0 flex-[999_1_600px] flex-col gap-4">
        <Card class="flex min-w-0 flex-col" aria-label="New payment">
          <h2 class="px-4 pt-3.5 pb-1.5 text-base font-semibold">New payment</h2>
          <div class="px-4 pt-1 pb-4">
            {{#if this.homeFund}}
              <RecordPaymentForm
                @fund={{this.homeFund}}
                @members={{@members}}
              />
            {{/if}}
          </div>
        </Card>
      </div>
    </div>
  </template>
}
