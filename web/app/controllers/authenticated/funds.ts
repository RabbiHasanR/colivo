import Controller from '@ember/controller';
import { tracked } from '@glimmer/tracking';

/**
 * Funds' month, and the form open over it, in the URL:
 * `/funds?month=2026-12-01`, `/funds?fund=home&move=hand` (Phase 5, B62,
 * B64).
 */
export default class AuthenticatedFundsController extends Controller {
  queryParams = ['month', 'move', 'fund', 'bill'];

  /** The month's 1st; none is this month. */
  @tracked month: string | null = null;

  /** What Move money opens on: 'put', 'give', 'hand' or 'refund'; none is closed. */
  @tracked move: string | null = null;

  /** The fund the form opens on: 'home', or 'home-given' to hand back. */
  @tracked fund: string | null = null;

  /** The bill to pay the form opens on: To pay's Give money (B67). */
  @tracked bill: string | null = null;
}

declare module '@ember/controller' {
  interface Registry {
    'authenticated/funds': AuthenticatedFundsController;
  }
}
