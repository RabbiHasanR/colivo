import type { TOC } from '@ember/component/template-only';
import type { Fund } from '../../services/funds';
import { fundName, givenForNote, holderNote, isNone } from '../../utils/funds';
import { formatTaka } from '../../utils/money';
import Card from '../ui/card';

const ROW = 'flex justify-between gap-3 border-t border-divider py-2.5 text-sm';

/** The month's money: "In ৳5,000 · Spent ৳580 · Refunded ৳500". */
function movedText(fund: Fund): string {
  const moved = [
    `In ${formatTaka(fund.put_in_total)}`,
    `Spent ${formatTaka(fund.spent_total)}`,
  ];
  // Only the home fund pays members back.
  if (fund.kind === 'home') {
    moved.push(`Refunded ${formatTaka(fund.refunded_total)}`);
  }
  return moved.join(' · ');
}

/** The members with some of the fund's money left to spend. */
const withSome = (fund: Fund): Fund['with_shoppers'] =>
  fund.with_shoppers.filter((each) => !isNone(each.left));

/**
 * A fund on Funds (Phase 5, B62): its cash now, what moved this month, and
 * everyone who has some of it: its holders, and members given some, with
 * what it is for.
 */
const FundCard: TOC<{ Args: { fund: Fund } }> = <template>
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
      <span class="text-[13px] text-muted tabular-nums" data-test-fund-moved>
        {{movedText @fund}}
      </span>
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
      {{#each (withSome @fund) as |member|}}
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
