import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn, get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { Entry, PaymentMethod } from '../../services/entries';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import { todayIn } from '../../utils/dates';
import type { UploadedFile } from '../../utils/files';
import { heldBy, moneyInConfirmsText } from '../../utils/funds';
import { newId } from '../../utils/ids';
import { formatTaka } from '../../utils/money';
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
const REFUND_CONFIRMS =
  'A refund counts only after the member confirms they received it. Until ' +
  'then it shows as "Waiting for" them, and "Not received" sends it back to ' +
  'you.';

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
 * the holder who received it (Phase 4's B68). Refund pays a member back
 * from the home fund cash they hold instead; the member confirms it (B47).
 */
export default class RecordPaymentForm extends Component<RecordPaymentFormSignature> {
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  @tracked id = newId();
  @tracked typedMember: string | null = null;
  @tracked chosenHolder: string | null = null;
  @tracked typedDate: string | null = null;
  @tracked amount = '';
  @tracked category: (typeof CATEGORIES)[number]['value'] = 'general';
  @tracked method: PaymentMethod = 'bkash';
  @tracked transactionRef = '';
  @tracked receipt: UploadedFile | null = null;
  @tracked refusal: Refusal | null = null;

  readonly receiptLabel = RECEIPT_LABEL;
  readonly categories = CATEGORIES;
  readonly methods = PAYMENT_METHODS;

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  /** Money the home pays back, not a payment into the home fund (B47). */
  get isRefund(): boolean {
    return this.category === 'refund';
  }

  /** Whose payment it is: the members A to Z; I can't refund myself (B49). */
  get memberOptions(): SelectOption[] {
    return byName(this.args.members)
      .filter((each) => !this.isRefund || each.id !== this.myId)
      .map((each) => ({ value: each.id, label: each.name }));
  }

  /** The first member unless one of those offered is chosen. */
  get memberId(): string {
    const options = this.memberOptions;
    const typed = options.find((each) => each.value === this.typedMember);
    return (typed ?? options[0])?.value ?? '';
  }

  /** What I can refund: the home fund cash I hold, none locked (B47). */
  get refundFrom(): string {
    const mine = heldBy(this.args.fund, this.myId)?.can_spend ?? '0';
    return `Home fund cash you hold (${formatTaka(mine)})`;
  }

  get date(): string {
    return (
      this.typedDate ?? todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE)
    );
  }

  /**
   * Received by: "Me (Rabbi) · saved now", "Hijam Shusil · they confirm";
   * me unless chosen, as the design starts it, else the first holder.
   */
  get receivedBy(): SelectOption[] {
    return this.args.fund.holders.map((holder) => ({
      value: holder.id,
      label:
        holder.id === this.myId
          ? `Me (${firstName(holder.name)}) · saved now`
          : `${holder.name} · they confirm`,
    }));
  }

  get holderId(): string {
    const { fund } = this.args;
    const first = heldBy(fund, this.myId) ?? fund.holders[0];
    return this.chosenHolder ?? first?.id ?? '';
  }

  get whoConfirms(): string {
    if (this.isRefund) return REFUND_CONFIRMS;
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
    this.chosenHolder = id;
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
    const { category, holderId, receipt, transactionRef } = this;
    // Who received it and the receipt are needed before anything is sent.
    this.refusal =
      holderId && receipt
        ? null
        : checksRefusal({
            ...(holderId ? {} : { holder_id: [NO_HOLDER] }),
            ...(receipt ? {} : { receipt_id: [NO_RECEIPT] }),
          });
    if (!holderId || !receipt) return;
    const fields = {
      id: this.id,
      member_id: this.memberId,
      method: this.method,
      ...(transactionRef ? { transaction_ref: transactionRef } : {}),
      occurred_on: this.date,
      amount: this.amount,
      receipt_id: receipt.id,
    };
    let saved: Entry;
    try {
      saved =
        category === 'refund'
          ? await this.entries.refund(fields)
          : await this.entries.putMoneyIn({
              ...fields,
              fund_id: this.args.fund.id,
              holder_id: holderId,
              paid_for: category,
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
    this.chosenHolder = null;
    this.typedDate = null;
    this.amount = '';
    this.transactionRef = '';
    this.receipt = null;
  }

  <template>
    <form {{on "submit" this.submit}} data-test-record-payment-form>
      <Stack>
        <div class="grid grid-cols-[repeat(auto-fit,minmax(200px,1fr))] gap-3">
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
          {{#if this.isRefund}}
            <div class="flex flex-col gap-1.5">
              <span class="text-xs text-muted">Paid from</span>
              <span
                class="flex min-h-touch items-center text-sm"
                data-test-refund-from
              >{{this.refundFrom}}</span>
            </div>
          {{else}}
            <Field
              @label="Received by"
              @errors={{get this.fieldErrors "holder_id"}}
              data-test-field="holder_id"
              as |id|
            >
              <Select
                id={{id}}
                @options={{this.receivedBy}}
                @value={{this.holderId}}
                @onChange={{this.choose}}
                data-test-received-by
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
              @value={{this.amount}}
              @onInput={{this.setAmount}}
              data-test-payment-amount
            />
          </Field>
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
        </div>
        <fieldset
          class="flex min-w-0 flex-col gap-1.5"
          data-test-field="paid_for"
        >
          <legend class="pb-1.5 text-xs text-muted">Category</legend>
          <div class="flex flex-wrap gap-2">
            {{#each this.categories as |option|}}
              <label
                class={{choiceClasses (eq option.value this.category)}}
                data-test-category={{option.value}}
              >
                <input
                  type="radio"
                  class="sr-only"
                  name="category"
                  value={{option.value}}
                  checked={{eq option.value this.category}}
                  {{on "change" (fn this.setCategory option.value)}}
                />
                {{option.label}}
              </label>
            {{/each}}
          </div>
        </fieldset>
        <fieldset
          class="flex min-w-0 flex-col gap-1.5"
          data-test-field="method"
        >
          <legend class="pb-1.5 text-xs text-muted">Method</legend>
          <div class="flex flex-wrap gap-2">
            {{#each this.methods as |option|}}
              <label
                class={{choiceClasses (eq option.value this.method)}}
                data-test-method={{option.value}}
              >
                <input
                  type="radio"
                  class="sr-only"
                  name="method"
                  value={{option.value}}
                  checked={{eq option.value this.method}}
                  {{on "change" (fn this.setMethod option.value)}}
                />
                {{option.label}}
              </label>
            {{/each}}
          </div>
        </fieldset>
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
        <Button type="submit" class="self-start" data-test-save-payment>Save
          payment</Button>
        <p
          class="text-[13px] text-muted"
          data-test-payment-who-confirms
        >{{this.whoConfirms}}</p>
      </Stack>
    </form>
  </template>
}
