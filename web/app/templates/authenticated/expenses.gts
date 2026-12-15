import type { TOC } from '@ember/component/template-only';
import ExpensesHeader from '../../components/expenses/expenses-header';

/**
 * Expenses (colivo-design/web/WebExpenses.html): the header and month
 * picker, above the Groceries or Grocery fund tab.
 */
const ExpensesTemplate: TOC<{ Args: { model: unknown } }> = <template>
  <ExpensesHeader />
  {{outlet}}
</template>;

export default ExpensesTemplate;
