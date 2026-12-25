import type { TOC } from '@ember/component/template-only';
import { hash } from '@ember/helper';
import { LinkTo } from '@ember/routing';
import { eq } from '../../utils/template';
import { SEGMENT_TRACK, segmentClasses } from '../ui/segment-classes';

/** Expenses' lists, by their tab in the address. */
const LISTS = [
  { tab: 'all', label: 'All' },
  { tab: 'groceries', label: 'Groceries' },
  { tab: 'bills', label: 'Bills and household' },
];

/** "To pay · 3", or "To pay" with nothing left or not known (B60). */
const toPayLabel = (left: number | undefined): string =>
  left ? `To pay · ${left}` : 'To pay';

interface ExpensesTabsSignature {
  Args: {
    /** The tab on screen: 'all', 'groceries', 'bills', 'to-pay' or 'funds'. */
    current: string;
    /** How many bills are left to pay, where that is known. */
    toPay?: number;
  };
}

/**
 * Expenses' tabs (colivo-design/web/WebExpenses.html; Phase 5, B52), and
 * beside them Funds until it has its own page (group 11). Each keeps the
 * month chosen (B23).
 */
const ExpensesTabs: TOC<ExpensesTabsSignature> = <template>
  <nav aria-label="Expenses" class="inline-flex flex-wrap {{SEGMENT_TRACK}}">
    {{#each LISTS as |list|}}
      <LinkTo
        @route="authenticated.expenses.index"
        @query={{hash tab=list.tab}}
        class={{segmentClasses (eq @current list.tab)}}
        aria-current={{if (eq @current list.tab) "page"}}
        data-test-expenses-tab={{list.tab}}
      >{{list.label}}</LinkTo>
    {{/each}}
    <LinkTo
      @route="authenticated.expenses.index"
      @query={{hash tab="to-pay"}}
      class={{segmentClasses (eq @current "to-pay")}}
      aria-current={{if (eq @current "to-pay") "page"}}
      data-test-expenses-tab="to-pay"
    >{{toPayLabel @toPay}}</LinkTo>
    <LinkTo
      @route="authenticated.expenses.funds"
      class={{segmentClasses (eq @current "funds")}}
      aria-current={{if (eq @current "funds") "page"}}
      data-test-expenses-tab="funds"
    >Funds</LinkTo>
  </nav>
</template>;

export default ExpensesTabs;
