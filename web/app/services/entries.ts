import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import {
  confirmEntry,
  getEntries,
  getWaitingEntries,
  rejectEntry,
  saveFundIn,
  saveGive,
  saveGroceries,
  saveHandover,
  withdrawEntry,
  type EntriesMonth,
  type Entry,
  type FundInFields,
  type GiveFields,
  type GroceryFields,
  type HandoverFields,
  type RejectFields,
} from '../data/builders/entries';
import type { Doc } from '../data/builders/request';
import { placeOf } from '../utils/entries';
import { monthOf } from '../utils/months';
import type FundsService from './funds';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  EntriesMonth,
  Entry,
  FundInFields,
  GiveFields,
  GroceryFields,
  HandoverFields,
  RejectFields,
  RejectReason,
} from '../data/builders/entries';

/** Money recorded in the home (Phase 4): groceries in group 2. */
export default class EntriesService extends Service {
  @service declare funds: FundsService;
  @service declare store: Store;

  /** The month on Expenses: its entries, latest first, and its total (B6). */
  @tracked month: EntriesMonth | null = null;

  /**
   * The entries waiting for me to confirm, oldest first: Needs you (B3).
   * Plain copies of the cached records, so emptying the cache (choosing a
   * home) never takes them off Home.
   */
  @tracked waiting: Entry[] = [];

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

  /** Read the entries waiting for me (always from the API) for Home (B3). */
  async readWaiting(): Promise<void> {
    const { content } =
      await this.store.request<Doc<Entry[]>>(getWaitingEntries());
    this.waiting = this.store.plainList<Entry>('entry', content.data);
  }

  /** Confirm a waiting entry (B3): it counts from now. */
  async confirm(id: string): Promise<void> {
    const { content } = await this.store.request<Doc<Entry>>(confirmEntry(id));
    this.leaveWaiting(id);
    await this.fundsChanged(content.data);
    await this.totalsChanged();
  }

  /**
   * Reject a waiting entry (B3): it counts nowhere, so nothing is read
   * again; its answer updates the entry where it is shown.
   */
  async reject(id: string, fields: RejectFields): Promise<void> {
    const { content } = await this.store.request<Doc<Entry>>(
      rejectEntry(id, fields),
    );
    this.leaveWaiting(id);
    await this.fundsChanged(content.data);
  }

  /**
   * Withdraw my own waiting entry (B4): it counts nowhere, so nothing is
   * read again; its answer updates the entry where it is shown.
   */
  async withdraw(id: string): Promise<void> {
    const { content } = await this.store.request<Doc<Entry>>(withdrawEntry(id));
    await this.fundsChanged(content.data);
  }

  /** A decided entry no longer waits for me. */
  private leaveWaiting(id: string): void {
    this.store.removeFromList(getWaitingEntries(), 'entry', id);
    this.waiting = this.waiting.filter((each) => each.id !== id);
  }

  /** Record groceries (B1, B2). */
  async saveGroceries(fields: GroceryFields): Promise<Entry> {
    const { content } = await this.store.request<Doc<Entry>>(
      saveGroceries(fields),
    );
    const saved = content.data;
    await this.fundsChanged(saved);
    if (saved.status === 'waiting') this.showWaiting(saved);
    else await this.totalsChanged();
    return saved;
  }

  /**
   * Record money put in the grocery fund (B16, B17): the funds list it.
   */
  async putMoneyIn(fields: FundInFields): Promise<Entry> {
    const { content } = await this.store.request<Doc<Entry>>(
      saveFundIn(fields),
    );
    await this.funds.changed();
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
   * the month on screen is read again, the others and Meals when next shown.
   */
  private async totalsChanged(): Promise<void> {
    this.store.markStale('entry');
    this.store.markStale('meal-month');
    if (this.month) await this.readMonth(this.asked);
  }

  /**
   * A waiting entry counts nowhere yet, so the month on screen only lists
   * it: in its place, here and in the cache, with no read (B1). Dated in
   * another month, the cached months are read again when next opened.
   */
  private showWaiting(entry: Entry): void {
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
    };
  }
}

declare module '@ember/service' {
  interface Registry {
    entries: EntriesService;
  }
}
