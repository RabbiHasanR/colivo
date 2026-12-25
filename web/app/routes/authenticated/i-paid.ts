import type Controller from '@ember/controller';
import Route from '@ember/routing/route';
import type Transition from '@ember/routing/transition';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { EntriesMonth } from '../../services/entries';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';

export interface IPaidModel {
  /** The home's funds, for who got the money. */
  funds: Fund[];
  /** This month's entries, for My recent. */
  month: EntriesMonth;
}

/** I paid (B4, B5): the funds and this month's entries. */
export default class AuthenticatedIPaidRoute extends Route {
  @service declare entries: EntriesService;
  @service declare funds: FundsService;

  async model(): Promise<IPaidModel> {
    const [funds, month] = await Promise.all([
      this.funds.list(),
      this.entries.thisMonth(),
    ]);
    return { funds, month };
  }

  override setupController(
    controller: Controller,
    model: IPaidModel,
    transition: Transition,
  ): void {
    super.setupController(controller, model, transition);
    this.funds.show(model.funds);
  }
}
