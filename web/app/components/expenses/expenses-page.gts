import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { array, fn, hash } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { LinkTo } from '@ember/routing';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type BillsService from '../../services/bills';
import type { Bill } from '../../services/bills';
import type EntriesService from '../../services/entries';
import type {
  EntriesMonth,
  Entry,
  EntryRow,
  MonthSummary,
} from '../../services/entries';
import type SessionService from '../../services/session';
import { ApiError } from '../../utils/api-error';
import { linesLeft, nowOursText } from '../../utils/bills';
import { dayMonth } from '../../utils/dates';
import {
  billNote,
  expenseName,
  expenseType,
  notCountedText,
  paidFromText,
  rowsOn,
  SOURCE_FILTERS,
  type EntryFilters,
} from '../../utils/entries';
import { formatTaka } from '../../utils/money';
import { byName, firstName } from '../../utils/names';
import { onOwnControl } from '../../utils/rows';
import { eq } from '../../utils/template';
import StatCard from '../home/stat-card';
import Button, { buttonClasses } from '../ui/button';
import Card from '../ui/card';
import FormError from '../ui/form-error';
import MonthHeader from '../layout/month-header';
import ScrollBox from '../ui/scroll-box';
import Select, { type SelectOption } from '../ui/select';
import Tag from '../ui/tag';
import AddExpenseDialog from './add-expense-dialog';
import EntryActions from './entry-actions';
import EntryStatus from './entry-status';
import ExpensesTabs from './expenses-tabs';
import ToPayTab from './to-pay-tab';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-1.5 text-left whitespace-nowrap';
/** The toolbar's drop-downs: 40px, as the design's filters. */
const FILTER = 'h-10! w-auto! text-sm!';

const STATUSES: SelectOption[] = [
  { value: '', label: 'Any status' },
  { value: 'waiting', label: 'Waiting' },
  { value: 'confirmed', label: 'Confirmed' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'withdrawn', label: 'Withdrawn' },
];

/** Groceries one member recorded for another, who paid (B31). */
const addedByOther = (entry: EntryRow): boolean =>
  entry.created_by !== entry.member.name;

const payerOf = ({ member }: EntryRow) => member;

/** Whether it counts in no total, now or later: its amount is struck through. */
const neverCounts = ({ status }: EntryRow): boolean =>
  status === 'rejected' || status === 'withdrawn';

/** What Expenses reads itself: a filter's rows, or more of those on screen. */
type Read = 'filtered' | 'more';

/** Said by the filters, or by Show more. */
const COULDNT_READ = "Couldn't load the expenses. Try again.";

/** The address without Add expense. */
const CLOSED = { add: null, bill: null, name: null, from: null };

interface ExpensesPageSignature {
  Args: {
    /** The tab on screen, from the address. */
    tab: string;
    /** The month asked for: none for this month. */
    month?: string;
    /** What Add expense is open on, from the address; none is closed. */
    add?: string | null;
    /** The bill to pay it is open on, from the address. */
    bill?: string | null;
    /** The words of the bill it is open on, from the address. */
    name?: string | null;
    /** The money it opened from, from the address. */
    from?: string | null;
  };
}

/**
 * Expenses (colivo-design/web/WebExpenses.html; Phase 5, B52): the money
 * that left the home in a month, groceries and bills paid, latest first,
 * with + Add expense (B54).
 */
export default class ExpensesPage extends Component<ExpensesPageSignature> {
  @service declare bills: BillsService;
  @service declare entries: EntriesService;
  @service declare router: RouterService;
  @service declare session: SessionService;

  readonly sources = SOURCE_FILTERS;
  readonly statuses = STATUSES;

  /** What Add expense last saved here, in words. */
  @tracked saved = '';
  /** The last read that failed, and the rows on screen as it was asked. */
  @tracked private failed: { what: Read; over: EntriesMonth | null } | null =
    null;
  @tracked readsMore = false;

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  /** To pay lists bills (B60); the other tabs list what was spent. */
  get showsToPay(): boolean {
    return this.args.tab === 'to-pay';
  }

  /**
   * What is left to pay, for the card and the tab: as the month's cards say,
   * or its bills to pay once those are read (B74).
   */
  get stillToPay(): MonthSummary['to_pay'] {
    const { summary } = this.entries;
    const { toPay } = this.bills;
    if (toPay && toPay.month === summary?.month) {
      return { total: toPay.total, count: linesLeft(toPay).length };
    }
    return summary?.to_pay ?? { total: '0', count: 0 };
  }

  /** The filters chosen, kept while Expenses is open (Phase 5, B83). */
  get filters(): EntryFilters {
    return this.entries.asked;
  }

  /**
   * What the month spent, as the server says (B53); with a filter on, what
   * the expenses it keeps come to (B80). To pay has no filters.
   */
  get spent(): MonthSummary['spent'] {
    const { cards, summary } = this.entries;
    const shown = this.showsToPay ? summary : cards;
    return shown?.spent ?? { total: '0', groceries: '0', bills: '0' };
  }

