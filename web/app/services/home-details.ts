import Service, { service } from '@ember/service';
import {
  addHomePhotos,
  changeRent,
  getHome,
  removeHomePhoto,
  removeRentChange,
  setLandlord,
  updateHome,
  type HomeChanges,
  type HomeDetails,
  type LandlordFields,
  type PublicHome,
  type RentChange,
} from '../data/builders/home';
import { listContacts, type Contact } from '../data/builders/contacts';
import type { Doc } from '../data/builders/request';
import type SessionService from './session';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  HomeChanges,
  HomeDetails,
  LandlordFields,
  PublicHome,
  Rent,
} from '../data/builders/home';

/** Home & landlord (Phase 2): the owner changes it, everyone reads it. */
export default class HomeDetailsService extends Service {
  @service declare store: Store;
  @service declare session: SessionService;

  async read(): Promise<HomeDetails> {
    const { content } = await this.store.request<Doc<HomeDetails>>(getHome());
    return content.data;
  }

  /** The home's facts, as a member sees them (B81). */
  async readPublic(): Promise<PublicHome> {
    const { content } = await this.store.request<Doc<PublicHome>>(getHome());
    return content.data;
  }

  /**
   * Before a photo shows full size: if its link has ended, read the home
   * again, and give the landlord's contact the new link too (B111).
   */
  async renewPhotoLinks(): Promise<void> {
    await this.store.renewIfOld(getHome());
    const { landlord } = this.store.plain<Partial<HomeDetails>>('home', 'home');
    if (!landlord) return;
    const { photo_url } = landlord;
    this.store.updateIfRead('contact', landlord.id, { photo_url });
  }

  /** Save the home; the sidebar and Contacts show it at once (B104, B105). */
  async change(changes: HomeChanges): Promise<HomeDetails> {
    const { content } = await this.store.request<Doc<HomeDetails>>(
      updateHome(changes),
    );
    const { name, address, landlord } = content.data;
    this.session.showHome({ name, address });
    if (landlord) {
      // Their start date follows the lease's.
      const { started_on } = landlord;
      this.store.updateIfRead('contact', landlord.id, { started_on });
    }
    if (changes.rent) this.rentChanged();
    return content.data;
  }

  /** Change the landlord's rent from a month; it joins the history (B83). */
  async changeRent(change: RentChange): Promise<HomeDetails> {
    const { content } = await this.store.request<Doc<HomeDetails>>(
      changeRent(change),
    );
    this.rentChanged();
    return content.data;
  }

  /**
   * The landlord's rent changes the rooms table's gap and share, and what is
   * to pay (Phase 5, B97): both are read when next shown.
   */
  private rentChanged(): void {
    this.store.markStale('room');
    this.store.markStale('bills-to-pay');
  }

  /** Remove a rent change that hasn't started (B101). */
  async removeRentChange(month: string): Promise<HomeDetails> {
    const { content } = await this.store.request<Doc<HomeDetails>>(
      removeRentChange(month),
    );
    return content.data;
  }

  /** Add photos of the home in one save (B108). */
  async addPhotos(attachmentIds: string[]): Promise<HomeDetails> {
    const { content } = await this.store.request<Doc<HomeDetails>>(
      addHomePhotos(attachmentIds),
    );
    return content.data;
  }

  async removePhoto(attachmentId: string): Promise<HomeDetails> {
    const { content } = await this.store.request<Doc<HomeDetails>>(
      removeHomePhoto(attachmentId),
    );
    return content.data;
  }

  async saveLandlord(fields: LandlordFields): Promise<Contact> {
    const { content } = await this.store.request<Doc<Contact>>(
      setLandlord(fields),
    );
    this.showLandlord(content.data.id);
    // Contacts lists them at once; the "Paid to" of our bills and of the bills
    // to pay is read when next shown.
    this.store.addToList(listContacts(), 'contact', content.data.id);
    this.store.markStale('bill-category');
    this.store.markStale('bills-to-pay');
    return content.data;
  }

  /**
   * The landlord (a contact) was saved, or their photo or documents changed:
   * the cached home shows them as they are now, with no new read (B72).
   */
  showLandlord(contactId: string): void {
    const landlord = this.store.plain<Contact>('contact', contactId);
    this.store.setField('home', 'home', 'landlord', landlord);
  }
}

declare module '@ember/service' {
  interface Registry {
    'home-details': HomeDetailsService;
  }
}
