import type { TOC } from '@ember/component/template-only';
import ExpensesHeader from '../../../components/expenses/expenses-header';
import GroceriesPage from '../../../components/expenses/groceries-page';
import type { ExpensesIndexModel } from '../../../routes/authenticated/expenses/index';

/** Expenses · Groceries (colivo-design/web/WebExpenses.html). */
const GroceriesTemplate: TOC<{ Args: { model: ExpensesIndexModel } }> =
  <template>
    <ExpensesHeader @month={{@model.month}} />
    <GroceriesPage @members={{@model.members}} />
  </template>;

export default GroceriesTemplate;
