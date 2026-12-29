import Service, { service } from '@ember/service';
import {
  addBillCategory,
  listBillCategories,
  removeBillCategory,
  updateBillCategory,
  type BillCategory,
  type BillCategoryChanges,
  type BillCategoryFields,
} from '../data/builders/bill-categories';
import type { Doc } from '../data/builders/request';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  BillCategory,
  BillCategoryChanges,
  BillClass,
  BillCategoryFields,
} from '../data/builders/bill-categories';

/** The home's bills (Phase 2), for the owner and managers. */
export default class BillCategoriesService extends Service {
  @service declare store: Store;

  async list(): Promise<BillCategory[]> {
    const { content } =
      await this.store.request<Doc<BillCategory[]>>(listBillCategories());
    return content.data;
  }

  /**
   * Every bill save shows in the cached list at once (B72). Contacts lists
   * the bills each one is paid: read again when next shown, but only when the
   * bill is, or was, paid to someone (B137). So are the choices of an
   * expense's form, which name our bills (Phase 5, B111).
   */
  async add(fields: BillCategoryFields): Promise<BillCategory> {
    const { content } = await this.store.request<Doc<BillCategory>>(
      addBillCategory(fields),
    );
    this.store.addToList(
      listBillCategories(),
      'bill-category',
      content.data.id,
    );
    this.store.markStale('choices');
    if (fields.paid_to_contact_id) this.store.markStale('contact');
    return content.data;
  }

  async update(
    id: string,
    changes: BillCategoryChanges,
  ): Promise<BillCategory> {
    const listed = 'name' in changes && this.isPaidToSomeone(id);
    const { content } = await this.store.request<Doc<BillCategory>>(
      updateBillCategory(id, changes),
    );
    if (listed || 'paid_to_contact_id' in changes) {
      this.store.markStale('contact');
    }
    this.store.markStale('choices');
    // The bills to pay show its name and whom it is paid to.
    this.store.markStale('bills-to-pay');
    return content.data;
  }

  async remove(id: string): Promise<BillCategory> {
    const listed = this.isPaidToSomeone(id);
    const { content } = await this.store.request<Doc<BillCategory>>(
      removeBillCategory(id),
    );
    this.store.removeFromList(listBillCategories(), 'bill-category', id);
    this.store.markStale('choices');
    if (listed) this.store.markStale('contact');
    return content.data;
  }

  private isPaidToSomeone(id: string): boolean {
    return Boolean(
      this.store.plain<Partial<BillCategory>>('bill-category', id).paid_to,
    );
  }
}

declare module '@ember/service' {
  interface Registry {
    'bill-categories': BillCategoriesService;
  }
}
