import Component from '@glimmer/component';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { LinkTo } from '@ember/routing';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type { BillCategory } from '../../services/bill-categories';
import type BillsService from '../../services/bills';
import type { Bill } from '../../services/bills';
import type EntriesService from '../../services/entries';
import type { Entry } from '../../services/entries';
import type SessionService from '../../services/session';
import { billPaidText, billStatusText } from '../../utils/bills';
import { dayMonth } from '../../utils/dates';
import { paidFromText } from '../../utils/entries';
import { formatTaka } from '../../utils/money';
import { monthName } from '../../utils/months';
import { firstName } from '../../utils/names';
import { onOwnControl } from '../../utils/rows';
import Card from '../ui/card';
import ScrollBox from '../ui/scroll-box';
import Tag, { type TagTone } from '../ui/tag';
import EntryStatus from '../expenses/entry-status';
import ExpensesTabs from '../expenses/expenses-tabs';
import AddBill from './add-bill';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-1.5 text-left whitespace-nowrap';

const TONES: Record<Bill['status'], TagTone> = {
  not_paid: 'brown',
  part_paid: 'amber',
  paid: 'teal',
};

const toneOf = (bill: Bill): TagTone => TONES[bill.status];
const isWaiting = (bill: Bill): boolean => Number(bill.waiting) > 0;

/**
 * Expenses · Bills (colivo-design/mobile/Bazar.html's Bills tab, in
 * WebExpenses.html's Groceries layout): the month's bills the home owes,
 * with what is paid of each, then the bills paid on the spot, and the
 * month's bills total from the server (B12); Add a bill for the owner and
 * managers (B10).
 */
interface BillsTabSignature {
  Args: {
    /** The home's bills, for the owner's and managers' Add a bill (B10). */
    categories?: BillCategory[];
    /** Who may have paid a bill, and whom to (B11). */
    members?: Array<{ id: string; name: string }>;
    holders?: Array<{ id: string; name: string }>;
    contacts?: Array<{ id: string; name: string }>;
  };
}

export default class BillsTab extends Component<BillsTabSignature> {
  @service declare bills: BillsService;
  @service declare entries: EntriesService;
  @service declare router: RouterService;
  @service declare session: SessionService;

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  get monthName(): string {
    const month = this.bills.month?.month;
    return month ? monthName(month) : '';
  }

  get categories(): BillCategory[] {
    return this.args.categories ?? [];
  }

  get months(): string[] {
    return this.entries.month?.months ?? [];
  }

  get owed(): Bill[] {
    return this.bills.month?.bills ?? [];
  }

  /** Bills paid on the spot; payments toward an owed bill show on it. */
  get paidOnTheSpot(): Entry[] {
    return (this.entries.month?.entries ?? []).filter(
      (entry) => entry.kind === 'bill' && !entry.bill,
    );
  }

  paidFrom = (entry: Entry): string => paidFromText(entry, this.myId);

  /** A click on a row opens its bill page, unless on its own controls. */
  @action openBill(bill: Bill, event: Event): void {
    if (onOwnControl(event)) return;
    this.router.transitionTo('authenticated.expenses.bill', bill.id);
  }

  /** A click on a bill paid on the spot opens its entry page. */
  @action openEntry(entry: Entry, event: Event): void {
    if (onOwnControl(event)) return;
    this.router.transitionTo('authenticated.expenses.entry', entry.id);
  }

