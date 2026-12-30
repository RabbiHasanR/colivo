import type { TOC } from '@ember/component/template-only';
import type { FundTotals } from '../../services/entries';
import type { Fund } from '../../services/funds';
import { fundName, givenForNote, holderNote } from '../../utils/funds';
import { formatTaka } from '../../utils/money';
import Card from '../ui/card';

const ROW = 'flex justify-between gap-3 border-t border-divider py-2.5 text-sm';

/** The month's money: "In ৳5,000 · Spent ৳580 · Refunded ৳500". */
function movedText(
  { kind }: Fund,
  { put_in, spent, refunded }: FundTotals,
): string {
  const moved = [`In ${formatTaka(put_in)}`, `Spent ${formatTaka(spent)}`];
  // Only the home fund pays members back.
  if (kind === 'home') moved.push(`Refunded ${formatTaka(refunded)}`);
  return moved.join(' · ');
}

interface FundCardSignature {
  Args: {
    fund: Fund;
    /** What the month came to in it, once its moves are read (B120). */
    totals?: FundTotals;
  };
}

/**
 * A fund on Funds (Phase 5, B62): its cash now, what moved this month, and
 * everyone who has some of it: its holders, and members given some, with
 * what it is for.
 */
const FundCard: TOC<FundCardSignature> = <template>
  <Card
    class="flex min-w-0 flex-col gap-2.5 p-4"
    data-test-fund-card={{@fund.kind}}
  >
    <div class="flex flex-col gap-0.5">
      <h2 class="font-sans text-sm font-medium text-muted">
        {{fundName @fund.kind}}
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
      {{#if @totals}}
        <span class="text-[13px] text-muted tabular-nums" data-test-fund-moved>
          {{movedText @fund @totals}}
        </span>
      {{/if}}
    </div>
    <ul class="flex flex-col">
      {{#each @fund.holders as |holder|}}
        <li class={{ROW}}>
          <span>{{holder.name}}
            <span class="text-muted">{{holderNote holder}}</span></span>
          <span class="font-semibold tabular-nums">{{formatTaka
              holder.cash
            }}</span>
        </li>
      {{/each}}
      {{#each @fund.with_shoppers as |member|}}
        <li class={{ROW}}>
          <span>{{member.name}}
            <span class="text-muted">{{givenForNote member}}</span></span>
          <span class="font-semibold tabular-nums">{{formatTaka
              member.left
            }}</span>
        </li>
      {{/each}}
    </ul>
  </Card>
</template>;

export default FundCard;
