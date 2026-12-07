import Component from '@glimmer/component';
import { service } from '@ember/service';
import HomeRulesPage from '../../../components/settings/home-rules-page';
import MealSessionsCard from '../../../components/settings/meal-sessions-card';
import type { HomeRulesModel } from '../../../routes/authenticated/settings/rules';
import type SessionService from '../../../services/session';

/** Home rules, with the meal sessions above them. */
export default class SettingsRulesTemplate extends Component<{
  Args: { model: HomeRulesModel };
}> {
  @service declare session: SessionService;

  <template>
    <HomeRulesPage @rules={{@model.rules}}>
      <MealSessionsCard
        @sessions={{@model.sessions}}
        @defaults={{@model.defaults}}
        @canChange={{this.session.isOwnerOrManager}}
      />
    </HomeRulesPage>
  </template>
}
