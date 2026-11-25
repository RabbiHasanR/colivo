import Service, { service } from '@ember/service';
import {
  getHomeRules,
  saveHomeRules,
  type HomeRules,
  type HomeRulesFields,
} from '../data/builders/home-rules';
import type Store from './store';

// For components, which don't import the data layer.
export type { HomeRules, HomeRulesFields } from '../data/builders/home-rules';

/** The home's rules (Phase 2): the owner saves them, managers read them. */
export default class HomeRulesService extends Service {
  @service declare store: Store;

  async read(): Promise<HomeRules | null> {
    const { content } = await this.store.request<HomeRules | null>(
      getHomeRules(),
    );
    return content ?? null;
  }

  async saveRules(fields: HomeRulesFields): Promise<HomeRules> {
    const { content } = await this.store.request<HomeRules>(
      saveHomeRules(fields),
    );
    return content;
  }
}

declare module '@ember/service' {
  interface Registry {
    'home-rules': HomeRulesService;
  }
}