  <template>
    <ExpensesTabs @current="bills" />
    <div class="flex flex-wrap items-start gap-4">
      <div class="flex min-w-0 flex-[999_1_640px] flex-col gap-3">
        <Card class="flex min-w-0 flex-col overflow-hidden">
          <h2 class="px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold">
            Bills ·
            {{this.monthName}}
          </h2>
          <ScrollBox>
            <table
              class="w-full border-collapse text-sm tabular-nums"
              data-test-bills-table
            >
              <thead>
                <tr>
                  <th scope="col" class={{HEAD}}>Date</th>
                  <th scope="col" class={{HEAD}}>Bill</th>
                  <th scope="col" class={{HEAD}}>Paid by</th>
                  <th scope="col" class={{HEAD}}>Paid from</th>
                  <th scope="col" class="{{HEAD}} text-right">Amount</th>
                  <th scope="col" class={{HEAD}}>Status</th>
                </tr>
              </thead>
              <tbody>
                {{#each this.owed as |bill|}}
                  {{! The name is the link, for keyboards and screen readers. }}
                  {{! template-lint-disable no-invalid-interactive }}
                  <tr
                    class="cursor-pointer border-t border-divider hover:bg-page"
                    data-test-bill={{bill.id}}
                    {{on "click" (fn this.openBill bill)}}
                  >
                    <td class={{CELL}}>{{if
                        bill.due_on
                        (dayMonth bill.due_on)
                        "—"
                      }}</td>
                    <td class="{{CELL}} whitespace-normal">
                      <span class="flex flex-col">
                        <LinkTo
                          @route="authenticated.expenses.bill"
                          @model={{bill.id}}
                          class="hover:underline"
                          data-test-bill-link
                        >{{bill.bill_category.name}}</LinkTo>
                        {{#if bill.note}}
                          <span class="text-xs text-muted">{{bill.note}}</span>
                        {{/if}}
                      </span>
                    </td>
                    <td class="{{CELL}} text-muted" colspan="2">{{billPaidText
                        bill
                      }}</td>
                    <td class="{{CELL}} text-right">{{formatTaka
                        bill.amount
                      }}</td>
                    <td class={{CELL}}>
                      <span class="flex flex-col items-start gap-1">
                        <Tag
                          @tone={{toneOf bill}}
                          data-test-bill-status
                        >{{billStatusText bill.status}}</Tag>
                        {{#if (isWaiting bill)}}
                          <span
                            class="text-xs text-muted"
                            data-test-bill-waiting
                          >Payment waiting</span>
                        {{/if}}
                      </span>
                    </td>
                  </tr>
                {{/each}}
                {{#each this.paidOnTheSpot as |entry|}}
                  {{! template-lint-disable no-invalid-interactive }}
                  <tr
                    class="cursor-pointer border-t border-divider hover:bg-page"
                    data-test-entry={{entry.id}}
                    {{on "click" (fn this.openEntry entry)}}
                  >
                    <td class={{CELL}}>{{dayMonth entry.occurred_on}}</td>
                    <td class="{{CELL}} whitespace-normal">
                      <span class="flex flex-col">
                        <LinkTo
                          @route="authenticated.expenses.entry"
                          @model={{entry.id}}
                          class="hover:underline"
                          data-test-entry-link
                        >{{entry.bill_category.name}}</LinkTo>
                        {{#if entry.note}}
                          <span class="text-xs text-muted">{{entry.note}}</span>
                        {{/if}}
                      </span>
                    </td>
                    <td class={{CELL}}>{{firstName entry.member.name}}</td>
                    <td class={{CELL}}>{{this.paidFrom entry}}</td>
                    <td class="{{CELL}} text-right">{{formatTaka
                        entry.amount
                      }}</td>
                    <td class={{CELL}}><EntryStatus @entry={{entry}} /></td>
                  </tr>
                {{/each}}
              </tbody>
              {{#if this.bills.month}}
                <tfoot>
                  <tr
                    class="border-t-2 border-line font-semibold"
                    data-test-bills-total
                  >
                    <td></td>
                    <td class={{CELL}} colspan="3">{{this.monthName}} total</td>
                    <td class="{{CELL}} text-right">{{formatTaka
                        this.bills.month.total
                      }}</td>
                    <td></td>
                  </tr>
                </tfoot>
              {{/if}}
            </table>
          </ScrollBox>
        </Card>
      </div>
      {{#if this.session.isOwnerOrManager}}
        {{#if this.bills.month}}
          <div class="flex min-w-0 flex-[1_1_320px] flex-col gap-4">
            <Card class="flex min-w-0 flex-col" aria-label="Add a bill">
              <h2
                class="px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold"
              >Add a bill</h2>
              <div class="px-4 pt-1 pb-4">
                <AddBill
                  @categories={{this.categories}}
                  @months={{this.months}}
                  @month={{this.bills.month.month}}
                  @members={{@members}}
                  @holders={{@holders}}
                  @contacts={{@contacts}}
                />
              </div>
            </Card>
          </div>
        {{/if}}
      {{/if}}
    </div>
  </template>
}
