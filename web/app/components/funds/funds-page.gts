import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { hash } from '@ember/helper';
import { action } from '@ember/object';
import { LinkTo } from '@ember/routing';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { Entry, EntryRow } from '../../services/entries';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import { nowOursText } from '../../utils/bills';
import { homeFirst } from '../../utils/funds';
import { movesOf, moveSavedText } from '../../utils/moves';
import MonthHeader from '../layout/month-header';
import { buttonClasses } from '../ui/button';
import FundCard from './fund-card';
import MoneyGivenCard from './money-given-card';
import MoveMoneyDialog from './move-money-dialog';
import MovesList from './moves-list';
import MyTurn from './my-turn';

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
 * Funds (Phase 5, group 11): the money still in someone's hands, with a
 * card per fund (B62), what waits for me and the money that moved (B63),
 * the money given to me, as on Home, and + Move money (B64).
 */
export default class FundsPage extends Component<FundsPageSignature> {
  @service declare entries: EntriesService;
  @service declare funds: FundsService;
  @service declare router: RouterService;

  /** The fund whose moves are listed: a fund's kind, or 'all'. */
  @tracked listed = 'all';
  /** What Move money last saved here, in words. */
  @tracked saved = '';

  get shown(): Fund[] {
    return homeFirst(this.funds.shown);
  }

  /** What waits to be confirmed, whatever its month. */
  get waiting(): Entry[] {
    return this.shown.flatMap((fund) => fund.waiting);
  }

  /** What waits for me to confirm. */
  get myTurn(): Entry[] {
    return this.waiting.filter((entry) => entry.can_confirm);
  }

  get moves(): EntryRow[] {
    return movesOf(this.entries.month?.entries ?? [], this.waiting);
  }

  /** Move money closed: the address no longer says it is open. */
  @action closeForm(): void {
    this.router.transitionTo({ queryParams: CLOSED });
  }

  @action list(fund: string): void {
    this.listed = fund;
  }

  /** Money saved: say whose turn it is, or that I have it, and list it. */
  @action moneySaved(saved: Entry, newBill?: string): void {
    this.saved = `${moveSavedText(saved)}${nowOursText(newBill)}`;
    this.listed = 'all';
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
      class="rounded-field bg-primary-tint px-3.5 py-2.5 text-sm font-medium text-primary empty:hidden"
      data-test-saved
    >{{this.saved}}</p>
    {{#if this.myTurn.length}}
      <MyTurn @entries={{this.myTurn}} />
    {{/if}}
    <MoneyGivenCard />
    <section
      aria-label="Who holds the cash"
      class="grid grid-cols-[repeat(auto-fit,minmax(min(260px,100%),1fr))] items-start gap-3.5"
    >
      {{#each this.shown key="id" as |fund|}}
        <FundCard @fund={{fund}} />
      {{/each}}
    </section>
    <MovesList
      @moves={{this.moves}}
      @funds={{this.shown}}
      @fund={{this.listed}}
      @onFund={{this.list}}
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
