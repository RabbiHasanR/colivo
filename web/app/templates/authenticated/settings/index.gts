import type { TOC } from '@ember/component/template-only';
import SettingsPage from '../../../components/settings/settings-page';
import type { HomeRules } from '../../../services/home-rules';

const SettingsTemplate: TOC<{ Args: { model: HomeRules | null } }> = <template>
  <SettingsPage @rules={{@model}} />
</template>;

export default SettingsTemplate;
