import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn, get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { Entry, PaidFor, PaymentMethod } from '../../services/entries';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import { todayIn } from '../../utils/dates';
import type { UploadedFile } from '../../utils/files';
import { moneyInConfirmsText } from '../../utils/funds';
import { newId } from '../../utils/ids';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import { byName, firstName } from '../../utils/names';
import { CATEGORIES, PAYMENT_METHODS } from '../../utils/payments';
import { checksRefusal, refusalFrom, type Refusal } from '../../utils/refusal';
import { eq } from '../../utils/template';
import FilePicker from '../files/file-picker';
import Button from '../ui/button';
import { choiceClasses } from '../ui/choice-classes';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Select, { type SelectOption } from '../ui/select';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';

const RECEIPT_LABEL = '+ Receipt, screenshot or photo (required)';
const NO_RECEIPT = 'Add a receipt, screenshot or photo.';
const NO_HOLDER = 'Choose who received it.';

interface RecordPaymentFormSignature {
  Args: {
    /** The home fund: its holders are who can receive the money. */
    fund: Fund;
    /** The home's current members: whose payment it is. */
    members: Array<{ id: string; name: string }>;
    /** The current time; tests fix it. */
    now?: Date;
    /** Told the payment as saved. */
    onSaved?: (entry: Entry) => void;
  };
}

/**
 * Record a payment's form (colivo-design/web/WebPayments.html): the owner
 * or a manager records money a member paid into the home fund (B6). Saved
 * right away when they received it; else the member confirms first, then
 * the holder who received it (Phase 4's B68).
 */
export default class RecordPaymentForm extends Component<RecordPaymentFormSignature> {
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  @tracked id = newId();
  @tracked typedMember: string | null = null;
  @tracked holderId: string | null = null;
  @tracked typedDate: string | null = null;
  @tracked amount = '';
  @tracked category: PaidFor = 'general';
  @tracked method: PaymentMethod = 'bkash';
  @tracked transactionRef = '';
  @tracked receipt: UploadedFile | null = null;
  @tracked refusal: Refusal | null = null;

  readonly receiptLabel = RECEIPT_LABEL;
  readonly categories: SelectOption[] = CATEGORIES.map((each) => ({
    ...each,
  }));
  readonly methods: SelectOption[] = PAYMENT_METHODS.map((each) => ({
    ...each,
  }));

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  /** Whose payment it is: the members A to Z, the first unless chosen. */
  get memberOptions(): SelectOption[] {
    return byName(this.args.members).map((each) => ({
      value: each.id,
      label: each.name,
    }));
  }

  get memberId(): string {
    return this.typedMember ?? this.memberOptions[0]?.value ?? '';
  }

