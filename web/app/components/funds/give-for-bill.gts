import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type BillsService from '../../services/bills';
import type { ToPayLine } from '../../services/bills';
import type EntriesService from '../../services/entries';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import { billChoiceText, billsToChoose } from '../../utils/bills';
import { todayIn } from '../../utils/dates';
import { fundOf, heldBy } from '../../utils/funds';
import { newId } from '../../utils/ids';
import { amountToType, formatTaka } from '../../utils/money';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import { byName, firstName } from '../../utils/names';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import StatCard from '../home/stat-card';
import Button from '../ui/button';
import Card from '../ui/card';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Select, { type SelectOption } from '../ui/select';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';

interface GiveForBillSignature {
  Args: {
    /** The home's current members, to choose who will pay it. */
    members?: Array<{ id: string; name: string }>;
    /** The bill chosen when the page opens, from Bills to pay. */
    billId?: string | null;
    /** The current time; tests fix it. */
    now?: Date;
  };
}

/**
 * Give money → To pay a bill (colivo-design/web/WebGiveMoney.html): a home
 * fund holder gives a member money from the cash they hold to pay one of
 * the bills to pay (B23). Each give gets its own id, kept until it is
 * saved.
 */
export default class GiveForBill extends Component<GiveForBillSignature> {
  @service declare bills: BillsService;
  @service declare entries: EntriesService;
  @service declare funds: FundsService;
  @service declare session: SessionService;

  @tracked id = newId();
  @tracked billId = this.args.billId ?? '';
  @tracked memberId = '';
  @tracked amount = amountToType(this.line?.amount);
  @tracked refusal: Refusal | null = null;

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  get fund(): Fund | undefined {
    return fundOf(this.funds.shown, 'home');
  }

  /** What I can give: the home fund cash I hold, none locked (B23). */
  get upTo(): string {
    return formatTaka(heldBy(this.fund, this.myId)?.can_spend ?? '0');
  }

  /**
   * "you hold ৳3,120, free to spend ৳1,620". Until Phase 7 sets deposits
   * aside, what I hold is never more than is free to spend.
   */
  get upToLabel(): string {
    const held = formatTaka(heldBy(this.fund, this.myId)?.cash ?? '0');
    const free = formatTaka(this.bills.toPay?.free_to_spend ?? '0');
    return `You can give up to · you hold ${held}, free to spend ${free}`;
  }

  /** The bills to pay of this month and earlier ones. */
  get choices(): ToPayLine[] {
    return this.bills.toPay ? billsToChoose(this.bills.toPay) : [];
  }

  get billOptions(): SelectOption[] {
    const month = this.bills.toPay?.month ?? '';
    return [
      { value: '', label: 'Choose the bill' },
      ...this.choices.map((line) => ({
        value: line.bill_id ?? '',
        label: billChoiceText(line, month),
      })),
    ];
  }

  get line(): ToPayLine | undefined {
    return this.choices.find((each) => each.bill_id === this.billId);
  }

  /** Who will pay it: the current members but me, A to Z. */
  get memberOptions(): SelectOption[] {
    const others = (this.args.members ?? []).filter(
      (each) => each.id !== this.myId,
    );
    return [
      { value: '', label: 'Choose who will pay it' },
      ...byName(others).map((each) => ({ value: each.id, label: each.name })),
    ];
  }

  /** The member's first name, once one is chosen. */
  get member(): string | undefined {
    const member = this.args.members?.find((each) => each.id === this.memberId);
    return member && firstName(member.name);
  }

  /** The give stays with me, locked, until they confirm it (B23). */
  get whoConfirms(): string {
    return `${this.member ?? 'The member'} confirms it before they can spend it.`;
  }

  /** "Maruf gets ৳1,500 for Cook. When they pay, the bill is marked paid." */
  get hint(): string | undefined {
    const { line, member } = this;
    if (!line || !member || !this.amount) return undefined;
    return `${member} gets ${formatTaka(this.amount)} for ${line.bill_category.name}. When they pay, the bill is marked paid.`;
  }

  get giveLabel(): string {
    return this.member && this.amount
      ? `Give ${formatTaka(this.amount)} to ${this.member}`
      : 'Give money';
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  @action setBill(value: string): void {
    this.billId = value;
    // What is left of the bill, to start with (B23).
    this.amount = amountToType(this.line?.amount);
  }

  @action setMember(value: string): void {
    this.memberId = value;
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
        member_id: this.memberId,
        occurred_on: todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE),
        amount: this.amount,
        bill_id: this.billId,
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
    this.billId = '';
    this.memberId = '';
    this.amount = '';
  }

  <template>
    <Card
      class="flex min-w-0 flex-col"
      aria-label="To pay a bill · from the home fund"
      data-test-give-for-bill
    >
      <h2 class="px-4 pt-3.5 pb-1.5 text-base font-semibold">
        To pay a bill · from the home fund
      </h2>
      <form class="px-4 pt-1 pb-4" {{on "submit" this.submit}}>
        <Stack>
          <div class="flex flex-wrap gap-3">
            <StatCard
              @label={{this.upToLabel}}
              @value={{this.upTo}}
              @note=""
              data-test-bill-cash-you-hold
            />
          </div>
          <Field
            @label="Which bill"
            @errors={{get this.fieldErrors "bill_id"}}
            data-test-field="bill_id"
            as |id|
          >
            <Select
              id={{id}}
              @options={{this.billOptions}}
              @value={{this.billId}}
              @onChange={{this.setBill}}
              data-test-give-bill
            />
          </Field>
          <Field
            @label="Who will pay it"
            @errors={{get this.fieldErrors "member_id"}}
            data-test-field="member_id"
            as |id|
          >
            <Select
              id={{id}}
              @options={{this.memberOptions}}
              @value={{this.memberId}}
              @onChange={{this.setMember}}
              data-test-give-bill-member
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
              data-test-give-bill-amount
            />
          </Field>
          {{#if this.hint}}
            <p
              class="rounded-field bg-tag-rent px-3.5 py-3 text-sm text-tag-rent-ink"
              data-test-give-bill-hint
            >{{this.hint}}</p>
          {{/if}}
          {{#if this.refusal.message}}
            <FormError
              data-test-give-bill-error
            >{{this.refusal.message}}</FormError>
          {{/if}}
          <div>
            <Button
              type="submit"
              data-test-save-give-bill
            >{{this.giveLabel}}</Button>
          </div>
          <p
            class="text-[13px] text-muted"
            data-test-give-bill-who-confirms
          >{{this.whoConfirms}}</p>
        </Stack>
      </form>
    </Card>
  </template>
}
