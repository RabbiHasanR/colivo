import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type FundsService from '../../services/funds';
import type { Entry } from '../../services/entries';
import type { Fund } from '../../services/funds';
import type MembersService from '../../services/members';
import type SessionService from '../../services/session';
import { dayMonth, dayTime } from '../../utils/dates';
import { itemsText, waitingForText, waitingText } from '../../utils/entries';
import {
  fundOf,
  givenText,
  handingBackText,
  heldBy,
  holderText,
  homeFundNote,
  isNone,
  leftText,
  shopperRoleText,
  shopperSpentText,
  takaIn,
  takaOut,
  withShoppers,
} from '../../utils/funds';
import { formatTaka } from '../../utils/money';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import { firstName } from '../../utils/names';
import { putInText } from '../../utils/payments';
import { roleLabel } from '../../utils/roles';
import EntryActions from '../expenses/entry-actions';
import ExpensesTabs from '../expenses/expenses-tabs';
import StatCard from '../home/stat-card';
import Button, { buttonClasses } from '../ui/button';
import Card from '../ui/card';
import Notice from '../ui/notice';
import ScrollBox from '../ui/scroll-box';
import Tag from '../ui/tag';
import HandBackDialog from './hand-back-dialog';
import PutMoneyIn from './put-money-in';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-2.5 text-left whitespace-nowrap';
const TABLE = 'w-full border-collapse text-sm tabular-nums';

/**
 * Expenses · Funds (colivo-design/web/WebGroceryFund.html): the cash
 * in the fund, who holds it, and the month's money put in and spent (B23).
 */
export default class FundsPage extends Component {
  @service declare funds: FundsService;
  @service declare members: MembersService;
  @service declare session: SessionService;

  @tracked puttingIn = false;
  /** Whose money's choices: read when Put money in opens (B71). */
  @tracked givers: Array<{ id: string; name: string }> = [];
  @tracked handingBack = false;

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  get grocery(): Fund | undefined {
    return fundOf(this.funds.shown, 'grocery');
  }

  /** Only a grocery fund holder gives grocery money (B25). */
  get givesMoney(): boolean {
    return Boolean(heldBy(this.grocery, this.myId));
  }

  get home(): Fund | undefined {
    return fundOf(this.funds.shown, 'home');
  }

  /** Both funds' gives and handovers not confirmed yet (B65). */
  get waitingMoves(): Entry[] {
    return (this.funds.shown ?? []).flatMap((fund) => fund.waiting);
  }

  get homeTotal(): string {
    return this.home?.total ?? '0';
  }

  /** A holder of either fund hands their cash over (B30). */
  get handsOver(): boolean {
    return Boolean(
      heldBy(this.grocery, this.myId) ?? heldBy(this.home, this.myId),
    );
  }

  get subtitle(): string {
    const grocery = formatTaka(this.grocery?.total ?? '0');
    const home = formatTaka(this.home?.total ?? '0');
    return `Who holds the home's cash · grocery fund ${grocery} · home fund ${home}`;
  }

  @action async putMoneyIn(): Promise<void> {
    this.givers = await this.members.current();
    this.puttingIn = true;
  }

  @action closePutMoneyIn(): void {
    this.puttingIn = false;
  }

  /** My own row: I hand back what is left to spend (B28). */
  handsBack = (shopper: { id: string; can_spend: string }): boolean =>
    shopper.id === this.myId && !isNone(shopper.can_spend);

  @action handBack(): void {
    this.handingBack = true;
  }

  @action closeHandBack(): void {
    this.handingBack = false;
  }

