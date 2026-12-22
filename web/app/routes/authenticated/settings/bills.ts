import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type BillCategoriesService from '../../../services/bill-categories';
import type { BillCategory } from '../../../services/bill-categories';
import type SessionService from '../../../services/session';

export interface BillsModel {
  bills: BillCategory[];
  /** A member reads the bills; the owner and managers change them (B79). */
  readOnly: boolean;
}

/** Bills & categories, for every member. */
export default class AuthenticatedSettingsBillsRoute extends Route {
  @service('bill-categories') declare billCategories: BillCategoriesService;
  @service declare session: SessionService;

  async model(): Promise<BillsModel> {
    return {
      bills: await this.billCategories.list(),
      readOnly: !this.session.isOwnerOrManager,
    };
  }
}
