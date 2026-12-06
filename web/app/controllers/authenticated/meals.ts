import Controller from '@ember/controller';
import { tracked } from '@glimmer/tracking';

/** The meal grid's month, in the URL: `/meals?month=2026-12-01`. */
export default class AuthenticatedMealsController extends Controller {
  queryParams = ['month'];

  /** The month's 1st; none is this month. */
  @tracked month: string | null = null;
}

declare module '@ember/controller' {
  interface Registry {
    'authenticated/meals': AuthenticatedMealsController;
  }
}
