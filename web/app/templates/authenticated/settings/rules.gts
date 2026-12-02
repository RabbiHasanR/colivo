import type { TOC } from '@ember/component/template-only';
import HomeRulesPage from '../../../components/settings/home-rules-page';
import type { HomeRules } from '../../../services/home-rules';

const SettingsTemplate: TOC<{ Args: { model: HomeRules | null } }> = <template>
  <HomeRulesPage @rules={{@model}} />
</template>;

export default SettingsTemplate;
