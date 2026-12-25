import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { fn, get } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type { BillCategory } from '../../services/bill-categories';
import type BillsService from '../../services/bills';
import type { Bill, BillsToPay, ToPayLine } from '../../services/bills';
import type EntriesService from '../../services/entries';
import type {
  BillPaymentFields,
  EntriesMonth,
  Entry,
} from '../../services/entries';
import type SessionService from '../../services/session';
import { billsToChoose, toPayChoiceText } from '../../utils/bills';
import { todayIn } from '../../utils/dates';
import {
  BILL_SOURCES,
  linesSum,
  paidFromOptions,
  PART_LABELS,
  partHint,
  payerOptions,
  type Spendable,
  whoConfirmsText,
} from '../../utils/entries';
import type { UploadedFile } from '../../utils/files';
import { newId } from '../../utils/ids';
import { DEFAULT_TIME_ZONE, formatMonth } from '../../utils/months';
import { checksRefusal, entryRefusal, type Refusal } from '../../utils/refusal';
import { eq } from '../../utils/template';
import FilePicker from '../files/file-picker';
import Button from '../ui/button';
import { choiceClasses } from '../ui/choice-classes';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Select, { type SelectOption } from '../ui/select';
import TextInput from '../ui/text-input';
import ItemLines, { type ItemLine } from './item-lines';

const RECEIPT_LABEL = '+ Receipt, screenshot or photo (required)';
const NO_RECEIPT = 'Add a receipt, screenshot or photo.';

/** Is it paid? */
const PAID = [
  { paid: true, value: 'yes', label: 'Yes, paid' },
  { paid: false, value: 'no', label: 'Not paid yet' },
];

/** Someone who can pay a bill, or be paid one. */
interface Person {
  id: string;
  name: string;
}

interface BillFormSignature {
  Args: {
    /** Things bought for the home, not one of its bills. */
    household?: boolean;
    /** The home's current members, who may have paid it. */
    members: Person[];
    /** What each member can spend now; those with nothing left out. */
    spendableBy?: EntriesMonth['spendable_by'];
    /** The home's bills (bill categories) that are not removed. */
    categories: BillCategory[];
    /** The home's current contacts, whom it may have been paid to. */
    contacts: Person[];
    /** What the home still owes now. */
    toPay: BillsToPay;
    /** The current time; tests fix it. */
    now?: Date;
    /** Called once it is saved, with it as saved. */
    onSaved?: (saved: Entry) => void;
    /** Called once a bill not paid yet is added. */
    onAdded?: (added: Bill) => void;
  };
}

/**
 * Add expense's form for a bill or household things (Phase 5, B54): one of
 * the bills to pay, or one of our bills paid on the spot, with a receipt;
 * or, for the owner and managers, a bill not paid yet. Each keeps its id until it is saved, so a retry saves it once.
 */
export default class BillForm extends Component<BillFormSignature> {
  @service declare bills: BillsService;
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  @tracked id = newId();
  /** Which bill?: a bill to pay's id, or a bill category's. */
  @tracked choice = '';
  @tracked saidPaid = true;
  @tracked note = '';
  @tracked amount = '';
  /** Household things as priced items, instead of an amount (B55). */
  @tracked lines: ItemLine[] = [];
  @tracked typedMonth: string | null = null;
  @tracked dueOn = '';
  @tracked typedDate: string | null = null;
  @tracked typedPayer: string | null = null;
  @tracked source: BillPaymentFields['paid_from'] = 'pocket';
  @tracked sharedPart = '';
  @tracked typedPaidTo: string | null = null;
  @tracked receipt: UploadedFile | null = null;
  @tracked refusal: Refusal | null = null;

  /** The bills to pay of this month and earlier ones. */
  get owed(): ToPayLine[] {
    return billsToChoose(this.args.toPay);
  }

  /**
   * Our bills that can be paid on the spot. Household has a choice of its
   * own, and one already to pay this month is offered as that.
   */
  get others(): BillCategory[] {
    const { month } = this.args.toPay;
    const owedNow = this.owed
      .filter((line) => line.month === month)
      .map((line) => line.bill_category.id);
    return this.args.categories.filter(
      ({ id, starting }) => starting !== 'household' && !owedNow.includes(id),
    );
  }

  get billOptions(): SelectOption[] {
    const { month } = this.args.toPay;
    return [
      { value: '', label: 'Choose the bill' },
      ...this.owed.map((line) => ({
        value: line.bill_id ?? '',
        label: toPayChoiceText(line, month),
      })),
      ...this.others.map(({ id, name }) => ({ value: id, label: name })),
    ];
  }

