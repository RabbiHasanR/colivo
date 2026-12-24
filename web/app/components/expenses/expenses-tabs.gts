import type { TOC } from '@ember/component/template-only';
import { LinkTo } from '@ember/routing';
import { eq } from '../../utils/template';
import { SEGMENT_TRACK, segmentClasses } from '../ui/segment-classes';

interface ExpensesTabsSignature {
  /** The tab on screen. */
  Args: { current: 'groceries' | 'bills' | 'funds' };
}

/**
 * Expenses' tabs (colivo-design/web/WebExpenses.html): Groceries, Bills
 * (Phase 5) and Funds (B55). Each keeps the month chosen (B23).
 */
const ExpensesTabs: TOC<ExpensesTabsSignature> = <template>
  <nav aria-label="Expenses" class="inline-flex {{SEGMENT_TRACK}}">
    <LinkTo
      @route="authenticated.expenses.index"
      class={{segmentClasses (eq @current "groceries")}}
      aria-current={{if (eq @current "groceries") "page"}}
      data-test-expenses-tab="groceries"
    >Groceries</LinkTo>
    <LinkTo
      @route="authenticated.expenses.bills"
      class={{segmentClasses (eq @current "bills")}}
      aria-current={{if (eq @current "bills") "page"}}
      data-test-expenses-tab="bills"
    >Bills</LinkTo>
    <LinkTo
      @route="authenticated.expenses.funds"
      class={{segmentClasses (eq @current "funds")}}
      aria-current={{if (eq @current "funds") "page"}}
      data-test-expenses-tab="funds"
    >Funds</LinkTo>
  </nav>
</template>;

export default ExpensesTabs;
