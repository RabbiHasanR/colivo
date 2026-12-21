import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import { getSummary, type HomeSummary } from '../data/builders/home';
import type Store from './store';

/** Home's stat cards, from one small answer (Phase 4, B58). */
export default class HomeSummaryService extends Service {
  @service declare store: Store;

  /** The summary on Home; none once Home closes. */
  @tracked shown: HomeSummary | null = null;

  /** Read the summary (always from the API) for Home to show. */
  async read(): Promise<void> {
    const { content } = await this.store.request<HomeSummary>(getSummary());
    this.shown = content;
  }

  /** Money or meals changed: the summary on Home, if any, is read again. */
  async changed(): Promise<void> {
    if (this.shown) await this.read();
  }
}

declare module '@ember/service' {
  interface Registry {
    'home-summary': HomeSummaryService;
  }
}
