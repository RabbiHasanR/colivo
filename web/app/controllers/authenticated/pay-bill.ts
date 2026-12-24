import Controller from '@ember/controller';
import { tracked } from '@glimmer/tracking';

/** I paid a bill's bill, in the URL: `/i-paid/bill?bill=<id>` (B24). */
export default class AuthenticatedPayBillController extends Controller {
  queryParams = ['bill'];

  /** The bill the form starts on; none is no bill chosen. */
  @tracked bill: string | null = null;
}

declare module '@ember/controller' {
  interface Registry {
    'authenticated/pay-bill': AuthenticatedPayBillController;
  }
}
