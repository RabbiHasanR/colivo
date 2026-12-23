import Component from '@glimmer/component';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type RouterService from '@ember/routing/router-service';
import PayBillPage from '../../components/i-paid/pay-bill-page';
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
    <PageHeader
      @title="I paid a bill"
      @back="I paid"
      @route="authenticated.i-paid"
      data-test-back-to-i-paid
    />
    <PayBillPage
      @categories={{@model.categories}}
      @contacts={{@model.contacts}}
      @billId={{@controller.bill}}
      @onSaved={{this.saved}}
    />
  </template>
}
