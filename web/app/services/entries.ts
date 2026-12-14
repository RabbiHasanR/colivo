import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import {
  getEntries,
  saveGroceries,
  type EntriesMonth,
  type Entry,
  type GroceryFields,
} from '../data/builders/entries';
import type { Doc } from '../data/builders/request';
import { placeOf } from '../utils/entries';
import { monthOf } from '../utils/months';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  EntriesMonth,
  Entry,
  GroceryFields,
} from '../data/builders/entries';

/** Money recorded in the home (Phase 4): groceries in group 2. */
export default class EntriesService extends Service {
  @service declare store: Store;

  /** The month on Expenses: its entries, latest first, and its total (B6). */
  @tracked month: EntriesMonth | null = null;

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

  /** Record groceries (B1, B2). */
  async saveGroceries(fields: GroceryFields): Promise<Entry> {
    const { content } = await this.store.request<Doc<Entry>>(
      saveGroceries(fields),
    );
    const saved = content.data;
    if (saved.status === 'waiting') this.showWaiting(saved);
    else await this.totalsChanged();
    return saved;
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
   * it: in its place, here and in the cache, with no read (B1).
   */
  private showWaiting(entry: Entry): void {
    const { month } = this;
    if (!month || month.month !== monthOf(entry.occurred_on)) return;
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
