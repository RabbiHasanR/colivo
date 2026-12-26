import type { TOC } from '@ember/component/template-only';
import FundsPage from '../../../components/funds/old-funds-page';
import MonthHeader from '../../../components/layout/month-header';
import type { ExpensesModel } from '../../../routes/authenticated/expenses';

/** Expenses · Funds (colivo-design/web/WebGroceryFund.html). */
const FundsTemplate: TOC<{ Args: { model: ExpensesModel } }> = <template>
  <MonthHeader
    @title="Expenses"
    @eyebrow="Money still in someone's hands"
    @month={{@model.month}}
    data-test-expenses-month
  />
  <FundsPage />
</template>;

export default FundsTemplate;