  /** The bill to pay chosen. */
  get line(): ToPayLine | undefined {
    return this.owed.find((each) => each.bill_id === this.choice);
  }

  /** The bill category paid on the spot. */
  get category(): BillCategory | undefined {
    return this.args.household
      ? this.args.categories.find(({ starting }) => starting === 'household')
      : this.others.find(({ id }) => id === this.choice);
  }

  /**
   * Is it paid?: the owner and managers can add a bill not paid yet. A bill
   * already to pay is being paid, as are household things.
   */
  get asksIfPaid(): boolean {
    return this.session.isOwnerOrManager && !this.args.household && !this.line;
  }

  get isPaid(): boolean {
    return !this.asksIfPaid || this.saidPaid;
  }

  get hasLines(): boolean {
    return this.lines.length > 0;
  }

  /** The amount typed, or the running sum of the items' prices. */
  get amountShown(): string {
    return this.hasLines
      ? linesSum(this.lines.map((line) => line.price))
      : this.amount;
  }

  /** One of our bills paid on the spot may say what it was. */
  get asksNote(): boolean {
    return this.isPaid && !this.args.household && this.category !== undefined;
  }

  /** Whom a bill was paid to; household things don't say. */
  get asksPaidTo(): boolean {
    return !this.args.household && this.choice !== '';
  }

  /** The months a bill can be for: the home's first month to this one. */
  get months(): SelectOption[] {
    return this.args.toPay.months.map((value) => ({
      value,
      label: formatMonth(value),
    }));
  }

  get month(): string {
    return this.typedMonth ?? this.args.toPay.month;
  }

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  /** A member's bill is theirs; the owner and managers record for anyone. */
  get choosesPayer(): boolean {
    return this.session.isOwnerOrManager;
  }

  get payers(): SelectOption[] {
    return payerOptions(this.args.members, this.myId);
  }

  get payer(): string {
    return this.typedPayer ?? this.myId;
  }

  /** What the payer can spend on bills: home fund cash and money given. */
  get spendable(): Spendable {
    const { home_fund, given_for_bills } =
      this.args.spendableBy?.find((each) => each.member_id === this.payer) ??
      {};
    return { home_fund, given: given_for_bills };
  }

  get paidFrom(): SelectOption[] {
    const mine = this.payer === this.myId;
    return paidFromOptions(mine, this.spendable, BILL_SOURCES);
  }

  /** From shared money: what it doesn't cover is the pocket's (B61). */
  get fromFund(): boolean {
    return this.source !== 'pocket';
  }

  get sharedPartLabel(): string {
    return PART_LABELS[this.source] ?? '';
  }

  get sharedPartHint(): string {
    const mine = this.payer === this.myId;
    return partHint(mine, this.spendable[this.source]);
  }

  get saveLabel(): string {
    return this.isPaid ? 'Save expense' : 'Add to To pay';
  }

  get whoConfirms(): string {
    if (!this.isPaid) return 'It becomes an expense when someone pays it.';
    return whoConfirmsText(this.session.me?.membership.role);
  }

