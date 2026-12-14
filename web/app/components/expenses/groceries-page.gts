import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type RouterService from '@ember/routing/router-service';
import type EntriesService from '../../services/entries';
import type { Entry } from '../../services/entries';
import type SessionService from '../../services/session';
import type UploadsService from '../../services/uploads';
import { dayMonth } from '../../utils/dates';
import {
  filterEntries,
  paidFromText,
  type EntryFilters,
} from '../../utils/entries';
import { formatTaka } from '../../utils/money';
import { formatMonth, monthName } from '../../utils/months';
import { byName, firstName } from '../../utils/names';
import Button from '../ui/button';
import Card from '../ui/card';
import ScrollBox from '../ui/scroll-box';
import Select, { type SelectOption } from '../ui/select';
import { SEGMENT_TRACK, segmentClasses } from '../ui/segment-classes';
import AddGroceries from './add-groceries';
import EntryActions from './entry-actions';
import EntryStatus from './entry-status';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-1.5 text-left whitespace-nowrap';
/** The toolbar's drop-downs: 40px, as the design's filters. */
const FILTER = 'h-10! w-auto! text-sm!';

const SOURCES: SelectOption[] = [
  { value: '', label: 'Any source' },
  { value: 'pocket', label: 'Own pocket' },
  { value: 'grocery_fund', label: 'Grocery fund' },
];

const STATUSES: SelectOption[] = [
  { value: '', label: 'Any status' },
  { value: 'waiting', label: 'Waiting' },
  { value: 'confirmed', label: 'Confirmed' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'withdrawn', label: 'Withdrawn' },
];

interface GroceriesPageSignature {
  Args: {
    /** The home's current members, for the owner's and managers' Bought by. */
    members?: Array<{ id: string; name: string }>;
    /** Who holds the grocery fund's cash, for Add groceries (B19). */
    holders?: Array<{ id: string; cash: string }>;
  };
}

/**
 * Expenses · Groceries (colivo-design/web/WebExpenses.html): a month's
 * groceries, latest first, filtered on the page, with the month's confirmed
 * total (B6), and the Add groceries form (B1, B2).
 */
export default class GroceriesPage extends Component<GroceriesPageSignature> {
  @service declare entries: EntriesService;
  @service declare router: RouterService;
  @service declare session: SessionService;
  @service declare uploads: UploadsService;

  readonly sources = SOURCES;
  readonly statuses = STATUSES;
  readonly tabClasses = segmentClasses(true);
  readonly tabTrack = SEGMENT_TRACK;

  @tracked filters: EntryFilters = { member: '', source: '', status: '' };

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  get monthOptions(): SelectOption[] {
    return (this.entries.month?.months ?? []).map((value) => ({
      value,
      label: formatMonth(value),
    }));
  }

  get monthName(): string {
    const month = this.entries.month?.month;
    return month ? monthName(month) : '';
  }

  /** The month's groceries: money put in shows on the Grocery fund tab. */
  get groceries(): Entry[] {
    return (this.entries.month?.entries ?? []).filter(
      (entry) => entry.kind === 'grocery',
    );
  }

  /** Everyone, then each buyer in the month A to Z. */
  get buyers(): SelectOption[] {
    const seen = new Map<string, string>();
    for (const entry of this.groceries) {
      seen.set(entry.member.id, entry.member.name);
    }
    const members = byName([...seen].map(([id, name]) => ({ id, name }))).map(
      ({ id, name }) => ({ value: id, label: name }),
    );
    return [{ value: '', label: 'Everyone' }, ...members];
  }

  get rows(): Entry[] {
    return filterEntries(this.groceries, this.filters);
  }

  paidFrom = (entry: Entry): string => paidFromText(entry, this.myId);

  /** Open an entry's receipt in a new tab (B7). */
  @action async openReceipt(id: string): Promise<void> {
    await this.uploads.open(id);
  }

  @action chooseMonth(month: string): void {
    void this.router.transitionTo('authenticated.expenses', {
      queryParams: { month },
    });
  }

  @action filterBy(field: keyof EntryFilters, value: string): void {
    this.filters = { ...this.filters, [field]: value };
  }

  @action byMember(value: string): void {
    this.filterBy('member', value);
  }

  @action bySource(value: string): void {
    this.filterBy('source', value);
  }

  @action byStatus(value: string): void {
    this.filterBy('status', value);
  }

