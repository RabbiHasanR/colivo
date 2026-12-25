import Controller from '@ember/controller';
import { tracked } from '@glimmer/tracking';

/** Expenses' tab, in the URL: `/expenses?tab=groceries` (Phase 5, B52). */
export default class AuthenticatedExpensesIndexController extends Controller {
  queryParams = ['tab'];

  /** 'all', 'groceries' or 'bills'. */
  @tracked tab = 'all';
}

declare module '@ember/controller' {
  interface Registry {
    'authenticated/expenses/index': AuthenticatedExpensesIndexController;
  }
}
