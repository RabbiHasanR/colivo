import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import {
  confirmEntry,
  correctEntry,
  deleteEntry,
  editEntry,
  FUND_TOTALS,
  getChoices,
  getEntries,
  getEntry,
  getEntryUpdates,
  getMoves,
  getSpendable,
  getSummary,
  getWaitingEntries,
  PART_OF_MONTH,
  rejectEntry,
  saveBillPayment,
  saveFundIn,
  saveGive,
  saveGroceries,
  saveHandover,
  saveRefund,
  saveReturn,
  withdrawEntry,
  type BillPaymentFields,
  type Choices,
  type CorrectionFields,
  type EntriesMonth,
  type DeleteFields,
  type Entry,
  type EntryRow,
  type FundTotals,
  type BillPaymentEditFields,
  type FundInEditFields,
  type FundInFields,
  type GiveFields,
  type GroceryEditFields,
  type GroceryFields,
  type ExpensesQuery,
  type HandoverFields,
  type WhoCanPay,
  type MonthSummary,
  type MovesMonth,
  type MovesQuery,
  type RefundFields,
  type RejectFields,
  type ReturnFields,
  type SavedEntry,
} from '../data/builders/entries';
import type { Doc } from '../data/builders/request';
import { ApiError } from '../utils/api-error';
import {
  NO_FILTERS,
  changesBills,
  isCorrection,
  kindOn,
  sourceQuery,
  placeOf,
  rowsOn,
  type EntryFilters,
} from '../utils/entries';
import { linesLeft } from '../utils/bills';
import type { NamedFund } from '../utils/funds';
import { monthOf } from '../utils/months';
import {
  EVERY_MOVE,
  isMove,
  keptMoves,
  type MoveFilters,
} from '../utils/moves';
import type BillsService from './bills';
import type ContactsService from './contacts';
import type { BillsToPay } from './bills';
import type FundsService from './funds';
import type HomeSummaryService from './home-summary';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  BillPaymentEditFields,
  BillPaymentFields,
  Choices,
  CorrectionFields,
  DeleteFields,
  EntriesMonth,
  Entry,
  EntryRow,
  FundInEditFields,
  FundInFields,
  FundTotals,
  GiveFields,
  GroceryEditFields,
  GroceryFields,
  HandoverFields,
  WhoCanPay,
  MonthSummary,
  MovesMonth,
  PaidFor,
  PaymentMethod,
  RefundFields,
  RejectFields,
  RejectReason,
  ReturnFields,
  ReturnReason,
} from '../data/builders/entries';

/**
 * Whether an entry changes another one's row: a correction does, waiting or
 * not (Phase 5, B40), and so does a return once it is confirmed, as less of
 * its entry counts (B36).
 */
const changesItsEntry = (entry: Entry): boolean =>
  isCorrection(entry) ||
  (entry.kind === 'return' && entry.status === 'confirmed');

/** Whether an entry's place in a list isn't on a page after those loaded. */
const isLoaded = (
  entry: Entry,
  { entries, next_cursor }: { entries: EntryRow[]; next_cursor: string | null },
): boolean => !next_cursor || placeOf(entry, entries) < entries.length;

/**
 * What every part of an expense says the same of, in its row: an answer about
 * one part is about them all (Phase 5, B164).
 */
const SHARED_BY_PARTS = [
  'split',
  'status',
  'updated_at',
  'reject_reason',
  'reject_note',
  'waiting_for',
  'can_confirm',
  'can_withdraw',
] as const satisfies ReadonlyArray<keyof EntryRow>;

/** The entry an expense's row is: its first part, or itself (B167). */
const rowIdOf = ({ id, split }: Entry): string => split?.parts[0]?.id ?? id;

/** What Expenses shows: a month, on a tab, with its filters (B52, B83). */
interface Asked extends EntryFilters {
  /** The month's 1st; none for this month. */
  month?: string;
  tab: string;
}

const NOTHING_ASKED: Asked = { tab: 'all', ...NO_FILTERS };

const isFiltered = ({ member, source, status }: EntryFilters): boolean =>
  Boolean(member || source || status);

const sameFilters = (one: EntryFilters, other: EntryFilters): boolean =>
  one.member === other.member &&
  one.source === other.source &&
  one.status === other.status;

