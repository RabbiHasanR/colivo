import type Controller from '@ember/controller';
import Route from '@ember/routing/route';
import type Transition from '@ember/routing/transition';
import { service } from '@ember/service';
import type FundsService from '../../services/funds';
import type HomeSummaryService from '../../services/home-summary';
import type MealsService from '../../services/meals';
import type SessionService from '../../services/session';
import type { Me } from '../../services/session';
import { DEFAULT_TIME_ZONE, thisMonthLabel } from '../../utils/months';

export interface HomeModel {
  me: Me;
  /** Whether they are the owner or a manager. */
  runsHome: boolean;
  /** The month the home is in: `November 2026`. */
  month: string;
}

/**
 * The home page. It opens at once: each card reads its own data and shows
 * a placeholder meanwhile (B63).
 */
export default class AuthenticatedIndexRoute extends Route {
  @service declare session: SessionService;
  @service declare funds: FundsService;
  @service declare homeSummary: HomeSummaryService;
  @service declare meals: MealsService;

  model(): HomeModel {
    return {
      me: this.session.me as Me,
      runsHome: this.session.isOwnerOrManager,
      month: thisMonthLabel(new Date(), DEFAULT_TIME_ZONE),
    };
  }

  /** Home starts empty: nothing of another page or home shows meanwhile. */
  override setupController(
    controller: Controller,
    model: HomeModel,
    transition: Transition,
  ): void {
    super.setupController(controller, model, transition);
    this.funds.shown = null;
    this.funds.inOut = null;
    this.homeSummary.shown = null;
    this.meals.today = null;
  }

  /** The funds and the summary on screen: none once Home closes. */
  override deactivate(): void {
    this.funds.shown = null;
    this.funds.inOut = null;
    this.homeSummary.shown = null;
  }
}
