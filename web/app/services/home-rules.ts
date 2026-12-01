import Service, { service } from '@ember/service';
import {
  getHomeRules,
  saveHomeRules,
  type HomeRules,
  type HomeRulesFields,
} from '../data/builders/home-rules';
import type { Doc } from '../data/builders/request';
import type Store from './store';

// For components, which don't import the data layer.
export type { HomeRules, HomeRulesFields } from '../data/builders/home-rules';

/** The home's rules (Phase 2): the owner saves them, managers read them. */
export default class HomeRulesService extends Service {
  @service declare store: Store;

  async read(): Promise<HomeRules | null> {
    const { content } =
      await this.store.request<Doc<HomeRules | null>>(getHomeRules());
    return content.data;
  }

  async saveRules(fields: HomeRulesFields): Promise<HomeRules> {
    const { content } = await this.store.request<Doc<HomeRules>>(
      saveHomeRules(fields),
    );
    // How rent is shared may change: the rooms table is read when next shown.
    this.store.markStale('room');
    return content.data;
  }
}

declare module '@ember/service' {
  interface Registry {
    'home-rules': HomeRulesService;
  }
}
