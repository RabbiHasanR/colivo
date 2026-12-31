import type { TOC } from '@ember/component/template-only';
import type { FundTotals } from '../../services/entries';
import type { Fund } from '../../services/funds';
import { givenForNote, holderNote, isNone } from '../../utils/funds';
import { formatTaka } from '../../utils/money';

const ROW = 'flex justify-between gap-3 border-t border-divider py-2.5 text-sm';

/** What moved between funds: "Moved in ৳3,000", or nothing (B137). */
function movedBetween(moved: string): string {
  if (isNone(moved)) return '';
  return moved.startsWith('-')
    ? `Moved out ${formatTaka(moved.slice(1))}`
    : `Moved in ${formatTaka(moved)}`;
}

/**
 * The month's money: "In ৳5,000", "Spent ৳580", "Refunded ৳500", "Moved out
 * ৳500" (B137, B150).
 */
function movedParts({ put_in, spent, refunded, moved }: FundTotals): string[] {
  return [
    `In ${formatTaka(put_in)}`,
    `Spent ${formatTaka(spent)}`,
    `Refunded ${formatTaka(refunded)}`,
    movedBetween(moved),
  ].filter(Boolean);
}

interface FundDetailsSignature {
  Args: {
    fund: Fund;
    /** What the month came to in it, once its moves are read (B120). */
    totals?: FundTotals;
  };
}

/**
 * What a fund's month came to, and everyone who has some of it: its holders,
 * and members given some, with what it is for (Phase 5, B62, B155).
 */
const FundDetails: TOC<FundDetailsSignature> = <template>
  <div class="flex flex-col gap-2.5">
    {{#if @totals}}
      <span class="text-[13px] text-muted tabular-nums" data-test-fund-moved>
        {{#each (movedParts @totals) as |part index|}}
          {{if index "·"}}
          <span class="whitespace-nowrap">{{part}}</span>
        {{/each}}
      </span>
    {{/if}}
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
  </div>
</template>;

export default FundDetails;
