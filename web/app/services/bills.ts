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
   * Every bill save shows in the cached list at once (B72); the contacts'
   * "bills they're paid for" are read again when next shown.
   */
  async add(fields: BillFields): Promise<Bill> {
    const { content } = await this.store.request<Doc<Bill>>(addBill(fields));
    this.store.addToList(listBills(), 'bill', content.data.id);
    this.store.markStale('contact');
    return content.data;
  }

  async update(id: string, changes: BillChanges): Promise<Bill> {
    const { content } = await this.store.request<Doc<Bill>>(
      updateBill(id, changes),
    );
    this.store.markStale('contact');
    return content.data;
  }

  async remove(id: string): Promise<Bill> {
    const { content } = await this.store.request<Doc<Bill>>(removeBill(id));
    this.store.removeFromList(listBills(), 'bill', id);
    this.store.markStale('contact');
    return content.data;
  }
}

declare module '@ember/service' {
  interface Registry {
    bills: BillsService;
  }
}
