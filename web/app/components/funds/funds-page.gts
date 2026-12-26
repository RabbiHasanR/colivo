import Component from '@glimmer/component';
import { service } from '@ember/service';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import { homeFirst } from '../../utils/funds';
import MonthHeader from '../layout/month-header';
import FundCard from './fund-card';

interface FundsPageSignature {
  Args: {
    /** The month asked for: none for this month. */
    month?: string;
  };
}

/**
 * Funds (Phase 5, group 11): the money still in someone's hands, with a
 * card per fund (B62).
 */
export default class FundsPage extends Component<FundsPageSignature> {
  @service declare funds: FundsService;

  get shown(): Fund[] {
    return homeFirst(this.funds.shown);
  }

  <template>
    <MonthHeader
      @title="Funds"
      @eyebrow="Money still in someone's hands"
      @month={{@month}}
      data-test-funds-month
    />
    <section
      aria-label="Who holds the cash"
      class="grid grid-cols-[repeat(auto-fit,minmax(min(260px,100%),1fr))] items-start gap-3.5"
    >
      {{#each this.shown key="id" as |fund|}}
        <FundCard @fund={{fund}} />
      {{/each}}
    </section>
  </template>
}
