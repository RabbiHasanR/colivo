import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import {
  confirmEntry,
  correctEntry,
  deleteEntry,
  editEntry,
  getEntries,
  getEntry,
  getEntryUpdates,
  getMoves,
  getWaitingEntries,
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
  type CorrectionFields,
  type EntriesMonth,
  type DeleteFields,
  type Entry,
  type EntryRow,
  type BillPaymentEditFields,
  type FundInEditFields,
  type FundInFields,
  type GiveFields,
  type GroceryEditFields,
  type GroceryFields,
  type HandoverFields,
  type MovesMonth,
  type RefundFields,
  type RejectFields,
  type ReturnFields,
  type SavedEntry,
} from '../data/builders/entries';
import type { Doc } from '../data/builders/request';
import { ApiError } from '../utils/api-error';
import { isCorrection, placeOf } from '../utils/entries';
import { monthOf } from '../utils/months';
import { isMove } from '../utils/moves';
import type BillsService from './bills';
import type FundsService from './funds';
import type HomeSummaryService from './home-summary';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  BillPaymentEditFields,
  BillPaymentFields,
  CorrectionFields,
  DeleteFields,
  EntriesMonth,
  Entry,
  EntryRow,
  FundInEditFields,
  FundInFields,
  GiveFields,
  GroceryEditFields,
  GroceryFields,
  HandoverFields,
  PaidFor,
  PaymentMethod,
  RefundFields,
  RejectFields,
  RejectReason,
  ReturnFields,
  ReturnReason,
} from '../data/builders/entries';

/**
 * Whether an entry changes the bills to pay on screen: a bill paid does,
 * and groceries from the home fund change what is free to pay them with
 * (Phase 5, B60).
 */
const changesBills = (entry: { kind: string; fund: string | null }): boolean =>
  entry.kind === 'bill' || (entry.kind === 'grocery' && entry.fund === 'home');

/**
 * Whether an entry changes another one's row: a correction does, waiting or
 * not (Phase 5, B40), and so does a return once it is confirmed, as less of
 * its entry counts (B36).
 */
const changesItsEntry = (entry: Entry): boolean =>
  isCorrection(entry) ||
  (entry.kind === 'return' && entry.status === 'confirmed');

/** Money recorded in the home (Phase 4): groceries in group 2. */
export default class EntriesService extends Service {
  @service declare bills: BillsService;
  @service declare funds: FundsService;
  @service declare homeSummary: HomeSummaryService;
  @service declare store: Store;

  /**
   * The month on Expenses: its groceries and bills paid, latest first, and
   * what it spent (B6).
   */
  @tracked month: EntriesMonth | null = null;

  /** The month on Funds: the money that moved, latest first (Phase 5, B76). */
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

  /** The month asked for when `month` was read: none for this month. */
  asked: string | undefined;

  /** The month asked for when `moves` was read. */
  private movesAsked: string | undefined;

  /** Read a month's entries (its 1st), or this month's (B6). */
  async readMonth(month?: string): Promise<void> {
    const { content } = await this.store.request<Doc<Entry[]>>(
      getEntries(month),
    );
    const meta = content.meta as Omit<EntriesMonth, 'entries'>;
    this.asked = month;
    this.month = { ...meta, entries: [...content.data] };
  }

  /**
   * A month's entries for Expenses: those on screen while it is open on that
   * month, as saves keep them up to date; else they are read.
   */
  async openMonth(month?: string): Promise<void> {
    if (this.month && this.asked === month) return;
    await this.readMonth(month);
  }

  /** Read a month's money that moved, or this month's (Phase 5, B76). */
  async readMoves(month?: string): Promise<void> {
    const { content } = await this.store.request<Doc<Entry[]>>(getMoves(month));
    const meta = content.meta as Omit<MovesMonth, 'entries'>;
    this.movesAsked = month;
    this.moves = { ...meta, entries: [...content.data] };
  }

  /** A month's moves for Funds, as `openMonth` has Expenses' entries. */
  async openMoves(month?: string): Promise<void> {
    if (this.moves && this.movesAsked === month) return;
    await this.readMoves(month);
  }

  /**
   * What each member can spend now, for Home's Add groceries (B60): from
   * this month's entries, which stay off screen.
   */
  async spendableBy(): Promise<EntriesMonth['spendable_by']> {
    const { content } = await this.store.request<Doc<Entry[]>>(getEntries());
    return (content.meta as Omit<EntriesMonth, 'entries'>).spendable_by;
  }

