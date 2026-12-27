import Component from '@glimmer/component';
import { hash } from '@ember/helper';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type FundsService from '../../services/funds';
import type SessionService from '../../services/session';
import { dayMonth } from '../../utils/dates';
import { fundOf, heldBy, inAndOut, type InOutRow } from '../../utils/funds';
import Card from '../ui/card';
import ScrollBox from '../ui/scroll-box';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-2.5 text-left whitespace-nowrap';

/**
 * Home's "Grocery fund in and out" (colivo-design/web/WebKeeperHome.html),
 * for a holder only (B24): the month's spends and money put in, latest
 * first, with Details › to Funds.
 */
export default class FundInOut extends Component {
  @service declare funds: FundsService;
  @service declare session: SessionService;

  /** The rows, if I hold the grocery fund. */
  get rows(): InOutRow[] | undefined {
    const fund = fundOf(this.funds.shown, 'grocery');
    const mine = heldBy(fund, this.session.me?.membership.id ?? '');
    return fund && mine ? inAndOut(fund) : undefined;
  }

  <template>
    {{#let this.rows as |rows|}}
      {{#if rows}}
        <Card
          class="flex min-w-0 flex-col overflow-hidden"
          aria-label="Grocery fund in and out"
        >
          <div
            class="flex items-center justify-between gap-3 px-4 pt-3.5 pb-1.5"
          >
            <h2 class="font-sans text-base font-semibold">Grocery fund in and
              out</h2>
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
                {{#each rows as |row|}}
                  <tr class="border-t border-divider">
                    <th scope="row" class="{{CELL}} font-medium">
                      {{dayMonth row.occurred_on}}
                    </th>
                    <td class="{{CELL}} whitespace-normal">{{row.what}}</td>
                    <td class={{CELL}}>{{row.who}}</td>
                    <td
                      class="{{CELL}} text-right {{if row.isIn 'text-primary'}}"
                    >{{row.amount}}</td>
                  </tr>
                {{/each}}
              </tbody>
            </table>
          </ScrollBox>
        </Card>
      {{/if}}
    {{/let}}
  </template>
}
