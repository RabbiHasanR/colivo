import type { TOC } from '@ember/component/template-only';
import ExpensesPage from '../../../components/expenses/expenses-page';
import type AuthenticatedExpensesIndexController from '../../../controllers/authenticated/expenses/index';
import type { ExpensesModel } from '../../../routes/authenticated/expenses';

/** Expenses (colivo-design/web/WebExpenses.html). */
const ExpensesTemplate: TOC<{
  Args: {
    model: ExpensesModel;
    controller: AuthenticatedExpensesIndexController;
  };
}> = <template>
  <ExpensesPage
    @month={{@model.month}}
    @tab={{@controller.tab}}
    @add={{@controller.add}}
    @bill={{@controller.bill}}
    @name={{@controller.name}}
    @from={{@controller.from}}
  />
</template>;

export default ExpensesTemplate;
