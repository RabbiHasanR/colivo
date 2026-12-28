import Component from '@glimmer/component';
import { service } from '@ember/service';
import type BillsService from '../../services/bills';
import type { BillsToPay, ToPayLine } from '../../services/bills';
import type SessionService from '../../services/session';
import { formatTaka } from '../../utils/money';
import { monthName } from '../../utils/months';
import ToPayRow from '../bills/to-pay-row';
import Card from '../ui/card';
import LoadingCard from '../ui/loading-card';
import ScrollBox from '../ui/scroll-box';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-2.5 text-left align-top';

interface ToPayTabSignature {
  Args: {
    /** The month asked for: none for this month. */
    month?: string;
  };
}

/**
 * Expenses → To pay (colivo-design/web/WebBillsToPay.html; Phase 5, B60):
 * what the home still owes in a month, then from earlier months, their
 * total, and how much the home fund is short by (B15), all as the server
 * works them out (B13). It reads them each time it opens, as anyone may
 * have paid one meanwhile (B74).
 */
export default class ToPayTab extends Component<ToPayTabSignature> {
  @service declare bills: BillsService;
  @service declare session: SessionService;

  get toPay(): BillsToPay | null {
    return this.bills.toPay;
  }

  read = (): Promise<BillsToPay> => this.bills.toPayIn(this.args.month);

  show = (toPay: BillsToPay): void =>
    this.bills.showToPay(toPay, this.args.month);

  /**
   * The owner and managers record any bill paid, and whoever holds home
   * fund cash an entered one: an Estimated line is added as a bill first,
   * which only the owner and managers do.
   */
  marksPaid = (line: ToPayLine): boolean =>
    this.session.isOwnerOrManager || (this.holdsFund && line.bill_id !== null);

  /**
   * Whoever holds home fund cash can give some for a bill entered, or for an
   * Estimated one of this month: the payment of an earlier one would count in
   * the month it is paid (B96).
   */
  givesMoney = (line: ToPayLine): boolean =>
    this.holdsFund &&
    (line.bill_id !== null || line.month === this.toPay?.months.at(-1));

  get holdsFund(): boolean {
    return Boolean(this.toPay?.can_pay);
  }

  <template>
    <LoadingCard @title="To pay" @load={{this.read}} @show={{this.show}}>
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
          <p class="p-3.5 text-sm text-ink-soft" data-test-free-to-spend>The
            home fund has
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
              {{#each this.toPay.earlier as |earlier|}}
                <tbody data-test-earlier={{earlier.month}}>
                  <tr class="border-t border-divider bg-page">
                    <th
                      scope="rowgroup"
                      colspan="5"
                      class="px-3.5 py-2 text-left text-[13px] font-semibold text-ink-soft"
                    >From {{monthName earlier.month}}</th>
                  </tr>
                  {{#each earlier.lines as |line|}}
                    <ToPayRow
                      @line={{line}}
                      @marksPaid={{this.marksPaid line}}
                      @givesMoney={{this.givesMoney line}}
                    />
                  {{/each}}
                </tbody>
              {{/each}}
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
      {{/if}}
    </LoadingCard>
  </template>
}
