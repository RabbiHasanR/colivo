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
import { nowOursText } from '../../utils/bills';
import { dayMonth } from '../../utils/dates';
import {
  billNote,
  changesBills,
  expenseName,
  expenseType,
  notCountedText,
  paidFromText,
  rowsOn,
  sourceFilters,
  splitText,
  type EntryFilters,
} from '../../utils/entries';
import type { NamedFund } from '../../utils/funds';
import { formatTaka } from '../../utils/money';
import { monthOf } from '../../utils/months';
import { personOptions, firstName } from '../../utils/names';
import { onOwnControl } from '../../utils/rows';
import StatCard from '../home/stat-card';
import { buttonClasses } from '../ui/button';
import Card from '../ui/card';
import FormError from '../ui/form-error';
import MonthHeader from '../layout/month-header';
import ScrollBox from '../ui/scroll-box';
import Select, { type SelectOption } from '../ui/select';
import ShowMore from '../ui/show-more';
import Tag from '../ui/tag';
import AddExpenseDialog from './add-expense-dialog';
import EntryActions from './entry-actions';
import EntryStatus from './entry-status';
import ExpensesTabs from './expenses-tabs';
import PartState, { type Part } from './part-state';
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

type SaidOnItsRow = 'money_back' | 'pending_correction';

/** Who paid an expense, and from where: its parts, or itself (B167). */
const partsOf = (entry: EntryRow): ReadonlyArray<Omit<Part, SaidOnItsRow>> =>
  entry.split?.parts ?? [entry];

/** Who paid it: "Maruf, Hijam". */
const payersText = (entry: EntryRow): string => {
  const names = partsOf(entry).map(({ member }) => firstName(member.name));
  return [...new Set(names)].join(', ');
};

/** An expense's amount; "৳50 of ৳150" when the filters keep some (B168). */
const amountText = ({ amount, split }: EntryRow): string => {
  if (!split) return formatTaka(amount);
  const all = formatTaka(split.amount);
  return Number(split.kept) === Number(split.amount)
    ? all
    : `${formatTaka(split.kept)} of ${all}`;
};

/** A row's status: a part's return or correction is said on its own line. */
const ofTheWhole = (entry: EntryRow): EntryRow =>
  entry.split
    ? { ...entry, money_back: null, pending_correction: null }
    : entry;

/** Whether it counts in no total, now or later: its amount is struck through. */
const neverCounts = ({ status }: EntryRow): boolean =>
  status === 'rejected' || status === 'withdrawn';

