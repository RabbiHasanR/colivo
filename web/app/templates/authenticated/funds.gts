import type { TOC } from '@ember/component/template-only';
import FundsPage from '../../components/funds/funds-page';
import type AuthenticatedFundsController from '../../controllers/authenticated/funds';
import type { FundsModel } from '../../routes/authenticated/funds';

/** Funds (requirements.md → Funds in one place). */
const FundsTemplate: TOC<{
  Args: { model: FundsModel; controller: AuthenticatedFundsController };
}> = <template>
  <FundsPage
    @month={{@model.month}}
    @move={{@controller.move}}
    @fund={{@controller.fund}}
    @bill={{@controller.bill}}
  />
</template>;

export default FundsTemplate;
