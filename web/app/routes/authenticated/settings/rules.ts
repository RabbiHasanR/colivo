import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type HomeRulesService from '../../../services/home-rules';
import type { HomeRules } from '../../../services/home-rules';
import type MealsService from '../../../services/meals';
import type { MealSession } from '../../../services/meals';

export interface HomeRulesModel {
  /** None until first saved: the owner changes them, all read them. */
  rules: HomeRules | null;
  /** Breakfast, Lunch and Dinner, each on or off, with its weight (B26). */
  sessions: MealSession[];
}

/** Home rules and the meal sessions, read together. */
export default class AuthenticatedSettingsRulesRoute extends Route {
  @service declare homeRules: HomeRulesService;
  @service declare meals: MealsService;

  async model(): Promise<HomeRulesModel> {
    const [rules, sessions] = await Promise.all([
      this.homeRules.read(),
      this.meals.readSessions(),
    ]);
    return { rules, sessions };
  }
}
