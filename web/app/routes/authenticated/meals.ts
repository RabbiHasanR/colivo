import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';

/** The meal grid (B12): the month in the URL, else this month. */
export default class AuthenticatedMealsRoute extends Route {
  @service declare meals: MealsService;

  queryParams = { month: { refreshModel: true } };

  async model({ month }: { month?: string | null }): Promise<void> {
    await this.meals.readMonth(month ?? undefined);
  }
}