/** What the API is asked for: a tab lists its own kind (Phase 5, B83). */
const rowsOf = ({
  month,
  tab,
  member,
  source,
  status,
}: Asked): ExpensesQuery => ({
  month,
  kind: kindOn(tab),
  member_id: member,
  ...sourceQuery(source),
  status,
});

/** What Funds shows: a month, with its filters (Phase 5, B105). */
interface MovesAsked extends MoveFilters {
  /** The month's 1st; none for this month. */
  month?: string;
}

const sameTotals = (one: FundTotals, other: FundTotals): boolean =>
  one.fund_id === other.fund_id &&
  one.put_in === other.put_in &&
  one.spent === other.spent &&
  one.refunded === other.refunded &&
  one.moved === other.moved;

/** Whether Funds' filters leave anything out. */
const keepsSome = ({ fund, person }: MoveFilters): boolean =>
  fund !== EVERY_MOVE.fund || person !== EVERY_MOVE.person;

/** What the API is asked for the moves (Phase 5, B105). */
const movesQuery = ({ month, fund, person }: MovesAsked): MovesQuery => ({
  month,
  fund: fund === EVERY_MOVE.fund ? undefined : fund,
  member_id: person,
});

/** Money recorded in the home (Phase 4): groceries in group 2. */
export default class EntriesService extends Service {
  @service declare bills: BillsService;
  @service declare contacts: ContactsService;
  @service declare funds: FundsService;
  @service declare homeSummary: HomeSummaryService;
  @service declare store: Store;

  /**
   * The month on Expenses: its groceries and bills paid that were asked for,
   * latest first, as far as they are loaded (B6; Phase 5, B82), and what
   * they come to with a filter on (B113).
   */
  @tracked month: EntriesMonth | null = null;

  /** What the month on Expenses spent and still has to pay (Phase 5, B84). */
  @tracked summary: MonthSummary | null = null;

  /** What Expenses was last asked for: its filters show it at once. */
  @tracked asked: Asked = NOTHING_ASKED;

  /** What `month` and `summary` were read for. */
  private shown: Asked | null = null;

  /** How many pages of `month` are loaded (Phase 5, B86). */
  private pages = 0;

  /**
   * The month on Funds: the money that moved that was asked for, latest
   * first, as far as it is loaded (Phase 5, B76, B104).
   */
  @tracked moves: MovesMonth | null = null;

  /**
   * The entries waiting for me to confirm, oldest first: Needs you (B3).
   * Plain copies of the cached records, so emptying the cache (choosing a
   * home) never takes them off Home.
   */
  @tracked waiting: Entry[] = [];

  /**
   * My entries someone else rejected or deleted, latest first: Home's Your
   * entries (B44). Plain copies, like `waiting`.
   */
  @tracked updates: Entry[] = [];

  /** The entry on its page, with its history (B40); a plain copy. */
  @tracked opened: Entry | null = null;

  /** The names of those chosen in Who paid and Person, by id. */
  private chosenNames = new Map<string, string>();

  /** The funds chosen in Paid from, by id. */
  private chosenFunds = new Map<string, NamedFund>();

  /** What Funds was last asked for: its filters show it at once. */
  @tracked movesAsked: MovesAsked = EVERY_MOVE;

  /** What `moves` was read for. */
  private movesShown: MovesAsked | null = null;

  /** How many pages of `moves` are loaded (Phase 5, B106). */
  private movePages = 0;

  /**
   * What the expenses the filters keep come to, once they are read; the whole
   * month's with none (Phase 5, B80, B113).
   */
  get spent(): MonthSummary['spent'] | null {
    return this.month?.spent ?? this.summary?.spent ?? null;
  }

  /** Read a month's entries and cards again (its 1st), or this month's (B6). */
  async readMonth(month?: string): Promise<void> {
    await this.show({ ...this.asked, month }, true);
  }

  /**
   * A month's entries and cards for Expenses, on one of its tabs: what is on
   * screen stays, as saves keep it up to date; the rest is read.
   */
  async openMonth(month?: string, tab = 'all'): Promise<void> {
    await this.show({ ...this.asked, month, tab });
  }

  /** Someone chosen in a filter: named also in a month without them. */
  rememberChosen({ value, label }: { value: string; label: string }): void {
    this.chosenNames.set(value, label);
  }

  /** Who a filter is on, if it was chosen by name; none for everyone. */
  chosenPerson(id: string): Array<{ id: string; name: string }> {
    const name = this.chosenNames.get(id);
    return id && name ? [{ id, name }] : [];
  }

