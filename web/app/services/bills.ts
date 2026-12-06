import Service, { service } from '@ember/service';
import {
  addBill,
  listBills,
  removeBill,
  updateBill,
  type Bill,
  type BillChanges,
  type BillFields,
} from '../data/builders/bills';
import type { Doc } from '../data/builders/request';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  Bill,
  BillChanges,
  BillClass,
  BillFields,
} from '../data/builders/bills';

/** The home's bills (Phase 2), for the owner and managers. */
export default class BillsService extends Service {
  @service declare store: Store;

  async list(): Promise<Bill[]> {
    const { content } = await this.store.request<Doc<Bill[]>>(listBills());
    return content.data;
  }

  /**
   * Every bill save shows in the cached list at once (B72). Contacts lists
   * the bills each one is paid: read again when next shown, but only when the
   * bill is, or was, paid to someone (B137).
   */
  async add(fields: BillFields): Promise<Bill> {
    const { content } = await this.store.request<Doc<Bill>>(addBill(fields));
    this.store.addToList(listBills(), 'bill', content.data.id);
    if (fields.paid_to_contact_id) this.store.markStale('contact');
    return content.data;
  }

  async update(id: string, changes: BillChanges): Promise<Bill> {
    const listed = 'name' in changes && this.isPaidToSomeone(id);
    const { content } = await this.store.request<Doc<Bill>>(
      updateBill(id, changes),
    );
    if (listed || 'paid_to_contact_id' in changes) {
      this.store.markStale('contact');
    }
    return content.data;
  }

  async remove(id: string): Promise<Bill> {
    const listed = this.isPaidToSomeone(id);
    const { content } = await this.store.request<Doc<Bill>>(removeBill(id));
    this.store.removeFromList(listBills(), 'bill', id);
    if (listed) this.store.markStale('contact');
    return content.data;
  }

  private isPaidToSomeone(id: string): boolean {
    return Boolean(this.store.plain<Partial<Bill>>('bill', id).paid_to);
  }
}

declare module '@ember/service' {
  interface Registry {
    bills: BillsService;
  }
}