/** Said by the filters, or by the end of the list. */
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

  readonly statuses = STATUSES;

  /** What Add expense last saved here, in words. */
  @tracked saved = '';
  /** The expense it says is saved; none for a bill not paid yet. */
  @tracked private savedExpense: Entry | null = null;
  /** The rows opened to their parts, by their entry's id (B167). */
  @tracked private openRows: readonly string[] = [];
  /** How many times To pay opened anew, over a list it couldn't renew. */
  @tracked private toPayOpenings = 0;
  /** A filter's read failed, over these rows on screen. */
  @tracked private failed: { over: EntriesMonth | null } | null = null;

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  /** To pay lists bills (B60); the other tabs list what was spent. */
  get showsToPay(): boolean {
    return this.args.tab === 'to-pay';
  }

  /**
   * What the month has left to pay, for the card and the tab, whatever the
   * filters (B74).
   */
  get stillToPay(): MonthSummary['to_pay'] {
    return this.entries.summary?.to_pay ?? { total: '0', count: 0 };
  }

  /** What To pay is open for: another opens it again, on the month's bills. */
  get toPayKey(): string {
    return `${this.args.month ?? ''}#${this.toPayOpenings}`;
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
    const { spent, summary } = this.entries;
    const shown = this.showsToPay ? summary?.spent : spent;
    return shown ?? { total: '0', groceries: '0', bills: '0' };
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

  /** Everyone who paid in the month, one just saved and one chosen included. */
  get payers(): SelectOption[] {
    const paid = this.entries.summary?.payers ?? [];
    const listed = this.expenses.flatMap(partsOf).map(({ member }) => member);
    const chosen = this.entries.chosenPerson(this.filters.member);
    return personOptions([...paid, ...listed, ...chosen], this.myId);
  }

  /**
   * The funds that paid one of the month's expenses, that of one just saved
   * and one chosen included (Phase 5, B148).
   */
  get paidByFunds(): NamedFund[] {
    const held = this.expenses
      .flatMap(partsOf)
      .filter((each) => each.shared_from === 'held');
    return [
      ...(this.entries.summary?.funds ?? []),
      ...held.flatMap(({ fund }) => (fund ? [fund] : [])),
      ...this.entries.chosenFund(this.filters.source),
    ];
  }

  get sources(): SelectOption[] {
    return sourceFilters(this.paidByFunds);
  }

  /** A filter couldn't be read, said until other rows are on screen. */
  get couldntFilter(): boolean {
    return this.failed !== null && this.failed.over === this.entries.month;
  }

  @action async filterBy(
    filter: keyof EntryFilters,
    value: string,
  ): Promise<void> {
    const over = this.entries.month;
    this.failed = null;
    try {
      await this.entries.filterBy(filter, value);
    } catch (error) {
      if (!(error instanceof ApiError)) throw error;
      this.failed = { over };
    }
  }

  @action async choosePayer(id: string): Promise<void> {
    const chosen = this.payers.find(({ value }) => value === id);
    if (chosen) this.entries.rememberChosen(chosen);
    await this.filterBy('member', id);
  }

  @action async chooseSource(source: string): Promise<void> {
    const chosen = this.paidByFunds.find(({ id }) => id === source);
    if (chosen) this.entries.rememberFund(chosen);
    await this.filterBy('source', source);
  }

  showMore = (): Promise<void> => this.entries.showMore();

  /** Where it was paid from: "My pocket, Grocery fund" for one in parts. */
  paidFrom = (entry: EntryRow): string => {
    const sources = partsOf(entry).map((each) => paidFromText(each, this.myId));
    return [...new Set(sources)].join(', ');
  };

  partPaidFrom = (part: Part): string => paidFromText(part, this.myId);

  isOpen = (entry: EntryRow): boolean => this.openRows.includes(entry.id);

  /** Show an expense's parts under its row, or hide them (B167). */
  @action toggleParts({ id }: EntryRow): void {
    this.openRows = this.openRows.includes(id)
      ? this.openRows.filter((each) => each !== id)
      : [...this.openRows, id];
  }

  /** A click on a row opens its entry, unless on its own buttons (B46). */
  @action openEntry(entry: { id: string }, event: Event): void {
    if (onOwnControl(event)) return;
    this.router.transitionTo('authenticated.expenses.entry', entry.id);
  }

  /** Add expense closed: the address no longer says it is open. */
  @action closeForm(): void {
    this.router.transitionTo({ queryParams: CLOSED });
  }

  /**
   * Whether All lists what was saved and the tab on screen doesn't: not when
   * a filter leaves it out, or it is of another month (B115).
   */
  get isInAllOnly(): boolean {
    const { savedExpense: saved } = this;
    const { summary } = this.entries;
    if (!saved || summary?.month !== monthOf(saved.occurred_on)) return false;
    const isOn = (tab: string) => rowsOn(tab, [saved], this.filters).length > 0;
    return isOn('all') && (this.showsToPay || !isOn(this.args.tab));
  }

  /**
   * An expense saved: say so, on the tab as it is (B115). On To pay, the
   * bills are read again if it changed them (B116).
   */
  @action async expenseSaved(entry: Entry, newBill?: string): Promise<void> {
    const amount = entry.split?.amount ?? entry.amount;
    const what = `${expenseName(entry)} ${formatTaka(amount)}`;
    this.saved = `${what} is saved.${nowOursText(newBill)}`;
    this.savedExpense = entry;
    this.closeForm();
    if (this.showsToPay && changesBills(entry)) await this.readToPayAgain();
  }

  /**
   * Read the bills on To pay again; the list stays meanwhile. When they can't
   * be read, To pay opens anew and says so, as a paid one would look unpaid.
   */
  private async readToPayAgain(): Promise<void> {
    try {
      await this.bills.readToPay(this.args.month);
    } catch (error) {
      if (!(error instanceof ApiError)) throw error;
      this.toPayOpenings += 1;
    }
  }

  /**
   * A bill added, not paid yet: it waits on To pay, which reads its bills as
   * it opens, or now if it is on screen.
   */
  @action async billAdded(bill: Bill, newBill?: string): Promise<void> {
    const what = `${bill.name} ${formatTaka(bill.amount)}`;
    this.saved = `${what} is on To pay.${nowOursText(newBill)}`;
    this.savedExpense = null;
    if (this.showsToPay) await this.readToPayAgain();
    this.router.transitionTo({ queryParams: { ...CLOSED, tab: 'to-pay' } });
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
      class="rounded-field bg-primary-tint px-3.5 py-2.5 text-sm font-medium text-primary
        {{unless this.saved 'hidden'}}"
      data-test-saved
    >{{this.saved}}
      {{#if this.isInAllOnly}}
        <LinkTo
          @route="authenticated.expenses.index"
          @query={{hash tab="all"}}
          class="font-semibold whitespace-nowrap underline hover:text-primary-hover"
          data-test-see-in-all
        >See it in All</LinkTo>
      {{/if}}</p>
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
          @onChange={{this.choosePayer}}
          data-test-filter-member
        />
        <Select
          aria-label="Paid from"
          class={{FILTER}}
          @options={{this.sources}}
          @value={{this.filters.source}}
          @onChange={{this.chooseSource}}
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
    {{#if this.couldntFilter}}
      <FormError data-test-couldnt-read>{{COULDNT_READ}}</FormError>
    {{/if}}
    {{#if this.showsToPay}}
      {{#each (array this.toPayKey) key="@identity"}}
        <ToPayTab @month={{@month}} />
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
                  <td class="min-w-50 px-3.5 py-1.5 text-left"><LinkTo
                      @route="authenticated.expenses.entry"
                      @model={{entry.id}}
                      class="hover:underline"
                      data-test-entry-link
                    >{{expenseName entry}}</LinkTo>
                    {{#if entry.split}}
                      <button
                        type="button"
                        class="-my-3 inline-flex min-h-touch items-center gap-1 text-muted hover:text-ink"
                        aria-expanded={{if (this.isOpen entry) "true" "false"}}
                        {{on "click" (fn this.toggleParts entry)}}
                        data-test-show-parts
                      >·
                        {{splitText entry.split}}
                        <span aria-hidden="true">{{if
                            (this.isOpen entry)
                            "⌃"
                            "⌄"
                          }}</span></button>
                    {{/if}}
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
                    {{payersText entry}}
                    {{#if (addedByOther entry)}}
                      <span class="block text-xs text-muted">added by
                        {{firstName entry.created_by}}</span>
                    {{/if}}
                  </td>
                  <td class={{CELL}}>{{this.paidFrom entry}}</td>
                  <td class="{{CELL}} text-right" data-test-entry-amount>
                    {{#if (neverCounts entry)}}
                      <s class="text-muted" data-test-not-counted>{{amountText
                          entry
                        }}</s>
                    {{else}}
                      {{amountText entry}}
                    {{/if}}
                  </td>
                  <td class={{CELL}}>
                    <span class="flex flex-col items-start gap-1.5">
                      <EntryStatus @entry={{ofTheWhole entry}} />
                      <EntryActions @entry={{entry}} />
                    </span>
                  </td>
                </tr>
                {{#if (this.isOpen entry)}}
                  {{#each entry.split.parts as |part|}}
                    <tr
                      class="cursor-pointer bg-page/60 text-[13px] hover:bg-page"
                      data-test-part-line={{part.id}}
                      {{on "click" (fn this.openEntry part)}}
                    >
                      <td></td>
                      {{! Under the name, so a phone shows it unscrolled. }}
                      <td colspan="6" class={{CELL}}>
                        <span
                          class="flex max-w-[250px] flex-wrap items-center gap-x-3 gap-y-1 sm:max-w-none"
                        >
                          <LinkTo
                            @route="authenticated.expenses.entry"
                            @model={{part.id}}
                            class="min-w-14 hover:underline"
                          >{{firstName part.member.name}}</LinkTo>
                          <span class="min-w-26">{{this.partPaidFrom
                              part
                            }}</span>
                          <span class="font-medium">{{formatTaka
                              part.amount
                            }}</span>
                          <PartState @part={{part}} />
                        </span>
                      </td>
                    </tr>
                  {{/each}}
                {{/if}}
              {{/each}}
            </tbody>
          </table>
        </ScrollBox>
      </Card>
      {{#if this.entries.month.next_cursor}}
        <ShowMore @onMore={{this.showMore}} @error={{COULDNT_READ}} />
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
