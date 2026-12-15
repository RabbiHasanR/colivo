import type { TOC } from '@ember/component/template-only';
import GiveMoneyPage from '../../../components/funds/give-money-page';
import type { ExpensesModel } from '../../../routes/authenticated/expenses';

/** Give money (colivo-design/web/WebGiveMoney.html), for groceries. */
const GiveTemplate: TOC<{ Args: { model: ExpensesModel } }> = <template>
  <header class="flex flex-col gap-1">
    <p class="text-[13px] text-muted">Hand cash to a member who will shop. They
      can spend only what you give.</p>
    <h1 class="text-3xl font-semibold">Give money</h1>
  </header>
  <GiveMoneyPage @members={{@model.members}} />
</template>;

export default GiveTemplate;
