import type { TOC } from '@ember/component/template-only';

/**
 * Expenses (colivo-design/web/WebExpenses.html): its lists, or a bill, an
 * entry or a return on its own page.
 */
const ExpensesTemplate: TOC<{ Args: { model: unknown } }> = <template>
  {{outlet}}
</template>;

export default ExpensesTemplate;
