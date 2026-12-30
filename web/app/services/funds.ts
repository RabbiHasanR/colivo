import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import {
  getFunds,
  getInOut,
  saveKeepers,
  type Fund,
  type InOutRow,
} from '../data/builders/funds';
import type { Doc } from '../data/builders/request';
import type Store from './store';

// For components, which don't import the data layer.
export type { Fund, InOutRow } from '../data/builders/funds';

/** The home's grocery fund and home fund (Phase 4, group 3). */
export default class FundsService extends Service {
  @service declare store: Store;

  /**
   * The funds on screen: Funds (Phase 5, B62) and Home (B24, B36); none
   * once they close. Plain copies of the cached records, so emptying the
   * cache (choosing a home) never takes them off Home.
   */
  @tracked shown: Fund[] | null = null;

  /**
   * Home's in and out of a fund this month, and whose it is; none once Home
   * closes (Phase 5, B121). Plain copies, like `shown`.
   */
  @tracked inOut: { fundId: string; rows: InOutRow[] } | null = null;

  /** The funds, grocery first, and who has their cash now (B12, B23). */
  async list(): Promise<Fund[]> {
    const { content } = await this.store.request<Doc<Fund[]>>(getFunds());
    return content.data;
  }

  /**
   * Put the funds on screen. A route calls it from `setupController`, after
   * the page it leaves closed.
   */
  show(funds: Fund[]): void {
    this.shown = funds.map((fund) => ({ ...fund }));
  }

  /**
   * A save answered with the funds it changed, as they are now (B61): those
   * on screen and the cached ones take the answer, so nothing is read again
   * (Phase 5, B118).
   */
  showSaved(funds: Fund[]): void {
    for (const { id, ...fields } of funds) {
      this.store.updateIfRead('fund', id, fields);
    }
    this.shown =
      this.shown?.map(
        (shown) => funds.find(({ id }) => id === shown.id) ?? shown,
      ) ?? null;
  }

  /** Read a fund's money in and out this month, latest first. */
  async readInOut(fundId: string): Promise<InOutRow[]> {
    const { content } = await this.store.request<Doc<InOutRow[]>>(
      getInOut(fundId),
    );
    return content.data;
  }

  /** Put a fund's in and out on Home. */
  showInOut(fundId: string, rows: InOutRow[]): void {
    this.inOut = { fundId, rows: rows.map((row) => ({ ...row })) };
  }

  /**
   * These funds' cash moved: what their in and out says is read again when
   * next shown, or now if it is on Home.
   */
  async inOutChanged(changed: Fund[]): Promise<void> {
    this.store.markStale('in-out');
    const fundId = this.inOut?.fundId;
    if (!fundId || !changed.some(({ id }) => id === fundId)) return;
    this.showInOut(fundId, await this.readInOut(fundId));
  }

  /** Make these members a fund's keepers (B13): the owner only. */
  async setKeepers(id: string, membershipIds: string[]): Promise<Fund> {
    const { content } = await this.store.request<Doc<Fund>>(
      saveKeepers(id, membershipIds),
    );
    // To pay says who can pay from the home fund (Phase 5, B97).
    this.store.markStale('bills-to-pay');
    return content.data;
  }
}

declare module '@ember/service' {
  interface Registry {
    funds: FundsService;
  }
}
