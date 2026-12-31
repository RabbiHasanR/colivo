import type { TOC } from '@ember/component/template-only';
import { hash } from '@ember/helper';
import { LinkTo } from '@ember/routing';
import Card from '../ui/card';

const ACTION =
  'inline-flex min-h-11 items-center justify-center rounded-field bg-primary-tint px-2 text-[13px] font-semibold text-primary';

/**
 * Home's Quick actions (colivo-design/web/WebManagerHome.html), the same for
 * everyone (Phase 5, B72): Add expense and Move money open their forms, on
 * Expenses (B54) and Funds (B64), and To pay lists the bills (B60).
 */
const QuickActions: TOC<Record<string, never>> = <template>
  <Card aria-label="Quick actions" data-test-quick-actions>
    <h2 class="px-4 pt-3.5 pb-1.5 text-base font-semibold">Quick actions</h2>
    <div class="grid grid-cols-2 gap-2 px-4 pb-4">
      <LinkTo
        @route="authenticated.expenses.index"
        @query={{hash add="groceries" month=null}}
        class={{ACTION}}
        data-test-quick-add-expense
      >Add expense</LinkTo>
      <LinkTo
        @route="authenticated.funds"
        @query={{hash move="put" month=null}}
        class={{ACTION}}
        data-test-quick-move-money
      >Move money</LinkTo>
      <LinkTo
        @route="authenticated.expenses.index"
        @query={{hash tab="to-pay" month=null}}
        class={{ACTION}}
        data-test-quick-to-pay
      >To pay</LinkTo>
    </div>
  </Card>
</template>;

export default QuickActions;
