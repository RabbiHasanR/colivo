import type { TOC } from '@ember/component/template-only';
import GroceriesPage from '../../../components/expenses/groceries-page';
import type { ExpensesModel } from '../../../routes/authenticated/expenses';

/** Expenses · Groceries (colivo-design/web/WebExpenses.html). */
const GroceriesTemplate: TOC<{ Args: { model: ExpensesModel } }> = <template>
  <GroceriesPage @members={{@model.members}} />
</template>;

export default GroceriesTemplate;
