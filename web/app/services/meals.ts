import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import { getTodaysMeals, type TodaysMeals } from '../data/builders/meals';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  MealCount,
  TodayMember,
  TodaySession,
  TodaysMeals,
} from '../data/builders/meals';

/** Meals (Phase 3): today's meals on Home. */
export default class MealsService extends Service {
  @service declare store: Store;

  /**
   * Today's meals as Home shows them: a plain copy of the cached record, so
   * emptying the cache (switching home) never takes them off the page.
   */
  @tracked today: TodaysMeals | null = null;

  /** Read today's meals (from the cache while fresh) for Home to show. */
  async readToday(): Promise<void> {
    await this.store.request(getTodaysMeals());
    this.today = this.store.plain<TodaysMeals>('todays-meals', 'todays-meals');
  }
}

declare module '@ember/service' {
  interface Registry {
    meals: MealsService;
  }
}
