import Component from '@glimmer/component';
import { fn, hash } from '@ember/helper';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type FundsService from '../../services/funds';
import type { InOutRow } from '../../services/funds';
import type SessionService from '../../services/session';
import { dayMonth } from '../../utils/dates';
import { fundOf, heldBy, inOutWords } from '../../utils/funds';
import { firstName } from '../../utils/names';
import { eq } from '../../utils/template';
import Card from '../ui/card';
import LoadingCard from '../ui/loading-card';
import ScrollBox from '../ui/scroll-box';

const TITLE = 'Grocery fund in and out';
const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-2.5 text-left whitespace-nowrap';

/**
 * Home's "Grocery fund in and out" (colivo-design/web/WebKeeperHome.html),
 * for a holder only (B24): the month's spends, money put in and money given,
 * latest first, with Details › to Funds. It reads its own rows (Phase 5,
 * B121).
 */
export default class FundInOut extends Component {
  @service declare funds: FundsService;
  @service declare session: SessionService;

  /** The grocery fund, if I hold it. */
  get fundId(): string | undefined {
    const fund = fundOf(this.funds.shown, 'grocery');
    const mine = heldBy(fund, this.session.me?.membership.id ?? '');
    return mine ? fund?.id : undefined;
  }

  get rows(): InOutRow[] {
    return this.funds.inOut?.rows ?? [];
  }

  readRows = (fundId: string): Promise<InOutRow[]> =>
    this.funds.readInOut(fundId);

  showRows = (fundId: string, rows: InOutRow[]): void =>
    this.funds.showInOut(fundId, rows);

  <template>
    {{#if this.fundId}}
      <LoadingCard
        @title={{TITLE}}
        @load={{fn this.readRows this.fundId}}
        @show={{fn this.showRows this.fundId}}
      >
        {{#if this.rows}}
          <Card
            class="flex min-w-0 flex-col overflow-hidden"
            aria-label={{TITLE}}
          >
            <div
              class="flex items-center justify-between gap-3 px-4 pt-3.5 pb-1.5"
            >
              <h2 class="font-sans text-base font-semibold">{{TITLE}}</h2>
              <LinkTo
                @route="authenticated.funds"
                @query={{hash month=null}}
                class="text-[13px] font-semibold text-primary"
                data-test-fund-details
              >Details ›</LinkTo>
            </div>
            <ScrollBox>
              <table
                class="w-full border-collapse text-sm tabular-nums"
                data-test-in-out
              >
                <thead>
                  <tr>
                    <th scope="col" class={{HEAD}}>Date</th>
                    <th scope="col" class={{HEAD}}>What</th>
                    <th scope="col" class={{HEAD}}>Who</th>
                    <th scope="col" class="{{HEAD}} text-right">Amount</th>
                  </tr>
                </thead>
                <tbody>
                  {{#each this.rows as |row|}}
                    {{#let (inOutWords row) as |words|}}
                      <tr class="border-t border-divider">
                        <th scope="row" class="{{CELL}} font-medium">
                          {{dayMonth row.occurred_on}}
                        </th>
                        <td class="min-w-40 px-3.5 py-2.5 text-left">
                          {{words.what}}
                        </td>
                        <td class={{CELL}}>{{firstName row.who}}</td>
                        <td
                          class="{{CELL}}
                            text-right
                            {{if
                              (eq row.kind 'put_in')
                              'font-semibold text-primary'
                            }}"
                        >{{words.amount}}</td>
                      </tr>
                    {{/let}}
                  {{/each}}
                </tbody>
              </table>
            </ScrollBox>
          </Card>
        {{/if}}
      </LoadingCard>
    {{/if}}
  </template>
}
