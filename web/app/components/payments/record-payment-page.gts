import Component from '@glimmer/component';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { Entry } from '../../services/entries';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import { dayMonth } from '../../utils/dates';
import { waitingForText } from '../../utils/entries';
import { fundOf, takaOut } from '../../utils/funds';
import { formatTaka } from '../../utils/money';
import { categoryText, methodText } from '../../utils/payments';
import { eq } from '../../utils/template';
import EntryActions from '../expenses/entry-actions';
import Card from '../ui/card';
import ScrollBox from '../ui/scroll-box';
import Tag from '../ui/tag';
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
 * manager records a payment for any current member (B6) or refunds one
 * (B47), and sees the month's payments into the home fund and refunds with
 * what for and how (B7).
 */
export default class RecordPaymentPage extends Component<RecordPaymentPageSignature> {
  @service declare entries: EntriesService;
  @service declare funds: FundsService;

  readonly dayMonth = dayMonth;
  readonly formatTaka = formatTaka;
  readonly takaOut = takaOut;
  readonly methodText = methodText;
  readonly waitingForText = waitingForText;

  /** The month's payments into the home fund (B7), and its refunds (B47). */
  get payments(): Entry[] {
    return (this.entries.month?.entries ?? []).filter(
      (entry) =>
        entry.kind === 'refund' || (entry.kind === 'fund_in' && entry.paid_for),
    );
  }

  /** The home fund as saves left it: a refund lowers what I can spend. */
  get homeFund(): Fund | undefined {
    return fundOf(this.funds.shown ?? this.args.funds, 'home');
  }

  /** What a payment is for: "Rent" (B7), or "Refund". */
  whatFor = (payment: Entry): string =>
    categoryText(payment.paid_for ?? payment.kind);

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
        <Card class="flex min-w-0 flex-col" aria-label="Recent payments">
          <h2 class="px-4 pt-3.5 pb-1.5 text-base font-semibold">Recent payments</h2>
          <ScrollBox><table class="w-full text-sm" data-test-recent-payments>
              <thead class="text-left text-xs text-muted">
                <tr>
                  <th class="px-4 py-2 font-medium">Date</th>
                  <th class="px-2 py-2 font-medium">Member</th>
                  <th class="px-2 py-2 font-medium">For</th>
                  <th class="px-2 py-2 font-medium">Method</th>
                  <th class="px-4 py-2 text-right font-medium">Amount</th>
                </tr>
              </thead>
              <tbody>
                {{#each this.payments key="id" as |payment|}}
                  <tr
                    class="border-t border-divider"
                    data-test-recent-payment={{payment.id}}
                  >
                    <td class="px-4 py-2.5">{{this.dayMonth
                        payment.occurred_on
                      }}</td>
                    <td class="px-2 py-2.5">{{payment.member.name}}</td>
                    <td class="px-2 py-2.5" data-test-recent-for>
                      <span class="flex flex-wrap items-center gap-2">
                        {{this.whatFor payment}}
                        {{#if payment.waiting_for}}
                          <Tag @tone="amber">{{this.waitingForText
                              payment
                            }}</Tag>
                        {{/if}}
                        {{#if (eq payment.status "rejected")}}
                          <Tag @tone="brown">{{if
                              (eq payment.kind "refund")
                              "Not received"
                              "Rejected"
                            }}</Tag>
                        {{else if (eq payment.status "withdrawn")}}
                          <Tag>Withdrawn</Tag>
                        {{/if}}
                        {{#if (eq payment.kind "refund")}}
                          <EntryActions @entry={{payment}} />
                        {{/if}}
                      </span>
                    </td>
                    <td class="px-2 py-2.5">{{if
                        payment.method
                        (this.methodText payment.method)
                      }}</td>
                    <td class="px-4 py-2.5 text-right whitespace-nowrap">{{if
                        (eq payment.kind "refund")
                        (this.takaOut payment.amount)
                        (this.formatTaka payment.amount)
                      }}</td>
                  </tr>
                {{/each}}
              </tbody>
            </table></ScrollBox>
        </Card>
      </div>
      {{! Balances now joins in Phase 6; its column keeps the design's widths. }}
      <div class="min-w-0 flex-[1_1_320px]"></div>
    </div>
  </template>
}
