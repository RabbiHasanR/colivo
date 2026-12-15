import type { TOC } from '@ember/component/template-only';
import FundsPage from '../../../components/settings/funds-page';
import type { FundsModel } from '../../../routes/authenticated/settings/funds';

const FundsTemplate: TOC<{ Args: { model: FundsModel } }> = <template>
  <FundsPage
    @funds={{@model.funds}}
    @members={{@model.members}}
    @canChange={{@model.canChange}}
  />
</template>;

export default FundsTemplate;
