import type { TOC } from '@ember/component/template-only';
import type { FundTotals } from '../../services/entries';
import type { Fund } from '../../services/funds';
import { formatTaka } from '../../utils/money';
import Card from '../ui/card';
import FundDetails from './fund-details';

interface FundCardSignature {
  Args: {
    fund: Fund;
    /** What the month came to in it, once its moves are read (B120). */
    totals?: FundTotals;
  };
}

/**
 * The home fund or the grocery fund on Funds (Phase 5, B62): its cash now,
 * what moved this month, and everyone who has some of it.
 */
const FundCard: TOC<FundCardSignature> = <template>
  <Card
    class="flex min-w-0 flex-col gap-0.5 p-4"
    data-test-fund-card={{@fund.id}}
  >
    <div class="flex flex-col gap-0.5">
      <h2 class="font-sans text-sm font-medium text-muted">
        {{@fund.name}}
      </h2>
      <span
        class="font-display text-3xl font-semibold tabular-nums
          {{if @fund.running_low 'text-tag-grocery-fund-ink'}}"
        data-test-fund-total
      >{{formatTaka @fund.total}}</span>
      {{#if @fund.running_low}}
        <span
          class="text-[13px] font-semibold text-tag-grocery-fund-ink"
          data-test-running-low
        >Running low</span>
      {{/if}}
    </div>
    <FundDetails @fund={{@fund}} @totals={{@totals}} />
  </Card>
</template>;

export default FundCard;
