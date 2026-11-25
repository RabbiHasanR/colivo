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
    const { content } = await this.store.request<Bill[]>(listBills());
    return content;
  }

  async add(fields: BillFields): Promise<Bill> {
    const { content } = await this.store.request<Bill>(addBill(fields));
    return content;
  }

  async update(id: string, changes: BillChanges): Promise<Bill> {
    const { content } = await this.store.request<Bill>(updateBill(id, changes));
    return content;
  }

  async remove(id: string): Promise<Bill> {
    const { content } = await this.store.request<Bill>(removeBill(id));
    return content;
  }
}

declare module '@ember/service' {
  interface Registry {
    bills: BillsService;
  }
}
