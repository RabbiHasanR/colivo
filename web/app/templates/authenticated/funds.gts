import type { TOC } from '@ember/component/template-only';
import FundsPage from '../../components/funds/funds-page';
import type { FundsModel } from '../../routes/authenticated/funds';

/** Funds (requirements.md → Funds in one place). */
const FundsTemplate: TOC<{ Args: { model: FundsModel } }> = <template>
  <FundsPage @month={{@model.month}} />
</template>;

export default FundsTemplate;
