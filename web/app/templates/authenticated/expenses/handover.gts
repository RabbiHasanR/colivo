import type { TOC } from '@ember/component/template-only';
import HandoverPage from '../../../components/funds/handover-page';
import PageHeader from '../../../components/ui/page-header';
import type AuthenticatedExpensesHandoverController from '../../../controllers/authenticated/expenses/handover';

/** Hand over cash (colivo-design/web/WebHandover.html). */
const HandoverTemplate: TOC<{
  Args: { controller: AuthenticatedExpensesHandoverController };
}> = <template>
  <PageHeader
    @title="Hand over cash"
    @back="Funds"
    @route="authenticated.expenses.funds"
  />
  <HandoverPage @fund={{@controller.fund}} />
</template>;

export default HandoverTemplate;