  /** Open an entry on its page, with its history (B40). */
  async open(id: string): Promise<void> {
    const { content } = await this.store.request<Doc<Entry>>(getEntry(id));
    this.opened = { ...content.data };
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
      // A bill paid's is read again with the bills, below.
      confirmed.kind === 'bill' ? undefined : this.homeSummary.changed(),
    ]);
    this.totalsChanged();
    this.showSpent(confirmed);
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

  /** The entry on its page takes an answer about it, history included (B40). */
  private showOpened(entry: Entry): void {
    if (this.opened?.id === entry.id) this.opened = { ...entry };
  }

  /** The month on screen takes what an answer about it says it spent (B37). */
  private showSpent({ spent, occurred_on }: SavedEntry): void {
    const { month } = this;
    if (spent && month?.month === monthOf(occurred_on)) {
      this.month = { ...month, spent };
    }
  }

  /** An entry leaves the list on screen, here and in the cache. */
  private leaveMonth(id: string): void {
    const { month, moves } = this;
    const others = (each: { id: string }) => each.id !== id;
    if (month && !month.entries.every(others)) {
      this.store.removeFromList(getEntries(this.asked), 'entry', id);
      this.month = { ...month, entries: month.entries.filter(others) };
    }
    if (moves && !moves.entries.every(others)) {
      this.store.removeFromList(getMoves(this.movesAsked), 'entry', id);
      this.moves = { ...moves, entries: moves.entries.filter(others) };
    }
  }

  /** A decided entry no longer waits for me. */
  private leaveWaiting(id: string): void {
    this.store.removeFromList(getWaitingEntries(), 'entry', id);
    this.waiting = this.waiting.filter((each) => each.id !== id);
  }

  /** Record groceries (B1, B2): Home's summary, if shown, is read again. */
  async saveGroceries(fields: GroceryFields): Promise<Entry> {
    const { content } = await this.store.request<Doc<SavedEntry>>(
      saveGroceries(fields),
    );
    const saved = content.data;
    await Promise.all([
      this.fundsChanged(saved),
      // Which reads Home's summary again too.
      changesBills(saved) ? this.bills.changed() : this.homeSummary.changed(),
    ]);
    this.showSaved(saved);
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
    const edited = content.data;
    this.showOpened(edited);
    this.leaveMonth(id);
    this.showSaved(edited);
    await Promise.all([
      this.fundsChanged(edited),
      // A bill paid waits on its bill: the bills are read again (B28).
      edited.kind === 'bill' ? this.bills.changed() : undefined,
    ]);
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
    this.leaveMonth(id);
    await this.fundsChanged(deleted);
    this.totalsChanged();
    this.showSpent(deleted);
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
    this.showSaved(content.data);
    return content.data;
  }

  /**
   * Record a bill paid (Phase 5, B11, B16): its cash leaves the funds at
   * once, it joins the month on screen, and the bills and Home's summary
   * are read again where shown. A bill saved to our bills with it is on
   * their list when next shown (B58).
   */
  async payBill(fields: BillPaymentFields): Promise<Entry> {
    const { content } = await this.store.request<Doc<SavedEntry>>(
      saveBillPayment(fields),
    );
    const saved = content.data;
    if (fields.new_bill) this.store.markStale('bill-category');
    await Promise.all([this.fundsChanged(saved), this.bills.changed()]);
    this.showSaved(saved);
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
    const saved = content.data;
    if (saved.status === 'waiting') {
      await this.open(entryId);
      return saved;
    }
    this.leaveMonth(entryId);
    await Promise.all([
      this.fundsChanged(saved),
      saved.kind === 'bill' ? this.bills.changed() : this.homeSummary.changed(),
    ]);
    this.showSaved(saved);
    this.totalsChanged();
    return saved;
  }

  /**
   * What else a decision changed: a correction's or a return's entry, so the
   * month on screen is read again (Phase 5, B40, B36); a bill, or what is free to pay
   * them with, so the bills to pay and Home's summary are.
   */
  private async decided(entry: Entry): Promise<void> {
    if (changesItsEntry(entry)) {
      this.store.markStale('entry');
      if (this.month) await this.readMonth(this.asked);
      if (this.moves) await this.readMoves(this.movesAsked);
    }
    if (changesBills(entry)) await this.bills.changed();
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
    this.showSaved(content.data);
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
    this.showSaved(content.data);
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
    this.showSaved(content.data);
    return content.data;
  }

  /**
   * A save that moved a fund's cash answers with it (B61): the month on
   * screen says what each member can spend now, and so do the funds. The
   * cached months are read again when next shown.
   */
  private async fundsChanged(saved: SavedEntry): Promise<void> {
    const { funds, spendable_by } = saved;
    if (!funds || !spendable_by) return;
    this.store.markStale('entry');
    if (this.month) this.month = { ...this.month, spendable_by };
    await this.funds.showSaved(funds, monthOf(saved.occurred_on));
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
   * Saved groceries go in the month on screen in their place, here and in
   * the cache, with no read (B1, B37); a confirmed one brings the month's
   * new total. Dated in another month, the cached months are read again
   * when next opened.
   */
  private showSaved(entry: SavedEntry): void {
    if (isMove(entry)) {
      this.showMoved(entry);
      return;
    }
    const { month } = this;
    if (!month || month.month !== monthOf(entry.occurred_on)) {
      this.store.markStale('entry');
      return;
    }
    const index = placeOf(entry, month.entries);
    this.store.addToList(getEntries(this.asked), 'entry', entry.id, index);
    this.month = {
      ...month,
      entries: month.entries.toSpliced(index, 0, entry),
      spent: entry.spent ?? month.spent,
    };
  }

  /** Money that moved joins the moves on screen, as `showSaved` has it. */
  private showMoved(entry: SavedEntry): void {
    const { moves } = this;
    if (!moves || moves.month !== monthOf(entry.occurred_on)) {
      this.store.markStale('entry');
      return;
    }
    const index = placeOf(entry, moves.entries);
    this.store.addToList(getMoves(this.movesAsked), 'entry', entry.id, index);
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