  /** A fund chosen in Paid from: listed also in a month it paid nothing in. */
  rememberFund(fund: NamedFund): void {
    this.chosenFunds.set(fund.id, fund);
  }

  /** The fund Paid from is on, if any. */
  chosenFund(source: string): NamedFund[] {
    const fund = this.chosenFunds.get(source);
    return fund ? [fund] : [];
  }

  /** Choose who paid, paid from or a status on Expenses (Phase 5, B83). */
  async filterBy(filter: keyof EntryFilters, value: string): Promise<void> {
    await this.show({ ...this.asked, [filter]: value });
  }

  /** Read the page after the rows on screen, under them (Phase 5, B86). */
  async showMore(): Promise<void> {
    const { month, shown } = this;
    if (!shown || !month?.next_cursor) return;
    const more = await this.readPage(shown, month.next_cursor);
    // Other rows were read meanwhile: these don't follow them.
    if (this.shown !== shown || !this.month) return;
    this.pages += 1;
    this.month = {
      ...more,
      // Only the first page says what they come to.
      spent: this.month.spent,
      entries: [...this.month.entries, ...more.entries],
    };
  }

  /**
   * Put what is asked for on screen, reading only what isn't there, or all of
   * it `again`: To pay lists no expenses, and shows the whole month's cards.
   * The last choice wins (B87); one that can't be read is taken back.
   */
  private async show(asked: Asked, again = false): Promise<void> {
    this.asked = asked;
    const { shown } = this;
    const anew = again || shown?.month !== asked.month;
    const listsRows = asked.tab !== 'to-pay';
    const refiltered = anew || !shown || !sameFilters(shown, asked);
    try {
      const [page, summary] = await Promise.all([
        listsRows && (refiltered || !this.month || shown.tab !== asked.tab)
          ? this.readPage(asked)
          : null,
        anew || !this.summary ? this.readSummary(asked.month) : null,
      ]);
      // Something else was chosen meanwhile.
      if (this.asked !== asked) return;
      this.shown = asked;
      if (page) this.pages = 1;
      this.month = listsRows ? (page ?? this.month) : null;
      this.summary = summary ?? this.summary;
    } catch (error) {
      if (this.asked !== asked) return;
      this.asked = shown ?? NOTHING_ASKED;
      throw error;
    }
  }

  /** Read a page of the expenses asked for: the first, or after `cursor`. */
  private async readPage(asked: Asked, cursor?: string): Promise<EntriesMonth> {
    const { content } = await this.store.request<Doc<EntryRow[]>>(
      getEntries(rowsOf(asked), cursor),
    );
    const meta = content.meta as Omit<EntriesMonth, 'entries'>;
    return { ...meta, entries: [...content.data] };
  }

  /** Read a month's cards (its 1st), or this month's (Phase 5, B84). */
  private async readSummary(month?: string): Promise<MonthSummary> {
    const { content } = await this.store.request<Doc<MonthSummary['payers']>>(
      getSummary(month),
    );
    const meta = content.meta as Omit<MonthSummary, 'payers'>;
    return {
      ...meta,
      payers: content.data.map(({ id, name }) => ({ id, name })),
    };
  }

  /** Nothing read for Expenses is on screen, as it closes or must be read again. */
  forgetMonth(): void {
    this.shown = null;
    this.month = null;
    this.summary = null;
  }

  /** Expenses closed: its filters go too. */
  closeExpenses(): void {
    this.forgetMonth();
    this.asked = NOTHING_ASKED;
  }

  /** Read a month's money that moved, or this month's (Phase 5, B76). */
  async readMoves(month?: string): Promise<void> {
    await this.showMoves({ ...this.movesAsked, month });
  }

  /** A month's moves for Funds, as `openMonth` has Expenses' entries. */
  async openMoves(month?: string): Promise<void> {
    const { moves, movesAsked, movesShown } = this;
    const shows = moves && movesShown?.month === month;
    if (shows && movesAsked.month === month) return;
    await this.readMoves(month);
  }

  /** Choose a fund or a person on Funds (Phase 5, B105). */
  async filterMoves(filter: keyof MoveFilters, value: string): Promise<void> {
    await this.showMoves({ ...this.movesAsked, [filter]: value });
  }

