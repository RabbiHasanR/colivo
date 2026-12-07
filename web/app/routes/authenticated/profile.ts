import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import type { MealDefaults } from '../../services/meals';
import type SessionService from '../../services/session';

/**
 * My profile: anyone logged in. It shows who you are as the app knows it,
 * read again by the same rule as every page (B71), and your default meals
 * (B44). Your ID document is read only when you view it (B94).
 */
export default class AuthenticatedProfileRoute extends Route {
  @service declare session: SessionService;
  @service declare meals: MealsService;

  async model(): Promise<MealDefaults> {
    const [, defaults] = await Promise.all([
      this.session.keepMeFresh(),
      this.meals.readDefaults(),
    ]);
    return defaults;
  }
}
