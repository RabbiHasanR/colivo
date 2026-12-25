import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { fn, hash } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { LinkTo } from '@ember/routing';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type BillsService from '../../services/bills';
import type { BillsToPay, ToPayLine } from '../../services/bills';
import { formatTaka } from '../../utils/money';
import { formatMonth, monthName } from '../../utils/months';
import Button, { buttonClasses } from '../ui/button';
import Card from '../ui/card';
import ScrollBox from '../ui/scroll-box';
import Select, { type SelectOption } from '../ui/select';
import Tag from '../ui/tag';
import MarkPaidDialog from './mark-paid-dialog';
import ToPayRow from './to-pay-row';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-2.5 text-left align-top';
const TITLE = 'px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold';

/**
 * Bills to pay (colivo-design/web/WebBillsToPay.html): what the home still
 * owes in a month, how much the home is short by (B15), the unpaid bills of
 * earlier months and the total, all as the server works them out (B13).
 */
interface BillsToPayPageSignature {
  Args: {
    /** Whom a bill may be paid to, for a holder's Mark paid (B16). */
    contacts?: Array<{ id: string; name: string }>;
  };
}

export default class BillsToPayPage extends Component<BillsToPayPageSignature> {
  @service declare bills: BillsService;
  @service declare router: RouterService;

  /** The line being marked paid, in its dialog (B16). */
  @tracked paying: ToPayLine | null = null;

  get toPay(): BillsToPay | null {
    return this.bills.toPay;
  }

  get month(): string {
    return this.toPay?.month ?? '';
  }

  get monthName(): string {
    return this.toPay ? monthName(this.toPay.month) : '';
  }

  get monthOptions(): SelectOption[] {
    return (this.toPay?.months ?? []).map((value) => ({
      value,
      label: formatMonth(value),
    }));
  }

  @action markPaid(line: ToPayLine): void {
    this.paying = line;
  }

  @action closePaying(): void {
    this.paying = null;
  }

  @action chooseMonth(month: string): void {
    void this.router.transitionTo({ queryParams: { month } });
  }

  <template>
    <header class="flex flex-wrap items-end justify-between gap-3">
      <div class="flex flex-col gap-1">
        <p class="text-[13px] text-muted">What the home still owes ·
          {{this.monthName}}</p>
        <h1 class="text-3xl font-semibold">Bills to pay</h1>
      </div>
      <Select
        aria-label="Month"
        class="h-10! w-auto! text-sm! font-medium"
        @options={{this.monthOptions}}
        @value={{this.month}}
        @onChange={{this.chooseMonth}}
        data-test-to-pay-month
      />
    </header>
    {{#if this.toPay.short_by}}
      <section
        class="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 rounded-card bg-owes-tint px-5 py-4"
        aria-label="Short by"
        data-test-short-by
      >
        <div class="flex flex-col">
          <span class="text-[13px] text-owes-ink">Short by</span>
          <span
            class="font-display text-[34px] leading-tight font-semibold text-owes-ink tabular-nums"
          >{{formatTaka this.toPay.short_by}}</span>
        </div>
        <p class="max-w-md text-sm/normal text-owes-ink">Bills to pay
          {{formatTaka this.toPay.total}}, free to spend
          {{formatTaka this.toPay.free_to_spend}}.</p>
      </section>
    {{/if}}
    {{#if this.toPay}}
      <div class="flex flex-wrap items-start gap-4">
        <div class="flex min-w-0 flex-[999_1_640px] flex-col gap-4">
          <Card class="flex min-w-0 flex-col overflow-hidden">
            <h2 class={{TITLE}}>Whom we owe</h2>
            <ScrollBox>
              <table class="w-full border-collapse text-sm">
                <thead>
                  <tr>
                    <th scope="col" class={{HEAD}}>Bill</th>
                    <th scope="col" class={{HEAD}}>Type</th>
                    <th scope="col" class={{HEAD}}>Due</th>
                    <th scope="col" class="{{HEAD}} text-right">Amount</th>
                    <th scope="col" class={{HEAD}}><span
                        class="sr-only"
                      >Actions</span></th>
                  </tr>
                </thead>
                <tbody>
                  {{#each this.toPay.lines as |line|}}
                    <ToPayRow @line={{line}}>
                      {{#if this.toPay.can_pay}}
                        <span class="flex flex-wrap justify-end gap-2">
                          <Button
                            @variant="secondary"
                            data-test-mark-paid={{line.bill_category.name}}
                            {{on "click" (fn this.markPaid line)}}
                          >Mark paid</Button>
                          {{#if line.bill_id}}
                            <LinkTo
                              @route="authenticated.expenses.give"
                              @query={{hash bill=line.bill_id}}
                              class={{buttonClasses "secondary"}}
                              data-test-give-to-member={{line.bill_category.name}}
                            >Give to a member</LinkTo>
                          {{/if}}
                        </span>
                      {{/if}}
                    </ToPayRow>
                  {{/each}}
                </tbody>
                <tfoot>
                  <tr
                    class="border-t-2 border-line font-semibold"
                    data-test-to-pay-total
                  >
                    <td class={{CELL}} colspan="3">Total to pay</td>
                    <td class="{{CELL}} text-right tabular-nums">{{formatTaka
                        this.toPay.total
                      }}</td>
                    <td></td>
                  </tr>
                </tfoot>
              </table>
            </ScrollBox>
          </Card>
          {{#each this.toPay.earlier as |earlier|}}
            <Card
              class="flex min-w-0 flex-col overflow-hidden"
              data-test-earlier={{earlier.month}}
            >
              <h2 class={{TITLE}}>From {{monthName earlier.month}}</h2>
              <ScrollBox>
                <table class="w-full border-collapse text-sm">
                  <tbody>
                    {{#each earlier.lines as |line|}}
                      <ToPayRow @line={{line}}>
                        {{#if this.toPay.can_pay}}
                          <span class="flex flex-wrap justify-end gap-2">
                            <Button
                              @variant="secondary"
                              data-test-mark-paid={{line.bill_category.name}}
                              {{on "click" (fn this.markPaid line)}}
                            >Mark paid</Button>
                            {{#if line.bill_id}}
                              <LinkTo
                                @route="authenticated.expenses.give"
                                @query={{hash bill=line.bill_id}}
                                class={{buttonClasses "secondary"}}
                                data-test-give-to-member={{line.bill_category.name}}
                              >Give to a member</LinkTo>
                            {{/if}}
                          </span>
                        {{/if}}
                      </ToPayRow>
                    {{/each}}
                  </tbody>
                </table>
              </ScrollBox>
              <p class="px-4 pt-1 pb-3.5 text-xs text-muted">Unpaid from
                {{monthName earlier.month}}.</p>
            </Card>
          {{/each}}
        </div>
        <div class="flex min-w-0 flex-[1_1_280px] flex-col gap-4">
          <p
            class="rounded-field bg-tag-rent px-3.5 py-3 text-sm/normal text-tag-rent-ink"
          >Unpaid bills move into next month's Bills to pay when the month
            closes. A bill still on its estimate shows
            <Tag @tone="amber">Estimated</Tag>.</p>
        </div>
      </div>
    {{/if}}
    {{#if this.paying}}
      <MarkPaidDialog
        @line={{this.paying}}
        @contacts={{@contacts}}
        @onClose={{this.closePaying}}
      />
    {{/if}}
  </template>
}
