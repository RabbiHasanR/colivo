import Service, { service } from '@ember/service';
import {
  addHomePhoto,
  getHome,
  removeHomePhoto,
  setLandlord,
  updateHome,
  type HomeChanges,
  type HomeDetails,
  type LandlordFields,
} from '../data/builders/home';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  HomeChanges,
  HomeDetails,
  LandlordFields,
} from '../data/builders/home';

/** Home & landlord (Phase 2): the owner changes it, managers read it. */
export default class HomeDetailsService extends Service {
  @service declare store: Store;

  async read(): Promise<HomeDetails> {
    const { content } = await this.store.request<HomeDetails>(getHome());
    return content;
  }

  async change(changes: HomeChanges): Promise<HomeDetails> {
    const { content } = await this.store.request<HomeDetails>(
      updateHome(changes),
    );
    return content;
  }

  /** Add a photo of the home (Phase 2). */
  async addPhoto(attachmentId: string): Promise<HomeDetails> {
    const { content } = await this.store.request<HomeDetails>(
      addHomePhoto(attachmentId),
    );
    return content;
  }

  async removePhoto(attachmentId: string): Promise<HomeDetails> {
    const { content } = await this.store.request<HomeDetails>(
      removeHomePhoto(attachmentId),
    );
    return content;
  }

  async saveLandlord(fields: LandlordFields): Promise<unknown> {
    const { content } = await this.store.request<unknown>(setLandlord(fields));
    return content;
  }
}

declare module '@ember/service' {
  interface Registry {
    'home-details': HomeDetailsService;
  }
}
