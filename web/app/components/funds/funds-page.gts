import Component from '@glimmer/component';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { Entry } from '../../services/entries';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import { homeFirst } from '../../utils/funds';
import { movesOf } from '../../utils/moves';
import MonthHeader from '../layout/month-header';
import FundCard from './fund-card';
import MovesList from './moves-list';
import MyTurn from './my-turn';

interface FundsPageSignature {
  Args: {
    /** The month asked for: none for this month. */
    month?: string;
  };
}

/**
 * Funds (Phase 5, group 11): the money still in someone's hands, with a
 * card per fund (B62), what waits for me and the money that moved (B63).
 */
export default class FundsPage extends Component<FundsPageSignature> {
  @service declare entries: EntriesService;
  @service declare funds: FundsService;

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

  get moves(): Entry[] {
    return movesOf(this.entries.month?.entries ?? [], this.waiting);
  }

  <template>
    <MonthHeader
      @title="Funds"
      @eyebrow="Money still in someone's hands"
      @month={{@month}}
      data-test-funds-month
    />
    {{#if this.myTurn.length}}
      <MyTurn @entries={{this.myTurn}} />
    {{/if}}
    <section
      aria-label="Who holds the cash"
      class="grid grid-cols-[repeat(auto-fit,minmax(min(260px,100%),1fr))] items-start gap-3.5"
    >
      {{#each this.shown key="id" as |fund|}}
        <FundCard @fund={{fund}} />
      {{/each}}
    </section>
    <MovesList @moves={{this.moves}} @funds={{this.shown}} />
  </template>
}