  <template>
    <div class="flex flex-wrap items-center gap-2">
      <ExpensesTabs @current="funds" />
      <p class="grow text-[13px] text-muted" data-test-funds-subtitle>
        {{this.subtitle}}
      </p>
      {{#if this.handsOver}}
        <LinkTo
          @route="authenticated.expenses.handover"
          class={{buttonClasses "outline"}}
          data-test-hand-over-cash
        >Hand over cash</LinkTo>
      {{/if}}
      {{#if this.givesMoney}}
        <LinkTo
          @route="authenticated.expenses.give"
          class={{(buttonClasses)}}
          data-test-give-for-groceries
        >Give for groceries</LinkTo>
      {{/if}}
      {{#if this.session.isOwnerOrManager}}
        <LinkTo
          @route="authenticated.expenses.payments"
          class={{buttonClasses "outline"}}
          data-test-record-payment
        >Record payment</LinkTo>
      {{/if}}
      {{#if this.grocery}}
        <Button
          @variant="secondary"
          data-test-put-money-in
          {{on "click" this.putMoneyIn}}
        >Put money in</Button>
      {{/if}}
    </div>
    {{#let this.grocery as |grocery|}}
      {{#if grocery}}
        <div class="flex flex-wrap gap-3">
          <StatCard
            @label="Grocery fund"
            @value={{formatTaka grocery.held}}
            @note={{if grocery.running_low "Running low" ""}}
            @low={{grocery.running_low}}
            data-test-fund-card="in"
          />
          {{#let (withShoppers grocery) as |out|}}
            {{#if out}}
              <StatCard
                @label="With shoppers"
                @value={{out.amount}}
                @note={{out.names}}
                data-test-fund-card="with-shoppers"
              />
            {{/if}}
          {{/let}}
          <StatCard
            @label="Put in this month"
            @value={{formatTaka grocery.put_in_total}}
            @note=""
            data-test-fund-card="put-in"
          />
          <StatCard
            @label="Spent this month"
            @value={{formatTaka grocery.spent_total}}
            @note=""
            data-test-fund-card="spent"
          />
          <StatCard
            @label="Home fund"
            @value={{formatTaka this.homeTotal}}
            @note={{homeFundNote this.home}}
            @empty={{isNone this.homeTotal}}
            data-test-fund-card="home"
          />
        </div>
        <div class="flex flex-wrap items-start gap-4">
          <div class="flex min-w-0 flex-[999_1_640px] flex-col gap-4">
            {{#if this.waitingMoves.length}}
              <Card class="flex min-w-0 flex-col" data-test-waiting-moves>
                <h2
                  class="px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold"
                >
                  Waiting to be confirmed
                </h2>
                {{#each this.waitingMoves key="id" as |move|}}
                  <div
                    class="flex flex-wrap items-center justify-between gap-2 border-t border-divider px-4 py-2.5"
                    data-test-waiting-move={{move.id}}
                  >
                    <span class="text-sm">{{waitingText move}}</span>
                    <span class="flex flex-wrap items-center gap-2">
                      <Tag @tone="amber">{{waitingForText move}}</Tag>
                      <EntryActions @entry={{move}} />
                    </span>
                  </div>
                {{/each}}
              </Card>
            {{/if}}
            <Card
              class="flex min-w-0 flex-col overflow-hidden"
              aria-label="Money put in"
            >
              <h2 class="px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold">
                Money put in
              </h2>
              {{#each (array grocery this.home) as |fund|}}
                {{#if fund}}
                  <h3 class="px-4 pt-2 text-[13px] font-semibold text-muted">
                    {{if (isGrocery fund) "Grocery fund" "Home fund"}}
                  </h3>
                  <ScrollBox>
                    <table class={{TABLE}}>
                      <thead>
                        <tr>
                          <th scope="col" class={{HEAD}}>Date</th>
                          <th scope="col" class={{HEAD}}>Who</th>
                          <th scope="col" class={{HEAD}}>How</th>
                          <th scope="col" class={{HEAD}}>Added by</th>
                          <th scope="col" class="{{HEAD}} text-right">
                            Amount
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {{#each fund.put_in as |entry|}}
                          <tr
                            class="border-t border-divider"
                            data-test-put-in={{entry.id}}
                          >
                            <th scope="row" class="{{CELL}} font-medium">
                              {{dayMonth entry.occurred_on}}
                            </th>
                            <td class={{CELL}}>
                              {{firstName entry.member.name}}
                            </td>
                            <td class={{CELL}}>
                              <span class="flex flex-wrap items-center gap-2">
                                <span data-test-put-in-how>
                                  {{putInText entry}}
                                </span>
                                {{#if (isWaiting entry)}}
                                  <Tag @tone="amber" data-test-waiting>
                                    {{waitingForText entry}}
                                  </Tag>
                                  <EntryActions @entry={{entry}} />
                                {{/if}}
                              </span>
                            </td>
                            <td class={{CELL}} data-test-added-by>
                              {{firstName entry.created_by}}
                              ·
                              {{roleLabel entry.created_by_role}}
                              <span class="block text-xs text-muted">
                                {{dayTime entry.created_at DEFAULT_TIME_ZONE}}
                              </span>
                            </td>
                            <td class="{{CELL}} text-right text-primary">
                              {{takaIn entry.amount}}
                            </td>
                          </tr>
                        {{/each}}
                      </tbody>
                      <tfoot>
                        <tr
                          class="border-t-2 border-line font-semibold"
                          data-test-put-in-total={{fund.kind}}
                        >
                          <td class={{CELL}} colspan="4">Put in</td>
                          <td class="{{CELL}} text-right">
                            {{takaIn fund.put_in_total}}
                          </td>
                        </tr>
                      </tfoot>
                    </table>
                  </ScrollBox>
                {{/if}}
              {{/each}}
            </Card>
            <Card
              class="flex min-w-0 flex-col overflow-hidden"
              aria-label="Spent from the fund"
            >
              <h2 class="px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold">
                Spent from the fund
              </h2>
              <ScrollBox>
                <table class={{TABLE}}>
                  <thead>
                    <tr>
                      <th scope="col" class={{HEAD}}>Date</th>
                      <th scope="col" class={{HEAD}}>Items</th>
                      <th scope="col" class={{HEAD}}>Bought by</th>
                      <th scope="col" class="{{HEAD}} text-right">Amount</th>
                    </tr>
                  </thead>
                  <tbody>
                    {{#each grocery.spent as |entry|}}
                      <tr
                        class="border-t border-divider"
                        data-test-spent={{entry.id}}
                      >
                        <th scope="row" class="{{CELL}} font-medium">
                          {{dayMonth entry.occurred_on}}
                        </th>
                        <td class="{{CELL}} whitespace-normal">
                          {{itemsText entry}}
                          {{#if (isWaiting entry)}}
                            <Tag @tone="amber" data-test-waiting>Waiting</Tag>
                          {{/if}}
                        </td>
                        <td class={{CELL}}>{{firstName entry.member.name}}</td>
                        <td class="{{CELL}} text-right">
                          {{takaOut entry.shared_part}}
                        </td>
                      </tr>
                    {{/each}}
                  </tbody>
                  <tfoot>
                    <tr
                      class="border-t-2 border-line font-semibold"
                      data-test-spent-total
                    >
                      <td class={{CELL}} colspan="3">Spent</td>
                      <td class="{{CELL}} text-right">
                        {{takaOut grocery.spent_total}}
                      </td>
                    </tr>
                  </tfoot>
                </table>
              </ScrollBox>
            </Card>
            <Card
              class="flex min-w-0 flex-col overflow-hidden"
              aria-label="Who holds the funds"
            >
              <h2 class="px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold">
                Who holds the funds
              </h2>
              {{#each (array this.grocery this.home) as |fund|}}
                {{#if fund}}
                  <h3 class="px-4 pt-2 text-[13px] font-semibold text-muted">
                    {{if (isGrocery fund) "Grocery fund" "Home fund"}}
                  </h3>
                  <ScrollBox>
                    <table class={{TABLE}} data-test-holders={{fund.kind}}>
                      <thead>
                        <tr>
                          <th scope="col" class={{HEAD}}>Holder</th>
                          <th scope="col" class={{HEAD}}>Role</th>
                          <th scope="col" class="{{HEAD}} text-right">Cash</th>
                        </tr>
                      </thead>
                      <tbody>
                        {{#each fund.holders as |holder|}}
                          <tr
                            class="border-t border-divider"
                            data-test-holder={{holder.id}}
                          >
                            <th scope="row" class="{{CELL}} font-medium">
                              {{holder.name}}
                            </th>
                            <td
                              class="{{CELL}} text-muted"
                              data-test-holder-role
                            >
                              {{holderText holder}}
                            </td>
                            <td class="{{CELL}} text-right">
                              {{formatTaka holder.cash}}
                            </td>
                          </tr>
                        {{/each}}
                        {{#each fund.with_shoppers as |shopper|}}
                          {{#unless (isNone shopper.left)}}
                            <tr class="border-t border-divider">
                              <th scope="row" class="{{CELL}} font-medium">
                                {{shopper.name}}
                              </th>
                              <td class="{{CELL}} text-muted">
                                {{shopperRoleText shopper}}
                              </td>
                              <td
                                class="{{CELL}}
                                  text-right text-tag-grocery-fund-ink"
                              >
                                {{formatTaka shopper.left}}
                              </td>
                            </tr>
                          {{/unless}}
                        {{/each}}
                      </tbody>
                      <tfoot>
                        <tr class="border-t-2 border-line font-semibold">
                          <th scope="row" class={{CELL}} colspan="2">Total</th>
                          <td class="{{CELL}} text-right">
                            {{formatTaka fund.total}}
                          </td>
                        </tr>
                      </tfoot>
                    </table>
                  </ScrollBox>
                {{/if}}
              {{/each}}
              <p class="px-4 pt-2 pb-4 text-[13px] text-muted">
                Each holder spends or gives out only the cash they hold. Money
                paid to a holder counts once they confirm it; a handover stays
                with the giver, locked, until the receiver confirms.
              </p>
            </Card>
            {{#if grocery.with_shoppers.length}}
              <Card
                class="flex min-w-0 flex-col overflow-hidden"
                aria-label="With shoppers"
              >
                <h2
                  class="px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold"
                >
                  With shoppers
                </h2>
                <ScrollBox>
                  <table class={{TABLE}}>
                    <thead>
                      <tr>
                        <th scope="col" class={{HEAD}}>Shopper</th>
                        <th scope="col" class={{HEAD}}>Given</th>
                        <th scope="col" class={{HEAD}}>Spent</th>
                        <th scope="col" class="{{HEAD}} text-right">Left</th>
                      </tr>
                    </thead>
                    <tbody>
                      {{#each grocery.with_shoppers as |shopper|}}
                        <tr
                          class="border-t border-divider"
                          data-test-shopper={{shopper.id}}
                        >
                          <th scope="row" class="{{CELL}} font-medium">
                            {{firstName shopper.name}}
                            {{#if (this.handsBack shopper)}}
                              <button
                                type="button"
                                class="block cursor-pointer text-[13px] font-semibold text-primary"
                                data-test-hand-back
                                {{on "click" this.handBack}}
                              >Hand back ›</button>
                            {{/if}}
                          </th>
                          <td class={{CELL}} data-test-shopper-given>
                            {{givenText shopper}}
                          </td>
                          <td class={{CELL}} data-test-shopper-spent>
                            {{shopperSpentText shopper}}
                          </td>
                          <td class="{{CELL}} text-right">
                            <span data-test-shopper-left>
                              {{leftText shopper}}
                            </span>
                            {{#unless (isNone shopper.handing_back)}}
                              <span
                                class="block text-xs text-muted"
                                data-test-handing-back
                              >{{handingBackText shopper.handing_back}}</span>
                            {{/unless}}
                          </td>
                        </tr>
                      {{/each}}
                    </tbody>
                  </table>
                </ScrollBox>
              </Card>
            {{/if}}
          </div>
          <div class="flex min-w-0 flex-[1_1_320px] flex-col gap-4">
            <p class="rounded-card bg-tag-rent p-4 text-sm text-muted">
              Money put in is credited to whoever gave it. Spending from the
              grocery fund counts toward the cost per meal but gives no credit
              to the shopper, because it wasn't their money. Whatever is left
              when the month closes opens next month's fund.
            </p>
            <Notice @tone="warning">Only the fund keeper or a manager can take
              money out, and never more than is in the fund.</Notice>
          </div>
        </div>
        {{#if this.handingBack}}
          <HandBackDialog @fund={{grocery}} @onClose={{this.closeHandBack}} />
        {{/if}}
        {{#if this.puttingIn}}
          <PutMoneyIn
            @fund={{grocery}}
            @members={{this.givers}}
            @onClose={{this.closePutMoneyIn}}
          />
        {{/if}}
      {{/if}}
    {{/let}}
  </template>
}

function isWaiting(entry: { status: string }): boolean {
  return entry.status === 'waiting';
}

function isGrocery(fund: { kind: string }): boolean {
  return fund.kind === 'grocery';
}

function array<T>(...items: T[]): T[] {
  return items;
}
