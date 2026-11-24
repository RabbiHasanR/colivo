import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type HomeRulesService from '../../../services/home-rules';
import type { HomeRules } from '../../../services/home-rules';

/** Home settings: the hub, with the home rules (none until first saved). */
export default class AuthenticatedSettingsIndexRoute extends Route {
  @service declare homeRules: HomeRulesService;

  model(): Promise<HomeRules | null> {
    return this.homeRules.read();
  }
}
