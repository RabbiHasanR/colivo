import Controller from '@ember/controller';
import { tracked } from '@glimmer/tracking';

/** Funds' month, in the URL: `/funds?month=2026-12-01` (Phase 5, B62). */
export default class AuthenticatedFundsController extends Controller {
  queryParams = ['month'];

  /** The month's 1st; none is this month. */
  @tracked month: string | null = null;
}

declare module '@ember/controller' {
  interface Registry {
    'authenticated/funds': AuthenticatedFundsController;
  }
}
