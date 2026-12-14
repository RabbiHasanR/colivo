import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type CurrentHomeService from '../../services/current-home';
import type { Setup } from '../../services/current-home';
import type EntriesService from '../../services/entries';
import type MealsService from '../../services/meals';
import type SessionService from '../../services/session';
import type { Me } from '../../services/session';
import { DEFAULT_TIME_ZONE, thisMonthLabel } from '../../utils/months';

export interface HomeModel {
  me: Me;
  /** The setup checklist: for the owner and managers, until it is done. */
  setup: Setup | null;
  /** Whether they are the owner or a manager. */
  runsHome: boolean;
  /** The month the home is in: `November 2026`. */
  month: string;
}

/** The home page. */
export default class AuthenticatedIndexRoute extends Route {
  @service declare session: SessionService;
  @service declare currentHome: CurrentHomeService;
  @service declare entries: EntriesService;
  @service declare meals: MealsService;

  async model(): Promise<HomeModel> {
    const me = this.session.me as Me;
    // The checklist is for the owner and managers, until setup is done (B65).
    const setup =
      this.session.isOwnerOrManager && !me.home.setup_done
        ? await this.currentHome.loadSetup()
        : null;
    // Home shows `meals.today`, which saves keep up to date, and for the
    // owner and managers the open change and away requests and the entries
    // waiting for them as Needs you (B89, B16, B3).
    await Promise.all([
      this.meals.readToday(),
      ...(this.session.isOwnerOrManager
        ? [
            this.meals.readRequests(),
            this.meals.readAwayRequests(),
            this.entries.readWaiting(),
          ]
        : []),
    ]);
    return {
      me,
      setup,
      runsHome: this.session.isOwnerOrManager,
      month: thisMonthLabel(new Date(), DEFAULT_TIME_ZONE),
    };
  }
}
