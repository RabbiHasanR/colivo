import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import { todayIn } from '../../utils/dates';
import { fundOf, heldBy, isNone, withShoppers } from '../../utils/funds';
import { newId } from '../../utils/ids';
import { formatTaka } from '../../utils/money';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import { byName, firstName } from '../../utils/names';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import StatCard from '../home/stat-card';
import Button from '../ui/button';
import Card from '../ui/card';
import Field from '../ui/field';
import ScrollBox from '../ui/scroll-box';
import FormError from '../ui/form-error';
import GiveForBill from './give-for-bill';
import Select, { type SelectOption } from '../ui/select';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';

/** Under Amount (colivo-design/web/WebGiveMoney.html, D2). */
const RULES =
  "You can't give more than the cash you hold, even if another holder has more. Leftover is handed back to a grocery fund holder, who confirms it.";

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-2.5 text-left whitespace-nowrap';

interface GiveMoneyPageSignature {
  Args: {
    /** The home's current members, to choose who is shopping or will pay. */
    members?: Array<{ id: string; name: string }>;
    /** The bill chosen for To pay a bill, from Bills to pay. */
    billId?: string | null;
    /** The current time; tests fix it. */
    now?: Date;
  };
}

/**
 * Give money (colivo-design/web/WebGiveMoney.html), for groceries: a
 * grocery fund holder gives a shopper cash from what they hold (B25).
 * Each give gets its own id, kept until it is saved.
 */
export default class GiveMoneyPage extends Component<GiveMoneyPageSignature> {
  @service declare entries: EntriesService;
  @service declare funds: FundsService;
  @service declare session: SessionService;

  @tracked id = newId();
  @tracked shopperId = '';
  @tracked amount = '';
  @tracked refusal: Refusal | null = null;

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  get fund(): Fund | undefined {
    return fundOf(this.funds.shown, 'grocery');
  }

  /** Grocery money is given by the grocery fund's holders. */
  get givesGroceries(): boolean {
    return Boolean(heldBy(this.fund, this.myId));
  }

  /** Money for bills is given by the home fund's holders (FR-71). */
  get givesForBills(): boolean {
    return Boolean(heldBy(fundOf(this.funds.shown, 'home'), this.myId));
  }

  /** The grocery fund cash I hold and can give: none locked (B30). */
  get held(): string {
    return formatTaka(heldBy(this.fund, this.myId)?.can_spend ?? '0');
  }

  /** "Plus ৳500 out with Maruf · you can give up to ৳140". */
  get heldNote(): string {
    const out = this.fund && withShoppers(this.fund);
    const upTo = `can give up to ${this.held}`;
    return out
      ? `Plus ${out.amount} out with ${out.names} · you ${upTo}`
      : `You ${upTo}`;
  }

  /**
   * Money with members now: each shopper with grocery money left (B29),
   * then each with home fund money left for a bill (Phase 5, B27).
   */
  get withMembers(): Array<{
    name: string;
    for: string;
    from: string;
    left: string;
  }> {
    const left = (fund: Fund | undefined) =>
      (fund?.with_shoppers ?? []).filter((each) => !isNone(each.left));
    return [
      ...left(this.fund).map(({ name, left }) => ({
        name,
        for: 'Groceries',
        from: 'Grocery fund',
        left,
      })),
      ...left(fundOf(this.funds.shown, 'home')).map(({ name, bill, left }) => ({
        name,
        for: bill?.name ?? '',
        from: 'Home fund',
        left,
      })),
    ];
  }

  /** Who is shopping: the current members but me, A to Z. */
  get shoppers(): SelectOption[] {
    const others = (this.args.members ?? []).filter(
      (each) => each.id !== this.myId,
    );
    return [
      { value: '', label: 'Choose who is shopping' },
      ...byName(others).map((each) => ({ value: each.id, label: each.name })),
    ];
  }

  /** The shopper's first name, once one is chosen. */
  get shopper(): string | undefined {
    const shopper = this.args.members?.find(
      (each) => each.id === this.shopperId,
    );
    return shopper && firstName(shopper.name);
  }

  /** The shopper's first name once a shopper and amount are chosen. */
  get chosen(): string | undefined {
    return this.amount ? this.shopper : undefined;
  }

  /** The give stays with me, locked, until they confirm it (B65). */
  get whoConfirms(): string {
    return `${this.shopper ?? 'The shopper'} confirms it before they can spend it.`;
  }

  /** "Give ৳500 to Maruf" once both are chosen. */
  get giveLabel(): string {
    return this.chosen
      ? `Give ${formatTaka(this.amount)} to ${this.chosen}`
      : 'Give money';
  }

