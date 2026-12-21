import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import {
  confirmEntry,
  deleteEntry,
  editEntry,
  getEntries,
  getEntry,
  getEntryUpdates,
  getWaitingEntries,
  rejectEntry,
  saveFundIn,
  saveGive,
  saveGroceries,
  saveHandover,
  withdrawEntry,
  type EntriesMonth,
  type DeleteFields,
  type Entry,
  type FundInFields,
  type GiveFields,
  type GroceryEditFields,
  type GroceryFields,
  type HandoverFields,
  type RejectFields,
} from '../data/builders/entries';
import type { Doc } from '../data/builders/request';
import { placeOf } from '../utils/entries';
import { monthOf } from '../utils/months';
import type FundsService from './funds';
import type HomeSummaryService from './home-summary';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  DeleteFields,
  EntriesMonth,
  Entry,
  FundInFields,
  GiveFields,
  GroceryEditFields,
  GroceryFields,
  HandoverFields,
  RejectFields,
  RejectReason,
} from '../data/builders/entries';

/** Money recorded in the home (Phase 4): groceries in group 2. */
export default class EntriesService extends Service {
  @service declare funds: FundsService;
  @service declare homeSummary: HomeSummaryService;
  @service declare store: Store;

  /** The month on Expenses: its entries, latest first, and its total (B6). */
  @tracked month: EntriesMonth | null = null;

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
  private asked: string | undefined;

  /** Read a month's entries (its 1st), or this month's (B6). */
  async readMonth(month?: string): Promise<void> {
    const { content } = await this.store.request<Doc<Entry[]>>(
      getEntries(month),
    );
    const meta = content.meta as Omit<EntriesMonth, 'entries'>;
    this.asked = month;
    this.month = { ...meta, entries: [...content.data] };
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
   * read again (B58).
   */
  async confirm(id: string): Promise<void> {
    const { content } = await this.store.request<Doc<Entry>>(confirmEntry(id));
    const confirmed = content.data;
    this.showOpened(confirmed);
    this.leaveWaiting(id);
    await Promise.all([
      this.fundsChanged(confirmed),
      this.homeSummary.changed(),
    ]);
    this.totalsChanged();
    this.showTotal(confirmed);
  }

  /**
   * Reject a waiting entry (B3): it counts nowhere, so nothing is read
   * again; its answer updates the entry where it is shown.
   */
  async reject(id: string, fields: RejectFields): Promise<void> {
    const { content } = await this.store.request<Doc<Entry>>(
      rejectEntry(id, fields),
    );
    this.showOpened(content.data);
    this.leaveWaiting(id);
    await this.fundsChanged(content.data);
  }

  /**
   * Withdraw my own waiting entry (B4): it counts nowhere, so nothing is
   * read again; its answer updates the entry where it is shown.
   */
  async withdraw(id: string): Promise<void> {
    const { content } = await this.store.request<Doc<Entry>>(withdrawEntry(id));
    this.showOpened(content.data);
    await this.fundsChanged(content.data);
  }

  /** The entry on its page takes an answer about it, history included (B40). */
  private showOpened(entry: Entry): void {
    if (this.opened?.id === entry.id) this.opened = { ...entry };
  }

  /** The month on screen takes the total an answer about it gives (B37). */
  private showTotal(entry: Entry): void {
    const { month } = this;
    if (entry.month_total && month?.month === monthOf(entry.occurred_on)) {
      this.month = { ...month, total: entry.month_total };
    }
  }

  /** An entry leaves the month on screen, here and in the cache. */
  private leaveMonth(id: string): void {
    const { month } = this;
    if (!month?.entries.some((each) => each.id === id)) return;
    this.store.removeFromList(getEntries(this.asked), 'entry', id);
    this.month = {
      ...month,
      entries: month.entries.filter((each) => each.id !== id),
    };
  }

  /** A decided entry no longer waits for me. */
  private leaveWaiting(id: string): void {
    this.store.removeFromList(getWaitingEntries(), 'entry', id);
    this.waiting = this.waiting.filter((each) => each.id !== id);
  }

  /** Record groceries (B1, B2): Home's summary, if shown, is read again. */
  async saveGroceries(fields: GroceryFields): Promise<Entry> {
    const { content } = await this.store.request<Doc<Entry>>(
      saveGroceries(fields),
    );
    const saved = content.data;
    await Promise.all([this.fundsChanged(saved), this.homeSummary.changed()]);
    this.showSaved(saved);
    if (saved.status === 'confirmed') this.totalsChanged();
    return saved;
  }

  /**
   * Edit waiting groceries (B41): they still wait, so no total changes.
   * The entry moves to its new place in the month on screen (or out of
   * it), and its page shows the answer, with no read. Fund cash it spent
   * before or now is read again.
   */
  async edit(id: string, fields: GroceryEditFields): Promise<Entry> {
    const before = this.opened?.id === id ? this.opened : null;
    const { content } = await this.store.request<Doc<Entry>>(
      editEntry(id, fields),
    );
    const edited = content.data;
    this.showOpened(edited);
    this.leaveMonth(id);
    this.showSaved(edited);
    if (before?.fund) await this.funds.changed();
    else await this.fundsChanged(edited);
    return edited;
  }

  /**
   * Delete groceries with a reason (B42): they leave the month on screen
   * and Needs you, the month takes the answer's total, and Meals, the
   * months and any fund they spent from are read again when next shown.
   * Their page shows them deleted.
   */
  async delete(id: string, fields: DeleteFields): Promise<void> {
    const { content } = await this.store.request<Doc<Entry>>(
      deleteEntry(id, fields),
    );
    const deleted = content.data;
    this.showOpened(deleted);
    this.leaveWaiting(id);
    this.leaveMonth(id);
    await this.fundsChanged(deleted);
    this.totalsChanged();
    this.showTotal(deleted);
  }

  /**
   * Record money put in the grocery fund (B16, B17): the funds list it, and
   * Home's I paid counts it (B58).
   */
  async putMoneyIn(fields: FundInFields): Promise<Entry> {
    const { content } = await this.store.request<Doc<Entry>>(
      saveFundIn(fields),
    );
    await Promise.all([this.funds.changed(), this.homeSummary.changed()]);
    return content.data;
  }

  /**
   * Give a shopper grocery money (B25): it moves at once, so the funds are
   * read again.
   */
  async give(fields: GiveFields): Promise<Entry> {
    const { content } = await this.store.request<Doc<Entry>>(saveGive(fields));
    await this.funds.changed();
    return content.data;
  }

  /**
   * Hand cash to a holder (B30, B31), or a shopper's leftover back (B28):
   * it is locked with the sender at once, so the funds are read again.
   */
  async handOver(fields: HandoverFields): Promise<Entry> {
    const { content } = await this.store.request<Doc<Entry>>(
      saveHandover(fields),
    );
    await this.funds.changed();
    return content.data;
  }

  /**
   * A decided entry or groceries paid from a fund move its cash (B18, B19,
   * B24): the funds on screen are read again now, the others when next
   * shown.
   */
  private async fundsChanged(entry: Entry): Promise<void> {
    if (entry.fund) await this.funds.changed();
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
  private showSaved(entry: Entry): void {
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
      total: entry.month_total ?? month.total,
    };
  }
}

declare module '@ember/service' {
  interface Registry {
    entries: EntriesService;
  }
}
