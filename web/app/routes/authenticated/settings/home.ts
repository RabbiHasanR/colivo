import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type HomeDetailsService from '../../../services/home-details';
import type { HomeDetails } from '../../../services/home-details';
import type SessionService from '../../../services/session';

/** Settings · Home & landlord: the owner changes it, managers read it. */
export default class AuthenticatedSettingsHomeRoute extends Route {
  @service declare homeDetails: HomeDetailsService;
  @service declare session: SessionService;

  async model(): Promise<{ details: HomeDetails; canChange: boolean }> {
    return {
      details: await this.homeDetails.read(),
      canChange: this.session.isOwner,
    };
  }
}
