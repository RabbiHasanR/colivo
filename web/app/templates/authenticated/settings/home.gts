import type { TOC } from '@ember/component/template-only';
import HomePage from '../../../components/settings/home-page';
import type { HomeDetails } from '../../../services/home-details';

const HomeTemplate: TOC<{
  Args: { model: { details: HomeDetails; canChange: boolean } };
}> = <template>
  <HomePage @details={{@model.details}} @canChange={{@model.canChange}} />
</template>;

export default HomeTemplate;