  /** Why what the filters keep isn't counted, if it isn't (B81). */
  get notCounted(): string | undefined {
    return this.showsToPay ? undefined : notCountedText(this.filters.status);
  }

  /** What was spent, and what is still to pay (B53). */
  get cards(): Array<{
    is: string;
    label: string;
    value: string;
    note: string;
  }> {
    const { spent, notCounted } = this;
    return [
      {
        is: 'total',
        label: 'Spent this month',
        value: formatTaka(spent.total),
        note: notCounted ?? 'Confirmed only',
      },
      {
        is: 'groceries',
        label: 'Groceries',
        value: formatTaka(spent.groceries),
        note: notCounted ?? 'Counts in the cost per meal',
      },
      {
        is: 'bills',
        label: 'Bills and household',
        value: formatTaka(spent.bills),
        note: notCounted ?? 'Rent, utilities, things for the home',
      },
      {
        is: 'to-pay',
        label: 'Still to pay',
        value: formatTaka(this.stillToPay.total),
        note: 'Not an expense until it is paid',
      },
    ];
  }

  /** The month's groceries and bills paid, as far as they are loaded. */
  get expenses(): EntryRow[] {
    return this.entries.month?.entries ?? [];
  }

  /**
   * Those of the tab on screen that the filters keep: the server chose them,
   * and one decided since leaves at once (Phase 5, B88).
   */
  get rows(): EntryRow[] {
    return rowsOn(this.args.tab, this.expenses, this.filters);
  }

  /**
   * Who paid: everyone, me, then each other payer of the month A to Z, one
   * just saved included.
   */
  get payers(): SelectOption[] {
    const others = new Map<string, string>();
    const paid = this.entries.summary?.payers ?? [];
    for (const { id, name } of [...paid, ...this.expenses.map(payerOf)]) {
      if (id !== this.myId) others.set(id, name);
    }
    return [
      { value: '', label: 'Everyone' },
      { value: this.myId, label: 'Me' },
      ...byName([...others].map(([id, name]) => ({ id, name }))).map(
        ({ id, name }) => ({ value: id, label: name }),
      ),
    ];
  }

  /** What couldn't be read, said until other rows are on screen. */
  get couldntRead(): Read | undefined {
    const { failed } = this;
    return failed?.over === this.entries.month ? failed?.what : undefined;
  }

  @action async filterBy(
    filter: keyof EntryFilters,
    value: string,
  ): Promise<void> {
    await this.read('filtered', () => this.entries.filterBy(filter, value));
  }

  @action async showMore(): Promise<void> {
    this.readsMore = true;
    await this.read('more', () => this.entries.showMore());
    this.readsMore = false;
  }

  /** Read what was asked for, or say that it can't be. */
  private async read(what: Read, ask: () => Promise<void>): Promise<void> {
    const over = this.entries.month;
    this.failed = null;
    try {
      await ask();
    } catch (error) {
      if (!(error instanceof ApiError)) throw error;
      this.failed = { what, over };
    }
  }

  paidFrom = (entry: EntryRow): string => paidFromText(entry, this.myId);

  /** A click on a row opens its entry, unless on its own buttons (B46). */
  @action openEntry(entry: EntryRow, event: Event): void {
    if (onOwnControl(event)) return;
    this.router.transitionTo('authenticated.expenses.entry', entry.id);
  }

  /** Add expense closed: the address no longer says it is open. */
  @action closeForm(): void {
    this.router.transitionTo({ queryParams: CLOSED });
  }

  /** Add expense closed, on the tab where what was saved is. */
  private closeOnto(tab: string): void {
    this.router.transitionTo({ queryParams: { ...CLOSED, tab } });
  }

  /** An expense saved: say so, and show it among them all. */
  @action expenseSaved(entry: Entry, newBill?: string): void {
    const what = `${expenseName(entry)} ${formatTaka(entry.amount)}`;
    this.saved = `${what} is saved.${nowOursText(newBill)}`;
    this.closeOnto('all');
  }

  /** A bill added, not paid yet: it waits on To pay. */
  @action billAdded(bill: Bill, newBill?: string): void {
    const what = `${bill.name} ${formatTaka(bill.amount)}`;
    this.saved = `${what} is on To pay.${nowOursText(newBill)}`;
    // Adding it read the bills to pay; if To pay is open, it shows them.
    this.bills.justRead = !this.showsToPay;
    this.closeOnto('to-pay');
  }

