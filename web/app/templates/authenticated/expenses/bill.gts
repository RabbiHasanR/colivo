import type { TOC } from '@ember/component/template-only';
import BillPage from '../../../components/bills/bill-page';
import type AuthenticatedExpensesBillController from '../../../controllers/authenticated/expenses/bill';

/** A bill the home owes, on its own page (B18). */
const BillTemplate: TOC<{
  Args: { controller: AuthenticatedExpensesBillController };
}> = <template><BillPage @onRemoved={{@controller.removed}} /></template>;

export default BillTemplate;