  /** Read the page after the moves on screen, under them (Phase 5, B106). */
  async showMoreMoves(): Promise<void> {
    const { moves, movesShown } = this;
    if (!movesShown || !moves?.next_cursor) return;
    const more = await this.readMovesPage(movesShown, moves.next_cursor);
    // Other rows were read meanwhile: these don't follow them.
    if (this.movesShown !== movesShown || !this.moves) return;
    this.movePages += 1;
    this.moves = {
      ...more,
      // Only the first page says what the month came to.
      totals: this.moves.totals,
      entries: [...this.moves.entries, ...more.entries],
    };
  }

  /** Funds closed: nothing read for it is on screen, and its filters go. */
  closeFunds(): void {
    this.moves = null;
    this.movesShown = null;
    this.movesAsked = EVERY_MOVE;
  }

  /**
   * Read the first page of the moves asked for, and put it on screen. The
   * last choice wins; one that can't be read is taken back (Phase 5, B105).
   */
  private async showMoves(asked: MovesAsked): Promise<void> {
    this.movesAsked = asked;
    try {
      const page = await this.readMovesPage(asked);
      // Something else was chosen meanwhile.
      if (this.movesAsked !== asked) return;
      this.movesShown = asked;
      this.movePages = 1;
      this.moves = page;
    } catch (error) {
      if (this.movesAsked !== asked) return;
      this.movesAsked = this.movesShown ?? EVERY_MOVE;
      throw error;
    }
  }

  /** Read a page of the moves asked for: the first, or after `cursor`. */
  private async readMovesPage(
    asked: MovesAsked,
    cursor?: string,
  ): Promise<MovesMonth> {
    const { content } = await this.store.request<Doc<EntryRow[]>>(
      getMoves(movesQuery(asked), cursor),
    );
    const meta = content.meta as Omit<MovesMonth, 'entries'>;
    return { ...meta, entries: [...content.data] };
  }

  /** Who can pay and what each can spend now, for Add expense (B60, B147). */
  async spendableBy(): Promise<WhoCanPay> {
    const { content } =
      await this.store.request<Doc<WhoCanPay['members']>>(getSpendable());
    const { funds } = content.meta as Pick<WhoCanPay, 'funds'>;
    const members = this.store.plainList<WhoCanPay['members'][number]>(
      'spendable',
      content.data,
    );
    return { funds, members };
  }

  /** What the form of an expense chooses from (Phase 5, B109). */
  async choices(): Promise<Choices> {
    const { content } = await this.store.request<Doc<Choices>>(getChoices());
    return { ...content.data };
  }

  /** Open an entry on its page, with its history (B40). */
  async open(id: string): Promise<void> {
    const { content } = await this.store.request<Doc<Entry>>(getEntry(id));
    this.opened = { ...content.data };
    this.showOnOtherParts(this.opened);
  }

  /** Read the entries waiting for me (always from the API) for Home (B3). */
  async readWaiting(): Promise<void> {
    const { content } =
      await this.store.request<Doc<Entry[]>>(getWaitingEntries());
    this.waiting = this.store.plainList<Entry>('entry', content.data);
  }

  /** Read my updates (always from the API) for Home's Your entries (B44). */
  async readUpdates(): Promise<void> {
    const { content } =
      await this.store.request<Doc<Entry[]>>(getEntryUpdates());
    this.updates = this.store.plainList<Entry>('entry', content.data);
  }

  /**
   * Confirm a waiting entry (B3): it counts from now, and the month on
   * screen takes the answer's total (B37). Home's summary, if shown, is
   * read again (B58). One edited or decided since it was shown is refused
   * (409) and shown as it is now (B77).
   *
   * @param seen The entry as it is on screen.
   */
  async confirm(seen: EntryRow): Promise<void> {
    let confirmed: SavedEntry;
    try {
      const { content } = await this.store.request<Doc<SavedEntry>>(
        confirmEntry(seen),
      );
      confirmed = content.data;
    } catch (error) {
      if (error instanceof ApiError && error.kind === 'conflict') {
        await this.showAsItIsNow(seen.id);
      }
      throw error;
    }
    this.showOpened(confirmed);
    this.leaveWaiting(seen.id);
    await Promise.all([
      this.fundsChanged(confirmed),
      // Those that change the bills to pay have it read again below.
      changesBills(confirmed) ? undefined : this.homeSummary.changed(),
    ]);
    this.totalsChanged();
    await this.decided(confirmed);
  }

