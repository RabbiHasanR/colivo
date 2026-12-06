import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type SessionService from '../../services/session';

/**
 * My profile: anyone logged in. It shows who you are as the app knows it,
 * read again by the same rule as every page (B71). Your ID document is read
 * only when you view it (B94).
 */
export default class AuthenticatedProfileRoute extends Route {
  @service declare session: SessionService;

  model(): Promise<void> {
    return this.session.keepMeFresh();
  }
}
