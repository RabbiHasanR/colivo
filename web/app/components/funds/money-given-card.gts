import Component from '@glimmer/component';
import { hash } from '@ember/helper';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import {
  givenFor,
  givenInAddress,
  handingBackText,
  inWords,
  isNone,
} from '../../utils/funds';
import { dayMonth } from '../../utils/dates';
import { formatTaka } from '../../utils/money';

type Shopper = Fund['with_shoppers'][number];

/** The money given to me from a fund, on its row. */
interface Row {
  fundId: string;
  mine: Shopper;
  /** What Spend, Pay and Hand back open on: "home-given". */
  from: string;
  forGroceries: boolean;
}

const canSpend = ({ can_spend }: Shopper): boolean => !isNone(can_spend);
const isWaiting = ({ handing_back }: Shopper): boolean => !isNone(handing_back);

/**
 * "Money given to you" on Home (colivo-design/web/WebMemberHome.html) and
 * Funds: a row for each fund some was given from and is left (Phase 5, B149):
 * what it is for, to spend (B28) or to pay (B26, B68), or hand back. Nothing
 * while none is left.
 */
export default class MoneyGivenCard extends Component {
  @service declare funds: FundsService;
  @service declare session: SessionService;

  get rows(): Row[] {
    const myId = this.session.me?.membership.id;
    return (this.funds.shown ?? []).flatMap((fund) => {
      const mine = fund.with_shoppers.find(({ id }) => id === myId);
      if (!mine || isNone(mine.left)) return [];
      return [
        {
          fundId: fund.id,
          mine,
          from: givenInAddress(fund),
          forGroceries: !mine.bill && !mine.given_for,
        },
      ];
    });
  }

  /** "For groceries · ৳500", "Cook · ৳1,500". */
  what = ({ mine, forGroceries }: Row): string => {
    const what = forGroceries ? 'For groceries' : givenFor(mine);
    return `${what} · ${formatTaka(mine.left)}`;
  };

  /** "From the home fund · due 31 Dec". */
  whereFrom = ({ fundId, mine }: Row): string => {
    const fund = this.funds.shown?.find(({ id }) => id === fundId) ?? null;
    const due = mine.bill?.due_on;
    const from = `From ${inWords(fund)}`;
    return due ? `${from} · due ${dayMonth(due)}` : from;
  };

  <template>
    {{#if this.rows.length}}
      <section
        aria-label="Money given to you"
        class="overflow-hidden rounded-card bg-tag-grocery-fund text-tag-grocery-fund-ink"
        data-test-money-given
      >
        <h2 class="px-4 pt-3.5 pb-1.5 text-[15px] font-semibold">Money given to
          you</h2>
        {{#each this.rows key="fundId" as |row|}}
          <div
            class="flex items-center justify-between gap-2.5 border-t border-tag-grocery-fund-line px-4 py-3"
            data-test-given={{row.fundId}}
          >
            <span class="flex min-w-0 flex-col gap-0.5">
              <span
                class="text-sm font-semibold wrap-anywhere text-tag-grocery-fund-strong"
                data-test-given-for
              >{{this.what row}}</span>
              <span
                class="text-xs wrap-anywhere"
                data-test-given-from
              >{{this.whereFrom row}}</span>
              {{#if (isWaiting row.mine)}}
                <span class="text-xs" data-test-handing-back>{{handingBackText
                    row.mine.handing_back
                  }}</span>
              {{/if}}
            </span>
            {{#if (canSpend row.mine)}}
              <span class="flex shrink-0 flex-col items-end gap-1.5">
                {{#if row.forGroceries}}
                  <LinkTo
                    @route="authenticated.expenses.index"
                    @query={{hash add="groceries" from=row.from month=null}}
                    class="text-[13px] font-semibold"
                    data-test-spend-given
                  >Spend ›</LinkTo>
                {{else}}
                  <LinkTo
                    @route="authenticated.expenses.index"
                    @query={{hash
                      add="bill"
                      bill=row.mine.bill.id
                      name=row.mine.given_for
                      from=row.from
                      month=null
                    }}
                    class="text-[13px] font-semibold"
                    data-test-pay-given
                  >Pay ›</LinkTo>
                {{/if}}
                <LinkTo
                  @route="authenticated.funds"
                  @query={{hash fund=row.from move="hand" month=null}}
                  class="text-[13px] font-semibold"
                  data-test-hand-back
                >Hand back ›</LinkTo>
              </span>
            {{/if}}
          </div>
        {{/each}}
      </section>
    {{/if}}
  </template>
}
