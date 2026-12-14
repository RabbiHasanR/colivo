import type { TOC } from '@ember/component/template-only';
import GroceriesPage from '../../components/expenses/groceries-page';
import type { ExpensesModel } from '../../routes/authenticated/expenses';

/** Expenses (colivo-design/web/WebExpenses.html): Groceries in Phase 4. */
const ExpensesTemplate: TOC<{ Args: { model: ExpensesModel } }> = <template>
  <GroceriesPage @members={{@model.members}} @holders={{@model.holders}} />
</template>;

export default ExpensesTemplate;
