import Controller from '@ember/controller';
import { action } from '@ember/object';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';

/** A bill's page: once it is removed, back to Expenses → To pay (B18). */
export default class AuthenticatedExpensesBillController extends Controller {
  @service declare router: RouterService;

  @action removed(): void {
    this.router.transitionTo('authenticated.expenses.index', {
      queryParams: { tab: 'to-pay' },
    });
  }
}

declare module '@ember/controller' {
  interface Registry {
    'authenticated/expenses/bill': AuthenticatedExpensesBillController;
  }
}
