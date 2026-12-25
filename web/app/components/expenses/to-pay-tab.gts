import Component from '@glimmer/component';
import { service } from '@ember/service';
import type BillsService from '../../services/bills';
import type { BillsToPay, ToPayLine } from '../../services/bills';
import type SessionService from '../../services/session';
import { formatTaka } from '../../utils/money';
import { monthName } from '../../utils/months';
import ToPayRow from '../bills/to-pay-row';
import Card from '../ui/card';
import ScrollBox from '../ui/scroll-box';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-2.5 text-left align-top';

/**
 * Expenses → To pay (colivo-design/web/WebBillsToPay.html; Phase 5, B60):
 * what the home still owes in a month, how much the home fund is short by
 * (B15), the unpaid bills of earlier months and the total, all as the
 * server works them out (B13).
 */
export default class ToPayTab extends Component {
  @service declare bills: BillsService;
  @service declare session: SessionService;

  get toPay(): BillsToPay | null {
    return this.bills.toPay;
  }

  /**
   * The owner and managers record any bill paid, and whoever holds home
   * fund cash an entered one: an Estimated line is added as a bill first,
   * which only the owner and managers do.
   */
  marksPaid = (line: ToPayLine): boolean =>
    this.session.isOwnerOrManager || this.givesMoney(line);

  /** Whoever holds home fund cash can give some for a bill entered. */
  givesMoney = (line: ToPayLine): boolean =>
    Boolean(this.toPay?.can_pay) && line.bill_id !== null;

  <template>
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
        <p class="max-w-md text-sm/normal text-owes-ink">Still to pay
          {{formatTaka this.toPay.total}}, free to spend
          {{formatTaka this.toPay.free_to_spend}}.</p>
      </section>
    {{/if}}
    {{#if this.toPay}}
      <Card class="flex min-w-0 flex-col overflow-hidden">
        <p class="p-3.5 text-sm text-ink-soft" data-test-free-to-spend>The home
          fund has
          {{formatTaka this.toPay.free_to_spend}}
          to spend. A bill moves to Expenses once it is paid.</p>
        <ScrollBox>
          <table class="w-full border-collapse text-sm">
            <thead>
              <tr>
                <th scope="col" class={{HEAD}}>Bill</th>
                <th scope="col" class={{HEAD}}>Type</th>
                <th scope="col" class={{HEAD}}>Due</th>
                <th scope="col" class="{{HEAD}} text-right">Left to pay</th>
                <th scope="col" class={{HEAD}}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {{#each this.toPay.lines as |line|}}
                <ToPayRow
                  @line={{line}}
                  @marksPaid={{this.marksPaid line}}
                  @givesMoney={{this.givesMoney line}}
                />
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
          <h2 class="px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold">From
            {{monthName earlier.month}}</h2>
          <ScrollBox>
            <table class="w-full border-collapse text-sm">
              <tbody>
                {{#each earlier.lines as |line|}}
                  <ToPayRow
                    @line={{line}}
                    @marksPaid={{this.marksPaid line}}
                    @givesMoney={{this.givesMoney line}}
                  />
                {{/each}}
              </tbody>
            </table>
          </ScrollBox>
        </Card>
      {{/each}}
    {{/if}}
  </template>
}
