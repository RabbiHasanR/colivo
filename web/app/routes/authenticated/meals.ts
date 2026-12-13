import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import type SessionService from '../../services/session';

/**
 * The meal grid (B12): the month in the URL, else this month; today's
 * meals for the Today card (B19), usually still cached from Home; and the
 * open change requests: everyone's for the owner and managers (B41), a
 * member's own for their grid (B86); and members' away requests for the
 * owner and managers (B16).
 */
export default class AuthenticatedMealsRoute extends Route {
  @service declare meals: MealsService;
  @service declare session: SessionService;

  queryParams = { month: { refreshModel: true } };

  async model({ month }: { month?: string | null }): Promise<void> {
    await Promise.all([
      this.meals.readMonth(month ?? undefined),
      this.meals.readToday(),
      this.meals.readRequests(),
      ...(this.session.isOwnerOrManager ? [this.meals.readAwayRequests()] : []),
    ]);
  }
}
