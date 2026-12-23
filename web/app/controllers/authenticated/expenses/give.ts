import Controller from '@ember/controller';
import { tracked } from '@glimmer/tracking';

/** Give money's bill, in the URL: `/expenses/give?bill=<id>` (B23). */
export default class AuthenticatedExpensesGiveController extends Controller {
  queryParams = ['bill'];

  /** The bill To pay a bill starts on; none is no bill chosen. */
  @tracked bill: string | null = null;
}

declare module '@ember/controller' {
  interface Registry {
    'authenticated/expenses/give': AuthenticatedExpensesGiveController;
  }
}
