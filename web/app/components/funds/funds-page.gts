import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { fn, hash } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { LinkTo } from '@ember/routing';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type {
  Entry,
  EntryRow,
  FundTotals,
  MovesMonth,
} from '../../services/entries';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import { ApiError } from '../../utils/api-error';
import { nowOursText } from '../../utils/bills';
import { homeFirst } from '../../utils/funds';
import { monthOf } from '../../utils/months';
import {
  EVERY_MOVE,
  keptMoves,
  movesOf,
  moveSavedText,
  type MoveFilters,
} from '../../utils/moves';
import MonthHeader from '../layout/month-header';
import { buttonClasses } from '../ui/button';
import FundCard from './fund-card';
import MoneyGivenCard from './money-given-card';
import MoveMoneyDialog from './move-money-dialog';
import MovesList from './moves-list';
import MyTurn from './my-turn';
import OtherFundsCard from './other-funds-card';

/** The address without Move money. */
const CLOSED = { move: null, fund: null, bill: null };

interface FundsPageSignature {
  Args: {
    /** The month asked for: none for this month. */
    month?: string;
    /** What Move money is open on, from the address; none is closed. */
    move?: string | null;
    /** The fund it is open on, from the address. */
    fund?: string | null;
    /** The bill to pay it is open on, from the address. */
    bill?: string | null;
  };
}

/**
 * Funds (Phase 5, group 11): the money still in someone's hands, with a card
 * for the home fund and the grocery fund, and one for the rest (B62, B154),
 * what waits for me and the money that moved (B63), the money given to me, as
 * on Home, and + Move money (B64).
 */
export default class FundsPage extends Component<FundsPageSignature> {
  @service declare entries: EntriesService;
  @service declare funds: FundsService;
  @service declare router: RouterService;

  /** What Move money last saved here, in words. */
  @tracked saved = '';
  /** The money it says is saved. */
  @tracked private savedMove: Entry | null = null;
  /** A filter's read failed, over these moves on screen. */
  @tracked private failed: { over: MovesMonth | null } | null = null;

  get shown(): Fund[] {
    return homeFirst(this.funds.shown);
  }

  /** The two every home starts with, in full. */
  get starting(): Fund[] {
    return this.shown.filter(({ kind }) => kind !== 'custom');
  }

  /** Those the home made, a line each in one card (B154). */
  get made(): Fund[] {
    return this.shown.filter(({ kind }) => kind === 'custom');
  }

  /** What waits to be confirmed, whatever its month. */
  get waiting(): Fund['waiting'] {
    return this.shown.flatMap((fund) => fund.waiting);
  }

  /** What waits for me to confirm. */
  get myTurn(): Fund['waiting'] {
    return this.waiting.filter((entry) => entry.can_confirm);
  }

  get moves(): EntryRow[] {
    return movesOf(this.entries.moves, this.waiting);
  }

  /** What the month came to in a fund (Phase 5, B120). */
  totalsOf = ({ id }: Fund): FundTotals | undefined =>
    this.entries.moves?.totals?.find(({ fund_id }) => fund_id === id);

  /** A filter couldn't be read, said until other moves are on screen. */
  get couldntFilter(): boolean {
    return this.failed !== null && this.failed.over === this.entries.moves;
  }

  /** Move money closed: the address no longer says it is open. */
  @action closeForm(): void {
    this.router.transitionTo({ queryParams: CLOSED });
  }

  @action async filterBy(
    filter: keyof MoveFilters,
    value: string,
  ): Promise<void> {
    const over = this.entries.moves;
    this.failed = null;
    try {
      await this.entries.filterMoves(filter, value);
    } catch (error) {
      if (!(error instanceof ApiError)) throw error;
      this.failed = { over };
    }
  }

  /**
   * Whether All funds lists the money saved and the one chosen doesn't: not
   * when the person chosen leaves it out, or it is of another month, unless
   * it still waits (B122).
   */
  get isInAllOnly(): boolean {
    const { savedMove: saved } = this;
    const { moves, movesAsked } = this.entries;
    if (!saved) return false;
    const isListed =
      saved.waiting_for !== null || moves?.month === monthOf(saved.occurred_on);
    const isOn = (fund: string) =>
      keptMoves([saved], { ...movesAsked, fund }).length > 0;
    return isListed && isOn(EVERY_MOVE.fund) && !isOn(movesAsked.fund);
  }

  /**
   * Money saved: say whose turn it is, or that I have it. The fund and the
   * person chosen stay, so nothing is read (B122).
   */
  @action moneySaved(saved: Entry, newBill?: string): void {
    this.saved = `${moveSavedText(saved)}${nowOursText(newBill)}`;
    this.savedMove = saved;
    this.closeForm();
  }

  <template>
    <MonthHeader
      @title="Funds"
      @eyebrow="Money still in someone's hands"
      @month={{@month}}
      data-test-funds-month
    >
      <LinkTo
        @route="authenticated.funds"
        @query={{hash move="put"}}
        class={{(buttonClasses)}}
        data-test-move-money
      >+ Move money</LinkTo>
    </MonthHeader>
    <p
      role="status"
      class="rounded-field bg-primary-tint px-3.5 py-2.5 text-sm font-medium text-primary
        {{unless this.saved 'hidden'}}"
      data-test-saved
    >{{this.saved}}
      {{#if this.isInAllOnly}}
        <button
          type="button"
          class="font-semibold whitespace-nowrap underline hover:text-primary-hover"
          data-test-see-in-all
          {{on "click" (fn this.filterBy "fund" EVERY_MOVE.fund)}}
        >See it in All funds</button>
      {{/if}}</p>
    {{#if this.myTurn.length}}
      <MyTurn @entries={{this.myTurn}} />
    {{/if}}
    <MoneyGivenCard />
    <section
      aria-label="Who holds the cash"
      class="grid grid-cols-[repeat(auto-fit,minmax(min(260px,100%),1fr))] items-start gap-3.5"
    >
      {{#each this.starting key="id" as |fund|}}
        <FundCard @fund={{fund}} @totals={{this.totalsOf fund}} />
      {{/each}}
      {{#if this.made.length}}
        <OtherFundsCard @funds={{this.made}} @totalsOf={{this.totalsOf}} />
      {{/if}}
    </section>
    <MovesList
      @moves={{this.moves}}
      @funds={{this.shown}}
      @onFilter={{this.filterBy}}
      @couldntFilter={{this.couldntFilter}}
    />
    {{#if @move}}
      <MoveMoneyDialog
        @move={{@move}}
        @fund={{@fund}}
        @bill={{@bill}}
        @onClose={{this.closeForm}}
        @onSaved={{this.moneySaved}}
      />
    {{/if}}
  </template>
}
