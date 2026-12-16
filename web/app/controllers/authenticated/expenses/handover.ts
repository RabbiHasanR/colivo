import Controller from '@ember/controller';
import { tracked } from '@glimmer/tracking';

/** Hand over cash's fund, in the URL: `/expenses/handover?fund=home`. */
export default class AuthenticatedExpensesHandoverController extends Controller {
  queryParams = ['fund'];

  /** 'grocery' or 'home'; none is the first fund I hold. */
  @tracked fund: string | null = null;
}

declare module '@ember/controller' {
  interface Registry {
    'authenticated/expenses/handover': AuthenticatedExpensesHandoverController;
  }
}