  /**
   * Reject a waiting entry (B3): it counts nowhere, so nothing is read
   * again; its answer updates the entry where it is shown.
   */
  async reject(id: string, fields: RejectFields): Promise<void> {
    const { content } = await this.store.request<Doc<SavedEntry>>(
      rejectEntry(id, fields),
    );
    this.showOpened(content.data);
    this.leaveWaiting(id);
    await this.fundsChanged(content.data);
    await this.decided(content.data);
  }

  /**
   * Withdraw my own waiting entry (B4): it counts nowhere, so nothing is
   * read again; its answer updates the entry where it is shown.
   */
  async withdraw(id: string): Promise<void> {
    const { content } = await this.store.request<Doc<SavedEntry>>(
      withdrawEntry(id),
    );
    this.showOpened(content.data);
    await this.fundsChanged(content.data);
    await this.decided(content.data);
  }

  /** Read an entry again where it is shown: its page, Needs you, its month. */
  private async showAsItIsNow(id: string): Promise<void> {
    const { content } = await this.store.request<Doc<Entry>>(getEntry(id));
    const now = { ...content.data };
    this.showOpened(now);
    this.waiting = this.waiting.map((each) => (each.id === id ? now : each));
  }

  /**
   * The entry on its page takes an answer about it, history included (B40),
   * and so do the other parts of its expense that were read.
   */
  private showOpened(entry: Entry): void {
    if (this.opened?.id === entry.id) this.opened = { ...entry };
    this.showOnOtherParts(entry);
  }

  /** The other parts of an expense, and so its row, take an answer about one. */
  private showOnOtherParts(entry: Entry): void {
    const shared = Object.fromEntries(
      SHARED_BY_PARTS.map((field) => [field, entry[field]]),
    );
    for (const { id } of entry.split?.parts ?? []) {
      if (id !== entry.id) this.store.updateIfRead('entry', id, shared);
    }
  }

  /** The bills to pay were just read: their month's card says the same (B74). */
  showStillToPay(toPay: BillsToPay): void {
    const { summary } = this;
    if (!summary || summary.month !== toPay.month) return;
    const count = linesLeft(toPay).length;
    this.summary = { ...summary, to_pay: { total: toPay.total, count } };
  }

  /**
   * The month on screen takes what an answer about it says it spent (B37) and
   * still has to pay (Phase 5, B93). A bill paid in another month may be one
   * this month still had to pay, so its cards are read again. With a filter
   * on, its first page is read for what it comes to now; the rows on screen
   * stay (B114), unless it is in parts: only the API says how much of those
   * the filter keeps, so its rows are shown (B171).
   */
  private async showSpent(saved: SavedEntry): Promise<void> {
    const { spent, split, to_pay } = saved;
    if (!spent && !split) return;
    const { summary, shown } = this;
    if (spent && summary?.month === monthOf(saved.occurred_on)) {
      this.summary = { ...summary, spent, to_pay: to_pay ?? summary.to_pay };
    } else if (to_pay && shown) {
      const now = await this.readSummary(shown.month);
      if (this.shown === shown) this.summary = now;
    }
    if (!this.month || !shown || !isFiltered(shown)) return;
    const now = await this.readPage(shown);
    if (this.shown !== shown || !this.month) return;
    if (split) this.pages = 1;
    this.month = split ? now : { ...this.month, spent: now.spent };
  }

  /**
   * The cached lists, once an entry joined or left the one on screen: the
   * month's own, if that is what shows, changes with it; the others are read
   * again when next shown (Phase 5, B88).
   */
  private changeCached(
    change: (list: ReturnType<typeof getEntries>) => void,
  ): void {
    const { shown, pages } = this;
    if (shown?.tab === 'all' && !isFiltered(shown) && pages === 1) {
      change(getEntries(rowsOf(shown)));
      this.store.markStale(PART_OF_MONTH);
    } else {
      this.store.markStale('entry');
    }
  }

  /** The cached lists of moves, as `changeCached` has those of expenses. */
  private changeCachedMoves(
    change: (list: ReturnType<typeof getMoves>) => void,
  ): void {
    const { movesShown, movePages } = this;
    if (movesShown && !keepsSome(movesShown) && movePages === 1) {
      change(getMoves(movesQuery(movesShown)));
      this.store.markStale(PART_OF_MONTH);
    } else {
      this.store.markStale('entry');
    }
  }

