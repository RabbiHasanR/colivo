import type RouterService from '@ember/routing/router-service';
import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import { getFunds, saveKeepers, type Fund } from '../data/builders/funds';
import type { Doc } from '../data/builders/request';
import type Store from './store';

// For components, which don't import the data layer.
export type { Fund } from '../data/builders/funds';

/** The home's grocery fund and home fund (Phase 4, group 3). */
export default class FundsService extends Service {
  @service declare router: RouterService;
  @service declare store: Store;

  /**
   * The funds on screen: Expenses' tabs (B23) and Home (B24, B36); none
   * once they close. Plain copies of the cached records, so emptying the
   * cache (choosing a home) never takes them off Home.
   */
  @tracked shown: Fund[] | null = null;

  /** The month of the funds on screen: none for this month. */
  private month: string | undefined;

  /** The month read last: none for this month. */
  private lastRead: string | undefined;

  /**
   * The funds, grocery first, with a month's money in and out (B12, B23).
   * The cache keeps one record per fund, so another month's answer took the
   * place of the months read before it: they are read again (B60).
   */
  async list(month?: string): Promise<Fund[]> {
    if (month !== this.lastRead) this.store.markStale('fund');
    this.lastRead = month;
    const { content } = await this.store.request<Doc<Fund[]>>(getFunds(month));
    return content.data;
  }

  /**
   * Put a month's funds (its 1st), or this month's, on screen (B23). A
   * route calls it from `setupController`, after the page it leaves closed.
   */
  show(funds: Fund[], month?: string): void {
    this.shown = funds.map((fund) => ({ ...fund }));
    this.month = month;
  }

  /**
   * A month's funds for a page of Expenses (B60): those on screen while
   * Expenses is open on that month, as saves keep them up to date; else
   * they are read. Another page's go off screen as it closes.
   */
  async listForExpenses(month?: string): Promise<Fund[]> {
    const inExpenses = this.router.currentRouteName?.startsWith(
      'authenticated.expenses',
    );
    return inExpenses && this.shown && this.month === month
      ? this.shown
      : this.list(month);
  }

  /**
   * A save answered with the funds it changed, as they are now (B61): those
   * on screen take the answer, and the cached ones are read again when next
   * shown.
   */
  showChanged(funds: Fund[]): void {
    this.store.markStale('fund');
    this.shown =
      this.shown?.map(
        (shown) => funds.find(({ id }) => id === shown.id) ?? shown,
      ) ?? null;
  }

  /**
   * Money moved in a fund in another month than the one on screen (B61):
   * the funds on screen are read again now, the others when next shown.
   */
  async changed(): Promise<void> {
    this.store.markStale('fund');
    if (this.shown) this.show(await this.list(this.month), this.month);
  }

  /** Make these members a fund's keepers (B13): the owner only. */
  async setKeepers(id: string, membershipIds: string[]): Promise<Fund> {
    const { content } = await this.store.request<Doc<Fund>>(
      saveKeepers(id, membershipIds),
    );
    return content.data;
  }
}

declare module '@ember/service' {
  interface Registry {
    funds: FundsService;
  }
}
