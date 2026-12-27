import Route from '@ember/routing/route';
import type Transition from '@ember/routing/transition';
import { service } from '@ember/service';
import type AuthenticatedFundsController from '../../controllers/authenticated/funds';
import type EntriesService from '../../services/entries';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';

export interface FundsModel {
  /** The month asked for: none for this month. */
  month: string | undefined;
  /** The month's funds, put on screen. */
  funds: Fund[];
}

/**
 * Funds (Phase 5, B62): each fund's cash and the money that moved in a
 * month, the one in the URL, else this month.
 */
export default class AuthenticatedFundsRoute extends Route {
  @service declare entries: EntriesService;
  @service declare funds: FundsService;

  queryParams = { month: { refreshModel: true } };

  async model({ month }: { month?: string | null }): Promise<FundsModel> {
    const asked = month ?? undefined;
    const [funds] = await Promise.all([
      this.funds.list(asked),
      this.entries.openMoves(asked),
    ]);
    return { month: asked, funds };
  }

  override setupController(
    controller: AuthenticatedFundsController,
    model: FundsModel,
    transition: Transition,
  ): void {
    super.setupController(controller, model, transition);
    this.funds.show(model.funds, model.month);
  }

  /** Funds next opens without the form, whatever was open on it. */
  override resetController(
    controller: AuthenticatedFundsController,
    isExiting: boolean,
  ): void {
    if (!isExiting) return;
    controller.move = null;
    controller.fund = null;
    controller.bill = null;
  }

  /** What the services show is on screen: none once Funds closes. */
  override deactivate(): void {
    this.entries.moves = null;
    this.funds.shown = null;
  }
}
