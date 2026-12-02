import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type RouterService from '@ember/routing/router-service';

/** `/settings` was Home rules' address until each page got a sidebar link. */
export default class AuthenticatedSettingsIndexRoute extends Route {
  @service declare router: RouterService;

  beforeModel(): void {
    this.router.transitionTo('authenticated.settings.rules');
  }
}
