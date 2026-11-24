import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type RouterService from '@ember/routing/router-service';
import type SessionService from '../../services/session';

/** Home settings and its pages: the owner and managers; anyone else goes home. */
export default class AuthenticatedSettingsRoute extends Route {
  @service declare router: RouterService;
  @service declare session: SessionService;

  beforeModel(): void {
    if (!this.session.isOwnerOrManager) {
      this.router.transitionTo('authenticated.index');
    }
  }
}
