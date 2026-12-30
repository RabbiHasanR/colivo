import Component from '@glimmer/component';
import { service } from '@ember/service';
import type { FundTotals } from '../../services/entries';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import { linesSum } from '../../utils/entries';
import { whoHoldsText } from '../../utils/funds';
import { formatTaka } from '../../utils/money';
import Card from '../ui/card';
import FundDetails from './fund-details';

interface OtherFundsCardSignature {
  Args: {
    /** The funds the home made, A to Z. */
    funds: Fund[];
    /** What the month came to in one, once its moves are read. */
    totalsOf: (fund: Fund) => FundTotals | undefined;
  };
}

/**
 * The funds the home made, on Funds (Phase 5, B154): one card, however many
 * there are, with a line each that opens to its month and who has it (B155).
 */
export default class OtherFundsCard extends Component<OtherFundsCardSignature> {
  @service declare session: SessionService;

  /** What they come to, for show only: the API says each. */
  get total(): string {
    return linesSum(this.args.funds.map((fund) => fund.total));
  }

  heldBy = (fund: Fund): string =>
    whoHoldsText(fund, this.session.me?.membership.id ?? '');

  <template>
    <Card class="flex min-w-0 flex-col gap-2.5 p-4" data-test-other-funds>
      <div class="flex flex-col gap-0.5">
        <h2 class="font-sans text-sm font-medium text-muted">Other funds</h2>
        <span
          class="font-display text-3xl font-semibold tabular-nums"
          data-test-other-funds-total
        >{{formatTaka this.total}}</span>
      </div>
      <div class="flex flex-col">
        {{#each @funds key="id" as |fund|}}
          <details
            class="group border-t border-divider"
            data-test-fund-card={{fund.id}}
          >
            <summary
              class="flex min-h-touch cursor-pointer list-none items-center gap-3 py-2 text-sm hover:text-primary [&::-webkit-details-marker]:hidden"
            >
              <span class="min-w-0 flex-1 wrap-anywhere">{{fund.name}}
                {{#let (this.heldBy fund) as |held|}}
                  {{#if held}}
                    ·
                    <span class="inline-block text-muted">{{held}}</span>
                  {{/if}}
                {{/let}}</span>
              <span
                class="font-semibold tabular-nums"
                data-test-fund-total
              >{{formatTaka fund.total}}</span>
              <svg
                class="size-3.5 shrink-0 text-muted group-open:rotate-180"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
                aria-hidden="true"
              ><path d="M6 9l6 6 6-6" /></svg>
            </summary>
            <div class="pb-2.5 pl-3.5">
              <FundDetails @fund={{fund}} @totals={{@totalsOf fund}} />
            </div>
          </details>
        {{/each}}
      </div>
    </Card>
  </template>
}
