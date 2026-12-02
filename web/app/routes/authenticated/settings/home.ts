import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type HomeDetailsService from '../../../services/home-details';
import type { HomeDetails, PublicHome } from '../../../services/home-details';
import type SessionService from '../../../services/session';

export interface HomeLandlordModel {
  /** For the owner and managers: everything. */
  details?: HomeDetails;
  canChange: boolean;
  /** For a member: the home's facts (B81). */
  publicHome?: PublicHome;
}

/** Home & landlord: the owner changes it, managers and members read it. */
export default class AuthenticatedSettingsHomeRoute extends Route {
  @service declare homeDetails: HomeDetailsService;
  @service declare session: SessionService;

  async model(): Promise<HomeLandlordModel> {
    return this.session.isOwnerOrManager
      ? {
          details: await this.homeDetails.read(),
          canChange: this.session.isOwner,
        }
      : { publicHome: await this.homeDetails.readPublic(), canChange: false };
  }
}