  /** An entry leaves the list on screen, here and in the cache. */
  private leaveMonth(id: string): void {
    const { month, moves } = this;
    const others = (each: { id: string }) => each.id !== id;
    if (month && !month.entries.every(others)) {
      this.changeCached((list) => this.store.removeFromList(list, 'entry', id));
      this.month = { ...month, entries: month.entries.filter(others) };
    }
    if (moves && !moves.entries.every(others)) {
      this.changeCachedMoves((list) =>
        this.store.removeFromList(list, 'entry', id),
      );
      this.moves = { ...moves, entries: moves.entries.filter(others) };
    }
  }

  /** A decided entry no longer waits for me. */
  private leaveWaiting(id: string): void {
    this.store.removeFromList(getWaitingEntries(), 'entry', id);
    this.waiting = this.waiting.filter((each) => each.id !== id);
  }

  /**
   * Send a new expense. When the API refuses it, someone else may have spent
   * the money or paid the bill meanwhile: what Add expense offers is read
   * again when next asked for (Phase 5, B94).
   */
  private async sendExpense(
    save: ReturnType<typeof saveGroceries | typeof saveBillPayment>,
  ): Promise<SavedEntry> {
    try {
      const { content } = await this.store.request<Doc<SavedEntry>>(save);
      return content.data;
    } catch (error) {
      if (error instanceof ApiError && error.kind === 'rule') {
        this.store.markStale('spendable');
        this.store.markStale('bills-to-pay');
      }
      throw error;
    }
  }

  /** Record groceries (B1, B2): Home's summary, if shown, is read again. */
  async saveGroceries(fields: GroceryFields): Promise<Entry> {
    const saved = await this.sendExpense(saveGroceries(fields));
    this.contacts.addedWith(fields);
    await Promise.all([this.fundsChanged(saved), this.homeSummary.changed()]);
    await this.showSaved(saved);
    if (saved.status === 'confirmed') this.totalsChanged();
    return saved;
  }

  /**
   * Edit waiting groceries (B41), or a waiting payment in (Phase 5 B8):
   * they still wait, so no total changes. The entry moves to its new place
   * in the month on screen (or out of it), and its page shows the answer,
   * with no read.
   */
  async edit(
    id: string,
    fields: GroceryEditFields | FundInEditFields | BillPaymentEditFields,
  ): Promise<Entry> {
    const { content } = await this.store.request<Doc<SavedEntry>>(
      editEntry(id, fields),
    );
    this.contacts.addedWith(fields);
    const edited = content.data;
    // A bill paid waits on its bill, so what is left of it changes (B28).
    if (edited.kind === 'bill') this.bills.markStale();
    this.showOpened(edited);
    this.leaveMonth(rowIdOf(edited));
    await this.showSaved(edited);
    await this.fundsChanged(edited);
    return edited;
  }

  /**
   * Delete groceries with a reason (B42): they leave the month on screen
   * and Needs you, the month takes the answer's total, and Meals, the
   * months and any fund they spent from are read again when next shown.
   * Their page shows them deleted.
   */
  async delete(id: string, fields: DeleteFields): Promise<void> {
    const { content } = await this.store.request<Doc<SavedEntry>>(
      deleteEntry(id, fields),
    );
    const deleted = content.data;
    this.showOpened(deleted);
    this.leaveWaiting(id);
    this.leaveMonth(rowIdOf(deleted));
    await this.fundsChanged(deleted);
    this.totalsChanged();
    await this.showSpent(deleted);
  }

  /**
   * Record money put in a fund (B16, B17; Phase 5 B1): the funds list it,
   * Home's I paid counts it (B58), and it joins the moves on screen (Phase
   * 5 B63).
   */
  async putMoneyIn(fields: FundInFields): Promise<Entry> {
    const { content } = await this.store.request<Doc<SavedEntry>>(
      saveFundIn(fields),
    );
    await Promise.all([
      this.fundsChanged(content.data),
      this.homeSummary.changed(),
    ]);
    await this.showSaved(content.data);
    return content.data;
  }