  get date(): string {
    return (
      this.typedDate ?? todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE)
    );
  }

  /** Whom it was paid to: chosen, else the bill's own Paid to (FR-111). */
  get paidTo(): string {
    const own = this.line?.paid_to ?? this.category?.paid_to;
    return this.typedPaidTo ?? own?.id ?? '';
  }

  get paidToOptions(): SelectOption[] {
    const people = this.args.contacts.map(({ id, name }) => ({
      value: id,
      label: name,
    }));
    return [{ value: '', label: 'No one named' }, ...people];
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  get receiptError(): string | undefined {
    return this.refusal?.fieldErrors['receipt_id']?.[0];
  }

  get receiptLabel(): string {
    return this.receipt?.name ?? RECEIPT_LABEL;
  }

  /** Another bill is paid to its own contact. */
  @action choose(value: string): void {
    this.choice = value;
    this.typedPaidTo = null;
  }

  @action sayPaid(paid: boolean): void {
    this.saidPaid = paid;
  }

  @action setMonth(value: string): void {
    this.typedMonth = value;
  }

  @action setDueOn(value: string): void {
    this.dueOn = value;
  }

  @action setNote(value: string): void {
    this.note = value;
  }

  @action setLines(lines: ItemLine[]): void {
    this.lines = lines;
  }

  @action setAmount(value: string): void {
    this.amount = value;
  }

  @action setDate(value: string): void {
    this.typedDate = value;
  }

  /** Another payer has other money: Paid from starts again at the pocket. */
  @action setPayer(value: string): void {
    this.typedPayer = value;
    this.setPaidFrom('pocket');
  }

  @action setPaidFrom(value: string): void {
    // Every Paid from value is a source.
    this.source = value as BillPaymentFields['paid_from'];
    this.sharedPart = '';
  }

  @action setSharedPart(value: string): void {
    this.sharedPart = value;
  }

  @action setPaidTo(value: string): void {
    this.typedPaidTo = value;
  }

  @action uploaded(file: UploadedFile): void {
    this.receipt = file;
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    // Every bill paid needs its receipt (FR-74).
    this.refusal =
      this.isPaid && !this.receipt
        ? checksRefusal({ receipt_id: [NO_RECEIPT] })
        : null;
    if (this.refusal) return;
    try {
      if (this.isPaid) {
        const saved = await this.pay();
        this.args.onSaved?.(saved);
      } else {
        const added = await this.add();
        this.args.onAdded?.(added);
      }
    } catch (error) {
      // Not saved: the form keeps what was typed, and the same id goes
      // with the next try (NFR-08).
      this.refusal = entryRefusal(error, 'bill');
      if (!this.refusal) throw error;
    }
  }

  /** Add a bill not paid yet: the home owes it from now. */
  private add(): Promise<Bill> {
    return this.bills.add({
      id: this.id,
      bill_category_id: this.category?.id,
      month: this.month,
      amount: this.amount,
      ...(this.dueOn ? { due_on: this.dueOn } : {}),
      ...(this.note ? { note: this.note } : {}),
    });
  }

  /** Report it paid, with its receipt. */
  private pay(): Promise<Entry> {
    return this.entries.payBill({
      id: this.id,
      // None means mine.
      ...(this.payer !== this.myId ? { member_id: this.payer } : {}),
      ...(this.line
        ? { bill_id: this.choice }
        : { bill_category_id: this.category?.id }),
      ...(this.hasLines
        ? { lines: this.lines }
        : {
            amount: this.amount,
            ...(this.note && !this.line ? { note: this.note } : {}),
          }),
      occurred_on: this.date,
      paid_from: this.source,
      with_pocket: this.fromFund,
      // Left empty, the API takes all the payer has, up to the amount.
      ...(this.fromFund && this.sharedPart
        ? { shared_part: this.sharedPart }
        : {}),
      ...(this.asksPaidTo && this.paidTo
        ? { paid_to_contact_id: this.paidTo }
        : {}),
      receipt_id: this.receipt!.id,
    });
  }

  <template>
    <form
      class="flex flex-col gap-3"
      data-test-bill-form
      {{on "submit" this.submit}}
    >
      {{#if @household}}
        {{#unless this.hasLines}}
          <Field
            @label="What did you buy?"
            @errors={{get this.fieldErrors "note"}}
            data-test-field="note"
            as |id|
          >
            <TextInput
              id={{id}}
              placeholder="e.g. bulbs, bucket, phenyl"
              @value={{this.note}}
              @onInput={{this.setNote}}
              data-test-expense-note
            />
          </Field>
        {{/unless}}
        <ItemLines @lines={{this.lines}} @onChange={{this.setLines}} />
      {{else}}
        <Field
          @label="Which bill?"
          @errors={{get this.fieldErrors "bill_id"}}
          data-test-field="bill_id"
          as |id|
        >
          <Select
            id={{id}}
            @options={{this.billOptions}}
            @value={{this.choice}}
            @onChange={{this.choose}}
            data-test-expense-bill
          />
        </Field>
      {{/if}}
      {{#if this.asksIfPaid}}
        <fieldset class="flex min-w-0 flex-col">
          <legend class="pb-1.5 text-xs text-muted">Is it paid?</legend>
          <div class="flex flex-wrap gap-1.5">
            {{#each PAID as |answer|}}
              <label
                class={{choiceClasses (eq answer.paid this.saidPaid)}}
                data-test-expense-paid={{answer.value}}
              >
                <input
                  type="radio"
                  class="sr-only"
                  name="expense-paid"
                  value={{answer.value}}
                  checked={{eq answer.paid this.saidPaid}}
                  {{on "change" (fn this.sayPaid answer.paid)}}
                />
                {{answer.label}}
              </label>
            {{/each}}
          </div>
        </fieldset>
      {{/if}}
      {{#if this.asksNote}}
        <Field
          @label="What was it? (optional)"
          @errors={{get this.fieldErrors "note"}}
          data-test-field="note"
          as |id|
        >
          <TextInput
            id={{id}}
            placeholder="e.g. December salary"
            @value={{this.note}}
            @onInput={{this.setNote}}
            data-test-expense-note
          />
        </Field>
      {{/if}}
      <Field
        @label="Amount (৳)"
        @errors={{get this.fieldErrors "amount"}}
        data-test-field="amount"
        as |id|
      >
        <TextInput
          id={{id}}
          inputmode="decimal"
          class="read-only:bg-page read-only:text-ink-soft"
          readonly={{this.hasLines}}
          @value={{this.amountShown}}
          @onInput={{this.setAmount}}
          data-test-expense-amount
        />
      </Field>
      {{#if this.isPaid}}
        <Field
          @label="Date"
          @errors={{get this.fieldErrors "occurred_on"}}
          data-test-field="occurred_on"
          as |id|
        >
          <DateInput
            id={{id}}
            @value={{this.date}}
            @onInput={{this.setDate}}
            data-test-expense-date
          />
        </Field>
        {{#if this.choosesPayer}}
          <Field
            @label="Who paid?"
            @errors={{get this.fieldErrors "member_id"}}
            data-test-field="member_id"
            as |id|
          >
            <Select
              id={{id}}
              @options={{this.payers}}
              @value={{this.payer}}
              @onChange={{this.setPayer}}
              data-test-expense-who-paid
            />
          </Field>
        {{/if}}
        <Field @label="Paid from" as |id|>
          <Select
            id={{id}}
            @options={{this.paidFrom}}
            @value={{this.source}}
            @onChange={{this.setPaidFrom}}
            data-test-expense-paid-from
          />
        </Field>
        {{#if this.fromFund}}
          <Field
            @label={{this.sharedPartLabel}}
            @hint={{this.sharedPartHint}}
            @errors={{get this.fieldErrors "shared_part"}}
            data-test-field="shared_part"
            as |id|
          >
            <TextInput
              id={{id}}
              inputmode="decimal"
              @value={{this.sharedPart}}
              @onInput={{this.setSharedPart}}
              data-test-expense-shared-part
            />
          </Field>
        {{/if}}
        {{#if this.asksPaidTo}}
          <Field
            @label="Paid to"
            @errors={{get this.fieldErrors "paid_to_contact_id"}}
            data-test-field="paid_to_contact_id"
            as |id|
          >
            <Select
              id={{id}}
              @options={{this.paidToOptions}}
              @value={{this.paidTo}}
              @onChange={{this.setPaidTo}}
              data-test-expense-paid-to
            />
          </Field>
        {{/if}}
        <FilePicker
          @purpose="receipt"
          @look="required"
          @label={{this.receiptLabel}}
          @onUploaded={{this.uploaded}}
          data-test-receipt
        />
        {{#if this.receiptError}}
          <FormError data-test-receipt-error>{{this.receiptError}}</FormError>
        {{/if}}
      {{else}}
        <Field
          @label="Month"
          @errors={{get this.fieldErrors "month"}}
          data-test-field="month"
          as |id|
        >
          <Select
            id={{id}}
            @options={{this.months}}
            @value={{this.month}}
            @onChange={{this.setMonth}}
            data-test-expense-month
          />
        </Field>
        <Field
          @label="Due date (optional)"
          @errors={{get this.fieldErrors "due_on"}}
          data-test-field="due_on"
          as |id|
        >
          <DateInput
            id={{id}}
            @value={{this.dueOn}}
            @onInput={{this.setDueOn}}
            data-test-expense-due
          />
        </Field>
        <Field
          @label="Note (optional)"
          @errors={{get this.fieldErrors "note"}}
          data-test-field="note"
          as |id|
        >
          <TextInput
            id={{id}}
            placeholder="e.g. December salary"
            @value={{this.note}}
            @onInput={{this.setNote}}
            data-test-expense-note
          />
        </Field>
      {{/if}}
      {{#if this.refusal.message}}
        <FormError data-test-expense-error>{{this.refusal.message}}</FormError>
      {{/if}}
      <Button type="submit" data-test-save-expense>{{this.saveLabel}}</Button>
      <p class="text-xs text-muted" data-test-expense-who-confirms>
        {{this.whoConfirms}}
      </p>
    </form>
  </template>
}
