import type { TOC } from '@ember/component/template-only';
import GiveMoneyPage from '../../../components/funds/give-money-page';
import PageHeader from '../../../components/ui/page-header';
import type { ExpensesGiveModel } from '../../../routes/authenticated/expenses/give';

/** Give money (colivo-design/web/WebGiveMoney.html), for groceries. */
const GiveTemplate: TOC<{ Args: { model: ExpensesGiveModel } }> = <template>
  <div class="flex flex-col gap-1">
    <PageHeader
      @title="Give money"
      @back="Funds"
      @route="authenticated.expenses.funds"
      data-test-back-to-funds
    />
    <p class="text-[13px] text-muted">Hand cash to a member who will shop. They
      can spend only what you give.</p>
  </div>
  <GiveMoneyPage @members={{@model.members}} />
</template>;

export default GiveTemplate;
