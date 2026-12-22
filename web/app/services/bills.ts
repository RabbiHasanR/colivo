import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import {
  addBill,
  getBills,
  type Bill,
  type BillFields,
  type BillsMonth,
} from '../data/builders/bills';
import type { Doc } from '../data/builders/request';
import type HomeSummaryService from './home-summary';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  Bill,
  BillFields,
  BillsMonth,
  BillsToPay,
  ToPayLine,
} from '../data/builders/bills';

/** The bills the home owes (Phase 5, group 3). */
export default class BillsService extends Service {
  @service declare homeSummary: HomeSummaryService;
  @service declare store: Store;

  /** The month on Expenses → Bills: its bills and total (B12). */
  @tracked month: BillsMonth | null = null;

  /** The month asked for when `month` was read: none for this month. */
  private asked: string | undefined;

  /** Read a month's bills (its 1st), or this month's (B12). */
  async readMonth(month?: string): Promise<void> {
    const { content } = await this.store.request<Doc<Bill[]>>(getBills(month));
    const meta = content.meta as Omit<BillsMonth, 'bills'>;
    this.asked = month;
    this.month = { ...meta, bills: [...content.data] };
  }

  /** A month's bills for the Bills tab: those on screen, else read. */
  async openMonth(month?: string): Promise<void> {
    if (this.month && this.asked === month) return;
    await this.readMonth(month);
  }

  /** Add a bill not paid yet (B10): what it changes is read again. */
  async add(fields: BillFields): Promise<Bill> {
    const { content } = await this.store.request<Doc<Bill>>(addBill(fields));
    await this.changed();
    return content.data;
  }

  /**
   * A bill or a bill paid changed: the month's bills on screen and Home's
   * summary, if shown, are read again; the cached months when next shown.
   */
  async changed(): Promise<void> {
    this.store.markStale('bill');
    await Promise.all([
      this.month ? this.readMonth(this.asked) : null,
      this.homeSummary.changed(),
    ]);
  }
}

declare module '@ember/service' {
  interface Registry {
    bills: BillsService;
  }
}