  /**
   * Record a bill paid (Phase 5, B11, B16): its cash leaves the funds at
   * once, and it joins the month on screen, whose cards take the answer's
   * totals (B93). The bills to pay, and a bill saved to our bills with it
   * (B58), are read when next shown.
   */
  async payBill(fields: BillPaymentFields): Promise<Entry> {
    const saved = await this.sendExpense(saveBillPayment(fields));
    this.contacts.addedWith(fields);
    if (fields.new_bill) this.store.markStale('bill-category');
    this.bills.markStale();
    await Promise.all([this.fundsChanged(saved), this.homeSummary.changed()]);
    await this.showSaved(saved);
    return saved;
  }

  /**
   * Record a return on an entry (Phase 5, B34): the entry's page reads it
   * again. Saved confirmed (by the owner or a manager), it lowers its
   * entry's month at once.
   */
  async recordReturn(entryId: string, fields: ReturnFields): Promise<Entry> {
    const { content } = await this.store.request<Doc<SavedEntry>>(
      saveReturn(entryId, fields),
    );
    const saved = content.data;
    await this.fundsChanged(saved);
    if (saved.status === 'confirmed') this.totalsChanged();
    await this.decided(saved);
    return saved;
  }

  /**
   * Correct a confirmed entry (Phase 5). A member's waits: the entry is read
   * again, to say so (B39). The owner's or a manager's counts at once: it
   * takes its entry's place in the month on screen (B42).
   *
   * @returns The new version.
   */
  async correct(entryId: string, fields: CorrectionFields): Promise<Entry> {
    const { content } = await this.store.request<Doc<SavedEntry>>(
      correctEntry(entryId, fields),
    );
    this.contacts.addedWith(fields);
    const saved = content.data;
    if (saved.status === 'waiting') {
      await this.open(entryId);
      return saved;
    }
    if (saved.kind === 'bill') this.bills.markStale();
    this.showOnOtherParts(saved);
    this.leaveMonth(entryId);
    await Promise.all([this.fundsChanged(saved), this.homeSummary.changed()]);
    await this.showSaved(saved);
    this.totalsChanged();
    return saved;
  }

  /**
   * What else a decision changed: a correction's or a return's entry, so the
   * month on screen is read again (Phase 5, B40, B36), else what the month
   * spent and still has to pay (B93); a bill, or what is free to pay them
   * with, so Home's summary is read again.
   */
  private async decided(entry: SavedEntry): Promise<void> {
    if (entry.kind === 'bill') this.bills.markStale();
    if (changesItsEntry(entry)) {
      this.store.markStale('entry');
      if (this.shown) await this.show({ ...this.shown }, true);
      if (this.moves) await this.showMoves({ ...this.movesAsked });
    } else {
      this.store.markStale(PART_OF_MONTH);
      await this.showSpent(entry);
    }
    if (changesBills(entry)) await this.homeSummary.changed();
  }

  /**
   * Give a member money to spend (B25): it is locked with the giver until
   * the member confirms it (B65), and joins the moves on screen (Phase 5,
   * B63). A bill saved to our bills with it is on their list when next
   * shown (B69).
   */
  async give(fields: GiveFields): Promise<Entry> {
    const { content } = await this.store.request<Doc<SavedEntry>>(
      saveGive(fields),
    );
    if (fields.new_bill) this.store.markStale('bill-category');
    await this.fundsChanged(content.data);
    await this.showSaved(content.data);
    return content.data;
  }

  /**
   * Refund a member (Phase 5, B47): it is locked in my cash until they
   * confirm it, and joins the moves on screen.
   */
  async refund(fields: RefundFields): Promise<Entry> {
    const { content } = await this.store.request<Doc<SavedEntry>>(
      saveRefund(fields),
    );
    await this.fundsChanged(content.data);
    await this.showSaved(content.data);
    return content.data;
  }

  /**
   * Hand cash to a holder (B30, B31), or a shopper's leftover back (B28):
   * it is locked with the sender at once, and joins the moves on screen
   * (Phase 5, B63).
   */
  async handOver(fields: HandoverFields): Promise<Entry> {
    const { content } = await this.store.request<Doc<SavedEntry>>(
      saveHandover(fields),
    );
    await this.fundsChanged(content.data);
    await this.showSaved(content.data);
    return content.data;
  }

