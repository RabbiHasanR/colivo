import Controller from '@ember/controller';
import { tracked } from '@glimmer/tracking';

/**
 * Expenses' tab, and the form open over it, in the URL:
 * `/expenses?tab=groceries&add=bill` (Phase 5, B52, B54).
 */
export default class AuthenticatedExpensesIndexController extends Controller {
  queryParams = ['tab', 'add', 'bill', 'name', 'from'];

  /** 'all', 'groceries' or 'bills'. */
  @tracked tab = 'all';

  /**
   * What Add expense opens on: 'groceries', 'bill', 'household' or 'other';
   * none is closed.
   */
  @tracked add: string | null = null;

  /** The bill to pay the form opens on: Mark paid's (B60). */
  @tracked bill: string | null = null;

  /** The words the form opens on: Pay ›'s, of money given for them (B68). */
  @tracked name: string | null = null;

  /** The money the form opens from, as Paid from's value: Pay ›'s 'given'. */
  @tracked from: string | null = null;
}

declare module '@ember/controller' {
  interface Registry {
    'authenticated/expenses/index': AuthenticatedExpensesIndexController;
  }
}
