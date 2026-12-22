import type { TOC } from '@ember/component/template-only';
import BillsTab from '../../../components/bills/bills-tab';
import ExpensesHeader from '../../../components/expenses/expenses-header';
import type { ExpensesModel } from '../../../routes/authenticated/expenses';

/** Expenses · Bills (colivo-design/mobile/Bazar.html, WebExpenses.html). */
const BillsTemplate: TOC<{ Args: { model: ExpensesModel } }> = <template>
  <ExpensesHeader @month={{@model.month}} />
  <BillsTab />
</template>;

export default BillsTemplate;