  /** The rules, after "Maruf can spend up to ৳500" once both are chosen. */
  get hint(): string {
    return this.chosen
      ? `${this.chosen} can spend up to ${formatTaka(this.amount)} on groceries. ${RULES}`
      : RULES;
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  @action setShopper(value: string): void {
    this.shopperId = value;
  }

  @action setAmount(value: string): void {
    this.amount = value;
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const { fund } = this;
    if (!fund) return;
    try {
      await this.entries.give({
        id: this.id,
        fund_id: fund.id,
        member_id: this.shopperId,
        occurred_on: todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE),
        amount: this.amount,
      });
    } catch (error) {
      // Not given: the form keeps what was typed, and the same id goes
      // with the next try.
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.refusal = null;
    // Given: the next give is another one.
    this.id = newId();
    this.shopperId = '';
    this.amount = '';
  }

  <template>
    <div class="flex flex-wrap items-start gap-4">
      <div class="flex min-w-0 flex-[999_1_640px] flex-col gap-4">
        {{#if this.givesGroceries}}
          <Card
            class="flex min-w-0 flex-col"
            aria-label="For groceries · from the grocery fund"
          >
            <h2 class="px-4 pt-3.5 pb-1.5 text-base font-semibold">
              For groceries · from the grocery fund
            </h2>
            <form class="px-4 pt-1 pb-4" {{on "submit" this.submit}}>
              <Stack>
                <div class="flex flex-wrap gap-3">
                  <StatCard
                    @label="Grocery fund cash you hold"
                    @value={{this.held}}
                    @note={{this.heldNote}}
                    data-test-cash-you-hold
                  />
                </div>
                <Field
                  @label="Who is shopping"
                  @errors={{get this.fieldErrors "member_id"}}
                  data-test-field="member_id"
                  as |id|
                >
                  <Select
                    id={{id}}
                    @options={{this.shoppers}}
                    @value={{this.shopperId}}
                    @onChange={{this.setShopper}}
                    data-test-give-shopper
                  />
                </Field>
                <Field
                  @label="Amount (৳)"
                  @errors={{get this.fieldErrors "amount"}}
                  data-test-field="amount"
                  as |id|
                >
                  <TextInput
                    id={{id}}
                    inputmode="decimal"
                    @value={{this.amount}}
                    @onInput={{this.setAmount}}
                    data-test-give-amount
                  />
                </Field>
                <p
                  class="rounded-field bg-tag-rent px-3.5 py-3 text-sm text-tag-rent-ink"
                  data-test-give-hint
                >{{this.hint}}</p>
                {{#if this.refusal.message}}
                  <FormError
                    data-test-give-error
                  >{{this.refusal.message}}</FormError>
                {{/if}}
                <div>
                  <Button
                    type="submit"
                    data-test-save-give
                  >{{this.giveLabel}}</Button>
                </div>
                <p
                  class="text-[13px] text-muted"
                  data-test-give-who-confirms
                >{{this.whoConfirms}}</p>
              </Stack>
            </form>
          </Card>
        {{/if}}
        {{#if this.givesForBills}}
          <GiveForBill
            @members={{@members}}
            @billId={{@billId}}
            @now={{@now}}
          />
        {{/if}}
      </div>
      <div class="flex min-w-0 flex-[1_1_320px] flex-col gap-4">
        {{#if this.withMembers.length}}
          <Card
            class="flex min-w-0 flex-col overflow-hidden"
            aria-label="Money with members now"
          >
            <h2 class="px-4 pt-3.5 pb-1.5 text-base font-semibold">
              Money with members now
            </h2>
            <ScrollBox>
              <table
                class="w-full border-collapse text-sm tabular-nums"
                data-test-with-members
              >
                <thead>
                  <tr>
                    <th scope="col" class={{HEAD}}>Member</th>
                    <th scope="col" class={{HEAD}}>For</th>
                    <th scope="col" class={{HEAD}}>From</th>
                    <th scope="col" class="{{HEAD}} text-right">Amount</th>
                  </tr>
                </thead>
                <tbody>
                  {{#each this.withMembers as |shopper|}}
                    <tr class="border-t border-divider">
                      <th scope="row" class="{{CELL}} font-medium">
                        {{firstName shopper.name}}
                      </th>
                      <td class={{CELL}}>{{shopper.for}}</td>
                      <td class={{CELL}}>{{shopper.from}}</td>
                      <td class="{{CELL}} text-right">
                        {{formatTaka shopper.left}}
                      </td>
                    </tr>
                  {{/each}}
                </tbody>
              </table>
            </ScrollBox>
          </Card>
        {{/if}}
        <p class="rounded-card bg-tag-rent p-4 text-sm text-muted">
          Grocery fund holders give grocery money; home fund holders give money
          for bills.
        </p>
      </div>
    </div>
  </template>
}
