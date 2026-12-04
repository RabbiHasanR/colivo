import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type BillsService from '../../../services/bills';
import type { Bill } from '../../../services/bills';
import type SessionService from '../../../services/session';

export interface BillsModel {
  bills: Bill[];
  /** A member reads the bills; the owner and managers change them (B79). */
  readOnly: boolean;
}

/** Bills & categories, for every member. */
export default class AuthenticatedSettingsBillsRoute extends Route {
  @service declare bills: BillsService;
  @service declare session: SessionService;

  async model(): Promise<BillsModel> {
    return {
      bills: await this.bills.list(),
      readOnly: !this.session.isOwnerOrManager,
    };
  }
}
