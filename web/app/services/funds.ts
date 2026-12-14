import Service, { service } from '@ember/service';
import { getFunds, saveKeepers, type Fund } from '../data/builders/funds';
import type { Doc } from '../data/builders/request';
import type Store from './store';

// For components, which don't import the data layer.
export type { Fund } from '../data/builders/funds';

/** The home's grocery fund and home fund (Phase 4, group 3). */
export default class FundsService extends Service {
  @service declare store: Store;

  /** The funds, grocery first, with their keepers (B12). */
  async list(): Promise<Fund[]> {
    const { content } = await this.store.request<Doc<Fund[]>>(getFunds());
    return content.data;
  }

  /** Make these members a fund's keepers (B13): the owner only. */
  async setKeepers(id: string, membershipIds: string[]): Promise<Fund> {
    const { content } = await this.store.request<Doc<Fund>>(
      saveKeepers(id, membershipIds),
    );
    return content.data;
  }
}

declare module '@ember/service' {
  interface Registry {
    funds: FundsService;
  }
}
