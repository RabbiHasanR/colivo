import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type HomeRulesService from '../../../services/home-rules';
import type { HomeRules } from '../../../services/home-rules';

/** Home rules (none until first saved): the owner changes them, all read them. */
export default class AuthenticatedSettingsRulesRoute extends Route {
  @service declare homeRules: HomeRulesService;

  model(): Promise<HomeRules | null> {
    return this.homeRules.read();
  }
}
