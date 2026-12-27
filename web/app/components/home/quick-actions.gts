import Component from '@glimmer/component';
import { hash } from '@ember/helper';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type SessionService from '../../services/session';
import Card from '../ui/card';

const ACTION =
  'inline-flex min-h-11 items-center justify-center rounded-field bg-primary-tint px-2 text-[13px] font-semibold text-primary';

/**
 * Home's Quick actions (colivo-design/web/WebManagerHome.html): Add expense,
 * opening its form on Expenses (Phase 5 B54), Move money, opening its form
 * on Funds (Phase 5 B64), for the owner and managers Record payment (Phase 5
 * B6), and To pay (Phase 5 B60).
 */
export default class QuickActions extends Component {
  @service declare session: SessionService;

  <template>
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
        {{#if this.session.isOwnerOrManager}}
          <LinkTo
            @route="authenticated.expenses.payments"
            class={{ACTION}}
            data-test-quick-record-payment
          >Record payment</LinkTo>
        {{/if}}
        <LinkTo
          @route="authenticated.expenses.index"
          @query={{hash tab="to-pay" month=null}}
          class={{ACTION}}
          data-test-quick-to-pay
        >To pay</LinkTo>
      </div>
    </Card>
  </template>
}