  /**
   * A save or a decision that moved a fund's cash: what each member can
   * spend, and To pay, which says what the home fund has, are read again when
   * next shown (Phase 5, B91, B97). The funds take the answer's (B61, B118);
   * a new expense's has none (B93), so they are read again too. The grocery
   * fund's in and out on Home follows (B121).
   */
  private async fundsChanged(saved: SavedEntry): Promise<void> {
    const { fund, funds } = saved;
    if (!fund && !funds) return;
    this.store.markStale('spendable');
    this.store.markStale('bills-to-pay');
    if (funds) {
      this.funds.showSaved(funds);
      this.showTotals(saved);
    } else {
      this.store.markStale('fund');
      this.store.markStale(FUND_TOTALS);
    }
    await this.funds.inOutChanged(funds ?? []);
  }

  /**
   * What a save's month came to in the funds it changed: Funds says it, if it
   * shows that month (Phase 5, B120). The moves kept from before are read
   * again when next shown, unless they say the same.
   */
  private showTotals({ totals, occurred_on }: SavedEntry): void {
    const { moves } = this;
    const shown = moves?.month === monthOf(occurred_on) ? moves : null;
    const before = shown?.totals ?? [];
    const isSaid = (now: FundTotals) =>
      before.some((each) => sameTotals(each, now));
    if (!totals || totals.every(isSaid)) return;
    this.store.markStale(FUND_TOTALS);
    if (!shown) return;
    const of = (list: readonly FundTotals[], fundId: string) =>
      list.find(({ fund_id }) => fund_id === fundId);
    this.moves = {
      ...shown,
      totals: [
        ...before.map((each) => of(totals, each.fund_id) ?? each),
        // A fund just made joins them (B127).
        ...totals.filter(({ fund_id }) => !of(before, fund_id)),
      ],
    };
  }

  /**
   * A confirmed entry changes its month's total and cost per meal (B2, B5):
   * the months read and Meals are read again when next shown (B37).
   */
  private totalsChanged(): void {
    this.store.markStale('entry');
    this.store.markStale('meal-month');
  }

  /**
   * A saved expense joins the rows on screen at its place, here and in the
   * cache, with no read of them (B1, B37), and the cards follow. One that
   * isn't among them has the cached months read again when next opened.
   */
  private async showSaved(entry: SavedEntry): Promise<void> {
    if (isMove(entry)) {
      this.showMoved(entry);
      return;
    }
    const { month } = this;
    // The row of a part that isn't the first took its answer already; with a
    // filter on, the list is read once more below (B171).
    const isRow = rowIdOf(entry) === entry.id;
    const isReadAgain = entry.split && this.shown && isFiltered(this.shown);
    if (!isRow || isReadAgain) {
      this.store.markStale(isRow ? 'entry' : PART_OF_MONTH);
    } else if (month && this.belongs(entry, month)) {
      const index = placeOf(entry, month.entries);
      this.changeCached((list) =>
        this.store.addToList(list, 'entry', entry.id, index),
      );
      this.month = {
        ...month,
        entries: month.entries.toSpliced(index, 0, entry),
      };
    } else {
      this.store.markStale('entry');
    }
    await this.showSpent(entry);
  }

  /**
   * Whether an expense is among the rows on screen: of their month, tab and
   * filters, and not on a page after them (Phase 5, B88).
   */
  private belongs(entry: Entry, month: EntriesMonth): boolean {
    const { shown } = this;
    if (!shown || month.month !== monthOf(entry.occurred_on)) return false;
    return (
      isLoaded(entry, month) && rowsOn(shown.tab, [entry], shown).length > 0
    );
  }

  /** Whether money that moved is among the moves on screen, as `belongs`. */
  private movesBelong(entry: Entry, moves: MovesMonth): boolean {
    const { movesShown } = this;
    if (!movesShown || moves.month !== monthOf(entry.occurred_on)) return false;
    return isLoaded(entry, moves) && keptMoves([entry], movesShown).length > 0;
  }

  /** Money that moved joins the moves on screen, as `showSaved` has it. */
  private showMoved(entry: SavedEntry): void {
    const { moves } = this;
    if (!moves || !this.movesBelong(entry, moves)) {
      this.store.markStale('entry');
      return;
    }
    const index = placeOf(entry, moves.entries);
    this.changeCachedMoves((list) =>
      this.store.addToList(list, 'entry', entry.id, index),
    );
    this.moves = {
      ...moves,
      entries: moves.entries.toSpliced(index, 0, entry),
    };
  }
}

declare module '@ember/service' {
  interface Registry {
    entries: EntriesService;
  }
}
