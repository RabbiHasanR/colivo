import type { TOC } from '@ember/component/template-only';

/**
 * Expenses (colivo-design/web/WebExpenses.html): the Groceries or Grocery
 * fund tab under Expenses' header, or Give money under its own.
 */
const ExpensesTemplate: TOC<{ Args: { model: unknown } }> = <template>
  {{outlet}}
</template>;

export default ExpensesTemplate;
