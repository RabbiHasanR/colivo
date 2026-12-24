import Controller from '@ember/controller';
import { tracked } from '@glimmer/tracking';

/** Bills to pay's month, in the URL: `/bills-to-pay?month=2026-12-01`. */
export default class AuthenticatedBillsToPayController extends Controller {
  queryParams = ['month'];

  /** The month's 1st; none is this month. */
  @tracked month: string | null = null;
}

declare module '@ember/controller' {
  interface Registry {
    'authenticated/bills-to-pay': AuthenticatedBillsToPayController;
  }
}
