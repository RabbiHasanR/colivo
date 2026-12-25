import type { TOC } from '@ember/component/template-only';
import ExpensesHeader from '../../../components/expenses/expenses-header';
import ExpensesPage from '../../../components/expenses/expenses-page';
import type AuthenticatedExpensesIndexController from '../../../controllers/authenticated/expenses/index';
import type { ExpensesIndexModel } from '../../../routes/authenticated/expenses/index';

/** Expenses (colivo-design/web/WebExpenses.html). */
const ExpensesTemplate: TOC<{
  Args: {
    model: ExpensesIndexModel;
    controller: AuthenticatedExpensesIndexController;
  };
}> = <template>
  <ExpensesHeader @month={{@model.month}} />
  <ExpensesPage @tab={{@controller.tab}} @members={{@model.members}} />
</template>;

export default ExpensesTemplate;