  get date(): string {
    return (
      this.typedDate ?? todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE)
    );
  }

  /** Received by: "Me (Rabbi) · saved now", "Hijam Shusil · they confirm". */
  receivedByLabel = (holder: { id: string; name: string }): string =>
    holder.id === this.myId
      ? `Me (${firstName(holder.name)}) · saved now`
      : `${holder.name} · they confirm`;

  get whoConfirms(): string {
    const member = this.args.members.find((each) => each.id === this.memberId);
    const holder = this.args.fund.holders.find(
      (each) => each.id === this.holderId,
    );
    return moneyInConfirmsText(member, holder, this.myId);
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  @action setMember(value: string): void {
    this.typedMember = value;
  }

  @action choose(id: string): void {
    this.holderId = id;
  }

  @action setDate(value: string): void {
    this.typedDate = value;
  }

  @action setAmount(value: string): void {
    this.amount = value;
  }

  @action setCategory(value: string): void {
    const chosen = CATEGORIES.find((each) => each.value === value);
    if (chosen) this.category = chosen.value;
  }

  @action setMethod(value: string): void {
    const chosen = PAYMENT_METHODS.find((each) => each.value === value);
    if (chosen) this.method = chosen.value;
  }

  @action setTransactionRef(value: string): void {
    this.transactionRef = value;
  }

  @action uploaded(file: UploadedFile): void {
    this.receipt = file;
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const { holderId, receipt, transactionRef } = this;
    // Who received it and the receipt are needed before anything is sent.
    this.refusal =
      holderId && receipt
        ? null
        : checksRefusal({
            ...(holderId ? {} : { holder_id: [NO_HOLDER] }),
            ...(receipt ? {} : { receipt_id: [NO_RECEIPT] }),
          });
    if (!holderId || !receipt) return;
    let saved: Entry;
    try {
      saved = await this.entries.putMoneyIn({
        id: this.id,
        fund_id: this.args.fund.id,
        member_id: this.memberId,
        holder_id: holderId,
        paid_for: this.category,
        method: this.method,
        ...(transactionRef ? { transaction_ref: transactionRef } : {}),
        occurred_on: this.date,
        amount: this.amount,
        receipt_id: receipt.id,
      });
    } catch (error) {
      // Not saved: the same id goes with the next try (NFR-08).
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onSaved?.(saved);
    this.startAgain();
  }

  /** Saved: the form is empty again, for the next payment, with a new id. */
  private startAgain(): void {
    this.id = newId();
    this.holderId = null;
    this.typedDate = null;
    this.amount = '';
    this.transactionRef = '';
    this.receipt = null;
  }

  <template>
    <form {{on "submit" this.submit}} data-test-record-payment-form>
      <Stack>
        <Field
          @label="Member"
          @errors={{get this.fieldErrors "member_id"}}
          data-test-field="member_id"
          as |id|
        >
          <Select
            id={{id}}
            @options={{this.memberOptions}}
            @value={{this.memberId}}
            @onChange={{this.setMember}}
            data-test-payment-member
          />
        </Field>
        <fieldset
          class="flex min-w-0 flex-col gap-1.5"
          data-test-field="holder_id"
        >
          <legend class="pb-1.5 text-xs text-muted">Received by</legend>
          <div class="flex flex-wrap gap-2">
            {{#each @fund.holders as |holder|}}
              <label
                class={{choiceClasses (eq holder.id this.holderId)}}
                data-test-received-by={{holder.id}}
              >
                <input
                  type="radio"
                  class="sr-only"
                  name="received-by"
                  value={{holder.id}}
                  checked={{eq holder.id this.holderId}}
                  {{on "change" (fn this.choose holder.id)}}
                />
                {{this.receivedByLabel holder}}
              </label>
            {{/each}}
          </div>
          {{#each (get this.fieldErrors "holder_id") as |error|}}
            <p
              class="text-sm leading-snug text-owes-ink"
              data-test-field-error
            >{{error}}</p>
          {{/each}}
        </fieldset>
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
            data-test-payment-date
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
            data-test-payment-amount
          />
        </Field>
        <Field
          @label="Category"
          @errors={{get this.fieldErrors "paid_for"}}
          data-test-field="paid_for"
          as |id|
        >
          <Select
            id={{id}}
            @options={{this.categories}}
            @value={{this.category}}
            @onChange={{this.setCategory}}
            data-test-payment-category
          />
        </Field>
        <Field
          @label="Method"
          @errors={{get this.fieldErrors "method"}}
          data-test-field="method"
          as |id|
        >
          <Select
            id={{id}}
            @options={{this.methods}}
            @value={{this.method}}
            @onChange={{this.setMethod}}
            data-test-payment-method
          />
        </Field>
        <Field
          @label="Transaction ID (optional)"
          @errors={{get this.fieldErrors "transaction_ref"}}
          data-test-field="transaction_ref"
          as |id|
        >
          <TextInput
            id={{id}}
            @value={{this.transactionRef}}
            @onInput={{this.setTransactionRef}}
            data-test-payment-ref
          />
        </Field>
        <FilePicker
          @purpose="receipt"
          @look="required"
          @label={{if this.receipt this.receipt.name this.receiptLabel}}
          @onUploaded={{this.uploaded}}
          data-test-payment-receipt
        />
        {{#each (get this.fieldErrors "receipt_id") as |error|}}
          <FormError>{{error}}</FormError>
        {{/each}}
        {{#if this.refusal.message}}
          <FormError
            data-test-payment-error
          >{{this.refusal.message}}</FormError>
        {{/if}}
        <Button type="submit" data-test-save-payment>Save payment</Button>
        <p
          class="text-[13px] text-muted"
          data-test-payment-who-confirms
        >{{this.whoConfirms}}</p>
      </Stack>
    </form>
  </template>
}
