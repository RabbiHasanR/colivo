import type { TOC } from '@ember/component/template-only';
import FundsPage from '../../../components/funds/funds-page';
import type { ExpensesModel } from '../../../routes/authenticated/expenses';

/** Expenses · Grocery fund (colivo-design/web/WebGroceryFund.html). */
const FundsTemplate: TOC<{ Args: { model: ExpensesModel } }> = <template>
  <FundsPage @members={{@model.members}} />
</template>;

export default FundsTemplate;
