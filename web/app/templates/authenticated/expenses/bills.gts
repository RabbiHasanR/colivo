import type { TOC } from '@ember/component/template-only';
import BillsTab from '../../../components/bills/bills-tab';
import ExpensesHeader from '../../../components/expenses/expenses-header';
import type { ExpensesBillsModel } from '../../../routes/authenticated/expenses/bills';

/** Expenses · Bills (colivo-design/mobile/Bazar.html, WebExpenses.html). */
const BillsTemplate: TOC<{ Args: { model: ExpensesBillsModel } }> = <template>
  <ExpensesHeader @month={{@model.month}} />
  <BillsTab @categories={{@model.categories}} />
</template>;

export default BillsTemplate;