  <template>
    <MonthHeader
      @title="Expenses"
      @eyebrow="Money that has left the home"
      @month={{@month}}
      data-test-expenses-month
    >
      <LinkTo
        @route="authenticated.expenses.index"
        @query={{hash add="groceries"}}
        class={{(buttonClasses)}}
        data-test-add-expense
      >+ Add expense</LinkTo>
    </MonthHeader>
    <p
      role="status"
      class="rounded-field bg-primary-tint px-3.5 py-2.5 text-sm font-medium text-primary empty:hidden"
      data-test-saved
    >{{this.saved}}</p>
    <section aria-label="This month" class="flex flex-wrap gap-3">
      {{#each this.cards as |card|}}
        <StatCard
          @label={{card.label}}
          @value={{card.value}}
          @note={{card.note}}
          data-test-spent={{card.is}}
        />
      {{/each}}
    </section>
    <div class="flex flex-wrap items-center gap-2">
      <ExpensesTabs @current={{@tab}} @toPay={{this.stillToPay.count}} />
      {{#unless this.showsToPay}}
        <Select
          aria-label="Who paid"
          class={{FILTER}}
          @options={{this.payers}}
          @value={{this.filters.member}}
          @onChange={{fn this.filterBy "member"}}
          data-test-filter-member
        />
        <Select
          aria-label="Paid from"
          class={{FILTER}}
          @options={{this.sources}}
          @value={{this.filters.source}}
          @onChange={{fn this.filterBy "source"}}
          data-test-filter-source
        />
        <Select
          aria-label="Status"
          class={{FILTER}}
          @options={{this.statuses}}
          @value={{this.filters.status}}
          @onChange={{fn this.filterBy "status"}}
          data-test-filter-status
        />
      {{/unless}}
    </div>
    {{#if (eq this.couldntRead "filtered")}}
      <FormError data-test-couldnt-read>{{COULDNT_READ}}</FormError>
    {{/if}}
    {{#if this.showsToPay}}
      {{! Another month opens To pay again, on that month's bills. }}
      {{#each (array @month) key="@identity" as |month|}}
        <ToPayTab @month={{month}} />
      {{/each}}
    {{else}}
      <Card class="flex min-w-0 flex-col overflow-hidden">
        <ScrollBox>
          <table
            class="w-full border-collapse text-sm tabular-nums"
            data-test-expenses-table
          >
            <thead>
              <tr>
                <th scope="col" class={{HEAD}}>Date</th>
                <th scope="col" class={{HEAD}}>What</th>
                <th scope="col" class={{HEAD}}>Type</th>
                <th scope="col" class={{HEAD}}>Who paid</th>
                <th scope="col" class={{HEAD}}>Paid from</th>
                <th scope="col" class="{{HEAD}} text-right">Amount</th>
                <th scope="col" class={{HEAD}}>Status</th>
              </tr>
            </thead>
            <tbody>
              {{#each this.rows as |entry|}}
                {{! The name is the link, for keyboards and screen readers. }}
                {{! template-lint-disable no-invalid-interactive }}
                <tr
                  class="cursor-pointer border-t border-divider hover:bg-page"
                  data-test-entry={{entry.id}}
                  {{on "click" (fn this.openEntry entry)}}
                >
                  <td class={{CELL}}>{{dayMonth entry.occurred_on}}</td>
                  <td class="{{CELL}} whitespace-normal"><LinkTo
                      @route="authenticated.expenses.entry"
                      @model={{entry.id}}
                      class="hover:underline"
                      data-test-entry-link
                    >{{expenseName entry}}</LinkTo>
                    {{#let (billNote entry) as |note|}}
                      {{#if note}}
                        <span
                          class="block text-xs text-muted"
                          data-test-entry-note
                        >{{note}}</span>
                      {{/if}}
                    {{/let}}</td>
                  <td class={{CELL}}>
                    {{#let (expenseType entry) as |type|}}
                      <Tag @tone={{type.tone}}>{{type.label}}</Tag>
                    {{/let}}
                  </td>
                  <td class={{CELL}} data-test-who-paid>
                    {{firstName entry.member.name}}
                    {{#if (addedByOther entry)}}
                      <span class="block text-xs text-muted">added by
                        {{firstName entry.created_by}}</span>
                    {{/if}}
                  </td>
                  <td class={{CELL}}>{{this.paidFrom entry}}</td>
                  <td class="{{CELL}} text-right">
                    {{#if (neverCounts entry)}}
                      <s class="text-muted" data-test-not-counted>{{formatTaka
                          entry.amount
                        }}</s>
                    {{else}}
                      {{formatTaka entry.amount}}
                    {{/if}}
                  </td>
                  <td class={{CELL}}>
                    <span class="flex flex-col items-start gap-1.5">
                      <EntryStatus @entry={{entry}} />
                      <EntryActions @entry={{entry}} />
                    </span>
                  </td>
                </tr>
              {{/each}}
            </tbody>
          </table>
        </ScrollBox>
      </Card>
      {{#if this.entries.month.next_cursor}}
        <div class="flex flex-col items-center gap-2">
          <Button
            @variant="secondary"
            disabled={{this.readsMore}}
            {{on "click" this.showMore}}
            data-test-show-more
          >{{if this.readsMore "Loading…" "Show more"}}</Button>
          {{#if (eq this.couldntRead "more")}}
            <FormError data-test-couldnt-read>{{COULDNT_READ}}</FormError>
          {{/if}}
        </div>
      {{/if}}
    {{/if}}
    {{#if @add}}
      <AddExpenseDialog
        @kind={{@add}}
        @bill={{@bill}}
        @name={{@name}}
        @from={{@from}}
        @onClose={{this.closeForm}}
        @onSaved={{this.expenseSaved}}
        @onAdded={{this.billAdded}}
      />
    {{/if}}
  </template>
}