  <template>
    <header class="flex flex-wrap items-end justify-between gap-3">
      <div class="flex flex-col gap-1">
        <p class="text-[13px] text-muted">Groceries, bills and the grocery fund</p>
        <h1 class="text-3xl font-semibold">Expenses</h1>
      </div>
      {{#if this.entries.month}}
        <Select
          aria-label="Month"
          class="h-10! w-auto! text-sm! font-medium"
          @options={{this.monthOptions}}
          @value={{this.entries.month.month}}
          @onChange={{this.chooseMonth}}
          data-test-expenses-month
        />
      {{/if}}
    </header>
    <div class="flex flex-wrap items-center gap-2">
      <nav aria-label="Expenses" class="inline-flex {{this.tabTrack}}">
        <span class={{this.tabClasses}} aria-current="page">Groceries</span>
      </nav>
      <div class="flex flex-wrap gap-2">
        <Select
          aria-label="Bought by"
          class={{FILTER}}
          @options={{this.buyers}}
          @value={{this.filters.member}}
          @onChange={{this.byMember}}
          data-test-filter-member
        />
        <Select
          aria-label="Paid from"
          class={{FILTER}}
          @options={{this.sources}}
          @value={{this.filters.source}}
          @onChange={{this.bySource}}
          data-test-filter-source
        />
        <Select
          aria-label="Status"
          class={{FILTER}}
          @options={{this.statuses}}
          @value={{this.filters.status}}
          @onChange={{this.byStatus}}
          data-test-filter-status
        />
      </div>
    </div>
    <div class="flex flex-wrap items-start gap-4">
      <div class="flex min-w-0 flex-[999_1_640px] flex-col gap-3">
        <Card class="flex min-w-0 flex-col overflow-hidden">
          <h2 class="px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold">
            Groceries ·
            {{this.monthName}}
          </h2>
          <ScrollBox>
            <table
              class="w-full border-collapse text-sm tabular-nums"
              data-test-groceries-table
            >
              <thead>
                <tr>
                  <th scope="col" class={{HEAD}}>Date</th>
                  <th scope="col" class={{HEAD}}>Items</th>
                  <th scope="col" class={{HEAD}}>By</th>
                  <th scope="col" class={{HEAD}}>Paid from</th>
                  <th scope="col" class="{{HEAD}} text-right">Amount</th>
                  <th scope="col" class={{HEAD}}>Status</th>
                  <th scope="col" class={{HEAD}}><span
                      class="sr-only"
                    >Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {{#each this.rows as |entry|}}
                  <tr
                    class="border-t border-divider"
                    data-test-entry={{entry.id}}
                  >
                    <td class={{CELL}}>{{dayMonth entry.occurred_on}}</td>
                    <td class="{{CELL}} whitespace-normal">{{entry.note}}</td>
                    <td class={{CELL}}>{{firstName entry.member.name}}</td>
                    <td class={{CELL}}>{{this.paidFrom entry}}</td>
                    <td class="{{CELL}} text-right">{{formatTaka
                        entry.amount
                      }}</td>
                    <td class={{CELL}}>
                      <span class="flex flex-col items-start gap-1.5">
                        <EntryStatus @entry={{entry}} />
                        <EntryActions @entry={{entry}} />
                      </span>
                    </td>
                    <td class="{{CELL}} text-right">
                      <span class="flex items-center justify-end">
                        {{#if entry.receipt_id}}
                          <Button
                            @variant="link"
                            data-test-open-receipt={{entry.id}}
                            {{on
                              "click"
                              (fn this.openReceipt entry.receipt_id)
                            }}
                          >Open</Button>
                        {{/if}}
                      </span>
                    </td>
                  </tr>
                {{/each}}
              </tbody>
              {{#if this.entries.month}}
                <tfoot>
                  <tr
                    class="border-t-2 border-line font-semibold"
                    data-test-entries-total
                  >
                    <td></td>
                    <td class={{CELL}} colspan="3">{{this.monthName}} total</td>
                    <td class="{{CELL}} text-right">{{formatTaka
                        this.entries.month.total
                      }}</td>
                    <td colspan="2"></td>
                  </tr>
                </tfoot>
              {{/if}}
            </table>
          </ScrollBox>
        </Card>
      </div>
      <div class="flex min-w-0 flex-[1_1_320px] flex-col gap-4">
        <AddGroceries @members={{@members}} @holders={{@holders}} />
      </div>
    </div>
  </template>
}
