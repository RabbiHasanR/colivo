import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import {
  addBill,
  editBill,
  getBill,
  getBillsToPay,
  removeBill,
  type Bill,
  type BillEditFields,
  type BillFields,
  type BillPage,
  type BillRemoveFields,
  type BillsToPay,
} from '../data/builders/bills';
import type { Doc } from '../data/builders/request';
import { DEFAULT_TIME_ZONE, thisMonth } from '../utils/months';
import type ContactsService from './contacts';
import type EntriesService from './entries';
import type HomeSummaryService from './home-summary';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  Bill,
  BillEditFields,
  BillFields,
  BillPage,
  BillRemoveFields,
  BillsToPay,
  ToPayLine,
} from '../data/builders/bills';

/** The bills the home owes (Phase 5, group 3). */
export default class BillsService extends Service {
  @service declare contacts: ContactsService;
  @service declare entries: EntriesService;
  @service declare homeSummary: HomeSummaryService;
  @service declare store: Store;

  /** The bill on its page, with its payments and history (B18). */
  @tracked opened: BillPage | null = null;

  /** Bills to pay on screen (B13); none once it closes. */
  @tracked toPay: BillsToPay | null = null;

  /** The month asked for when `toPay` was read. */
  private toPayAsked: string | undefined;

  /**
   * Read what the home owes in a month (its 1st), or this month (B13). This
   * month is asked for in one way, though the address may name it, so Add
   * expense finds it in the cache (B92).
   */
  async toPayIn(month?: string): Promise<BillsToPay> {
    const isThisMonth = month === thisMonth(new Date(), DEFAULT_TIME_ZONE);
    const { content } = await this.store.request<Doc<BillsToPay>>(
      getBillsToPay(isThisMonth ? undefined : month),
    );
    return { ...content.data };
  }

  /** Put a month's bills to pay on screen; the cards say what is left too. */
  showToPay(toPay: BillsToPay, month?: string): void {
    this.toPayAsked = month;
    this.toPay = toPay;
    this.entries.showStillToPay(toPay);
  }

  /** Read a month's bills to pay again now, kept or not, for the screen. */
  async readToPay(month?: string): Promise<void> {
    this.store.markStale('bills-to-pay');
    this.showToPay(await this.toPayIn(month), month);
  }

  /**
   * What the home still owes now, for Add expense's and Move money's bills
   * (B54): up to a minute old (B91).
   */
  async toPayNow(): Promise<BillsToPay> {
    const { content } =
      await this.store.request<Doc<BillsToPay>>(getBillsToPay());
    return { ...content.data };
  }

  /** Open a bill on its page (B18). */
  async open(id: string): Promise<void> {
    const { content } = await this.store.request<Doc<BillPage>>(getBill(id));
    this.opened = { ...content.data };
  }

  /** Change a bill (B18): its page, with its new history, is read again. */
  async edit(id: string, fields: BillEditFields): Promise<void> {
    await this.store.request<Doc<Bill>>(editBill(id, fields));
    this.contacts.addedWith(fields);
    await Promise.all([this.changed(), this.open(id)]);
  }

  /** Remove a bill (B18): it leaves the bills to pay. */
  async remove(id: string, fields: BillRemoveFields): Promise<void> {
    await this.store.request<Doc<Bill>>(removeBill(id, fields));
    await this.changed();
  }

  /**
   * Add a bill not paid yet (B10): what it changes is read again when next
   * shown. One saved to our bills with it is on their list then too (B58).
   */
  async add(fields: BillFields): Promise<Bill> {
    const { content } = await this.store.request<Doc<Bill>>(addBill(fields));
    if (fields.new_bill) this.store.markStale('bill-category');
    this.contacts.addedWith(fields);
    this.markStale();
    return content.data;
  }

  /**
   * A bill or a bill paid changed: the bills to pay, and the months of
   * Expenses, which say what is still to pay, are read again when next shown.
   */
  markStale(): void {
    this.store.markStale('entry');
    this.store.markStale('bills-to-pay');
  }

  /**
   * A bill changed on its page: the bills to pay and Home's summary, where
   * shown, are read again now. Expenses always shows what is still to pay in
   * its month, To pay opened or not (B77).
   */
  private async changed(): Promise<void> {
    this.markStale();
    const { summary, asked } = this.entries;
    const shown = summary ? asked.month : this.toPayAsked;
    await Promise.all([
      summary || this.toPay ? this.readToPay(shown) : null,
      this.homeSummary.changed(),
    ]);
  }
}

declare module '@ember/service' {
  interface Registry {
    bills: BillsService;
  }
}
