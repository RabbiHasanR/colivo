import type { TOC } from '@ember/component/template-only';
import HomeFacts from '../../../components/settings/home-facts';
import HomePage from '../../../components/settings/home-page';
import type { HomeLandlordModel } from '../../../routes/authenticated/settings/home';

const HomeTemplate: TOC<{ Args: { model: HomeLandlordModel } }> = <template>
  {{#if @model.details}}
    <HomePage @details={{@model.details}} @canChange={{@model.canChange}} />
  {{else if @model.publicHome}}
    <HomeFacts @home={{@model.publicHome}} />
  {{/if}}
</template>;

export default HomeTemplate;
