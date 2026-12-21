import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import { getSummary, type HomeSummary } from '../data/builders/home';
import type Store from './store';

// For components, which don't import the data layer.
export type { HomeSummary } from '../data/builders/home';

/** Home's stat cards, from one small answer (Phase 4, B58). */
export default class HomeSummaryService extends Service {
  @service declare store: Store;

  /** The summary on Home; none once Home closes. */
  @tracked shown: HomeSummary | null = null;

  /** Read the summary, always from the API. */
  async read(): Promise<HomeSummary> {
    const { content } = await this.store.request<HomeSummary>(getSummary());
    return content;
  }

  /** Put a summary on Home. */
  show(summary: HomeSummary): void {
    this.shown = summary;
  }

  /** Money or meals changed: the summary on Home, if any, is read again. */
  async changed(): Promise<void> {
    if (this.shown) this.show(await this.read());
  }
}

declare module '@ember/service' {
  interface Registry {
    'home-summary': HomeSummaryService;
  }
}
