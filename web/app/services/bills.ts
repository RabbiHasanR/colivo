import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import {
  addBill,
  editBill,
  getBill,
  getBills,
  getBillsToPay,
  removeBill,
  type Bill,
  type BillEditFields,
  type BillFields,
  type BillPage,
  type BillRemoveFields,
  type BillsMonth,
  type BillsToPay,
} from '../data/builders/bills';
import type { Doc } from '../data/builders/request';
import type HomeSummaryService from './home-summary';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  Bill,
  BillEditFields,
  BillFields,
  BillPage,
  BillRemoveFields,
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

  /** The bill on its page, with its payments and history (B18). */
  @tracked opened: BillPage | null = null;

  /** Bills to pay on screen (B13); none once it closes. */
  @tracked toPay: BillsToPay | null = null;

  /** The month asked for when `toPay` was read. */
  private toPayAsked: string | undefined;

  /** Read Bills to pay for a month (its 1st), or this month (B13). */
  async readToPay(month?: string): Promise<void> {
    const { content } = await this.store.request<BillsToPay>(
      getBillsToPay(month),
    );
    this.toPayAsked = month;
    this.toPay = content;
  }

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

  /** Open a bill on its page (B18). */
  async open(id: string): Promise<void> {
    const { content } = await this.store.request<Doc<BillPage>>(getBill(id));
    this.opened = { ...content.data };
  }

  /** Change a bill (B18): its page, with its new history, is read again. */
  async edit(id: string, fields: BillEditFields): Promise<void> {
    await this.store.request<Doc<Bill>>(editBill(id, fields));
    await Promise.all([this.changed(), this.open(id)]);
  }

  /** Remove a bill (B18): it leaves the month and Bills to pay. */
  async remove(id: string, fields: BillRemoveFields): Promise<void> {
    await this.store.request<Doc<Bill>>(removeBill(id, fields));
    await this.changed();
  }

  /** Add a bill not paid yet (B10): what it changes is read again. */
  async add(fields: BillFields): Promise<Bill> {
    const { content } = await this.store.request<Doc<Bill>>(addBill(fields));
    await this.changed();
    return content.data;
  }

  /**
   * A bill or a bill paid changed: the month's bills, Bills to pay and
   * Home's summary, where shown, are read again; the cached months when
   * next shown.
   */
  async changed(): Promise<void> {
    this.store.markStale('bill');
    await Promise.all([
      this.month ? this.readMonth(this.asked) : null,
      this.toPay ? this.readToPay(this.toPayAsked) : null,
      this.homeSummary.changed(),
    ]);
  }
}

declare module '@ember/service' {
  interface Registry {
    bills: BillsService;
  }
}
