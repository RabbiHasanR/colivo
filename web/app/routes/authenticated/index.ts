import type Controller from '@ember/controller';
import Route from '@ember/routing/route';
import type Transition from '@ember/routing/transition';
import { service } from '@ember/service';
import type CurrentHomeService from '../../services/current-home';
import type { Setup } from '../../services/current-home';
import type EntriesService from '../../services/entries';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import type HomeSummaryService from '../../services/home-summary';
import type MealsService from '../../services/meals';
import type MembersService from '../../services/members';
import type SessionService from '../../services/session';
import type { Me } from '../../services/session';
import { fundOf, heldBy } from '../../utils/funds';
import { DEFAULT_TIME_ZONE, thisMonthLabel } from '../../utils/months';

export interface HomeModel {
  me: Me;
  /** The setup checklist: for the owner and managers, until it is done. */
  setup: Setup | null;
  /** Whether they are the owner or a manager. */
  runsHome: boolean;
  /** The month the home is in: `November 2026`. */
  month: string;
  /**
   * The funds, for a member's "you hold" cards (B24, B34) and Add
   * groceries' Paid from (B43).
   */
  funds?: Fund[] | null;
  /** The home's current members, for a holder's Whose money (B54). */
  members?: Array<{ id: string; name: string }>;
}

/** The home page. */
export default class AuthenticatedIndexRoute extends Route {
  @service declare session: SessionService;
  @service declare currentHome: CurrentHomeService;
  @service declare entries: EntriesService;
  @service declare funds: FundsService;
  @service declare homeSummary: HomeSummaryService;
  @service declare meals: MealsService;
  @service declare members: MembersService;

  async model(): Promise<HomeModel> {
    const me = this.session.me as Me;
    const runsHome = this.session.isOwnerOrManager;
    // The checklist is for the owner and managers, until setup is done (B65).
    const setup =
      runsHome && !me.home.setup_done
        ? await this.currentHome.loadSetup()
        : null;
    // Home shows `meals.today`, which saves keep up to date, the stat
    // cards' summary (B58) and my entries someone else rejected or deleted
    // as Your entries (B44); for the owner and managers the open change and
    // away requests and the entries waiting for them as Needs you (B89,
    // B16, B3); for a member, what they hold of the funds (B24).
    const funds = this.funds.list();
    await Promise.all([
      this.meals.readToday(),
      this.homeSummary.read(),
      this.entries.readUpdates(),
      funds,
      ...(runsHome
        ? [
            this.meals.readRequests(),
            this.meals.readAwayRequests(),
            this.entries.readWaiting(),
          ]
        : []),
    ]);
    const read = await funds;
    // A member holding the grocery fund confirms money put in for them
    // (B18), and says who gave money they got (B17); a holder of either
    // fund confirms cash handed to them (B34). The staff read what waits
    // for them above.
    const holds =
      !runsHome &&
      Boolean(
        heldBy(fundOf(read, 'grocery'), me.membership.id) ??
        heldBy(fundOf(read, 'home'), me.membership.id),
      );
    const [, members] = holds
      ? await Promise.all([this.entries.readWaiting(), this.members.current()])
      : [null, []];
    return {
      me,
      setup,
      runsHome,
      month: thisMonthLabel(new Date(), DEFAULT_TIME_ZONE),
      funds: read,
      members,
    };
  }

  override setupController(
    controller: Controller,
    model: HomeModel,
    transition: Transition,
  ): void {
    super.setupController(controller, model, transition);
    if (model.funds) this.funds.show(model.funds);
  }

  /** The funds and the summary on screen: none once Home closes. */
  override deactivate(): void {
    this.funds.shown = null;
    this.homeSummary.shown = null;
  }
}
