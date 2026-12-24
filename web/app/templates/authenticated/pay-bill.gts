import Component from '@glimmer/component';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type RouterService from '@ember/routing/router-service';
import PayBillPage from '../../components/i-paid/pay-bill-page';
import Card from '../../components/ui/card';
import PageHeader from '../../components/ui/page-header';
import type AuthenticatedPayBillController from '../../controllers/authenticated/pay-bill';
import type { PayBillModel } from '../../routes/authenticated/pay-bill';

/**
 * I paid a bill (colivo-design/web/WebPayBill.html): a save goes back to
 * I paid, where My recent lists it.
 */
export default class PayBillTemplate extends Component<{
  Args: { model: PayBillModel; controller: AuthenticatedPayBillController };
}> {
  @service declare router: RouterService;

  @action saved(): void {
    this.router.transitionTo('authenticated.i-paid');
  }

  <template>
    <div class="flex flex-col gap-1">
      <PageHeader
        @title="I paid a bill"
        @back="I paid"
        @route="authenticated.i-paid"
        data-test-back-to-i-paid
      />
      <p class="text-[13px] text-muted">Report a bill you paid with money you
        were given</p>
    </div>
    <div class="flex flex-wrap items-start gap-4">
      <Card class="flex min-w-0 flex-[999_1_640px] flex-col p-4">
        <PayBillPage
          @categories={{@model.categories}}
          @contacts={{@model.contacts}}
          @billId={{@controller.bill}}
          @onSaved={{this.saved}}
        />
      </Card>
      <aside class="flex min-w-0 flex-[1_1_320px] flex-col gap-4">
        <p class="rounded-card bg-tag-rent p-4 text-sm text-muted">
          Everyone, including the owner, manager and fund keeper, is also a
          member and uses this same page when they pay a bill themselves.
        </p>
        <p class="rounded-card bg-tag-rent p-4 text-sm text-muted">
          Paid more than you were given? Choose "Given money + my pocket" and
          the extra is credited to you.
        </p>
      </aside>
    </div>
  </template>
}
