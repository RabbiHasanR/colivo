import Component from '@glimmer/component';
import type Owner from '@ember/owner';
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
import { NEW_RECEIPT_LABEL, SEND_AGAIN, sendsAgain } from '../../utils/entries';
import type { UploadedFile } from '../../utils/files';
import { holderRoleText, moneyInConfirmsText } from '../../utils/funds';
import { newId } from '../../utils/ids';
import { amountToType } from '../../utils/money';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import { firstName } from '../../utils/names';
import { PAYMENT_METHODS } from '../../utils/payments';
import { checksRefusal, entryRefusal, type Refusal } from '../../utils/refusal';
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
const NO_HOLDER = 'Choose who got the money.';

/** A holder's chip, as the design writes it: "Rabbi · manager". */
const holderLabel = (holder: { name: string; role: string }): string =>
  `${firstName(holder.name)} · ${holderRoleText(holder.role).toLowerCase()}`;

interface PaymentFormSignature {
  Args: {
    /** The fund it goes into: its holders are who can get the money. */
    fund: Fund;
    /** What money paid into the home fund is for; none for the grocery fund. */
    paidFor?: PaidFor;
    /** A waiting payment to edit, its purpose kept (B8). */
    entry?: Entry;
    /** The current time; tests fix it. */
    now?: Date;
    /** Told the payment as saved. */
    onSaved?: (entry: Entry) => void;
  };
}

/**
 * A payment into a fund on I paid (colivo-design/web/WebIPaid.html): the
 * day, the amount, how it was paid and its transaction ID, the holder who
 * got it and a receipt (B1). It waits for that holder, or is saved right
 * away when that is me. Each new payment gets its own id, kept until it is
 * saved. Given an entry, it edits that waiting payment instead (B8).
 */
export default class PaymentForm extends Component<PaymentFormSignature> {
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  @tracked id = newId();
  @tracked typedDate: string | null = null;
  @tracked amount = '';
  /** bKash first, as the design's Method shows it. */
  @tracked method: PaymentMethod = 'bkash';
  @tracked transactionRef = '';
  @tracked holderId: string | null = null;
  @tracked receipt: UploadedFile | null = null;
  @tracked refusal: Refusal | null = null;
  /** Why an edit was made, for its history row (B8). */
  @tracked reason = '';

  readonly methods: SelectOption[] = PAYMENT_METHODS.map((each) => ({
    ...each,
  }));
  readonly holderLabel = holderLabel;

  /** An edit starts from the payment as it is (B8). */
  constructor(owner: Owner, args: PaymentFormSignature['Args']) {
    super(owner, args);
    const { entry } = args;
    if (!entry) return;
    this.typedDate = entry.occurred_on;
    this.amount = amountToType(entry.amount);
    this.method = entry.method ?? 'bkash';
    this.transactionRef = entry.transaction_ref ?? '';
    this.holderId = entry.holder?.id ?? null;
    this.receipt =
      entry.receipt_id && !sendsAgain(entry)
        ? { id: entry.receipt_id, name: 'Current receipt' }
        : null;
  }

  /** A rejected payment fixed and sent again, with a new receipt (B28). */
  get again(): boolean {
    return sendsAgain(this.args.entry);
  }

  get receiptLabel(): string {
    return this.again ? NEW_RECEIPT_LABEL : RECEIPT_LABEL;
  }

  get editLabel(): string {
    return this.again ? SEND_AGAIN : 'Save changes';
  }

  /** Sent again, it waits for its new receipt (B29). */
  get waitsForReceipt(): boolean {
    return this.again && !this.receipt;
  }

  get date(): string {
    return (
      this.typedDate ?? todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE)
    );
  }

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  get whoConfirms(): string {
    const me = this.session.me?.membership;
    const holder = this.args.fund.holders.find(
      (each) => each.id === this.holderId,
    );
    return moneyInConfirmsText(me, holder, this.myId);
  }

  /** Saved right away when I got it; else it waits for the holder. */
  get saveLabel(): string {
    return this.holderId === this.myId ? 'Save' : 'Send for confirmation';
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  @action setDate(value: string): void {
    this.typedDate = value;
  }

  @action setAmount(value: string): void {
    this.amount = value;
  }

  @action setMethod(value: string): void {
    const chosen = PAYMENT_METHODS.find((each) => each.value === value);
    if (chosen) this.method = chosen.value;
  }

  @action setTransactionRef(value: string): void {
    this.transactionRef = value;
  }

  @action setReason(value: string): void {
    this.reason = value;
  }

  @action choose(id: string): void {
    this.holderId = id;
  }

  @action uploaded(file: UploadedFile): void {
    this.receipt = file;
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const { holderId, receipt, method, transactionRef } = this;
    // Who got it and the receipt are needed before anything is sent.
    this.refusal =
      holderId && receipt
        ? null
        : checksRefusal({
            ...(holderId ? {} : { holder_id: [NO_HOLDER] }),
            ...(receipt ? {} : { receipt_id: [NO_RECEIPT] }),
          });
    if (!holderId || !receipt) return;
    const fields = {
      occurred_on: this.date,
      amount: this.amount,
      receipt_id: receipt.id,
      method,
      ...(transactionRef ? { transaction_ref: transactionRef } : {}),
      holder_id: holderId,
    };
    const { entry } = this.args;
    let saved: Entry;
    try {
      if (entry) {
        saved = await this.entries.edit(entry.id, {
          kind: 'fund_in',
          ...fields,
          paid_for: entry.paid_for,
          reason: this.reason || null,
        });
      } else {
        saved = await this.entries.putMoneyIn({
          id: this.id,
          fund_id: this.args.fund.id,
          ...(this.args.paidFor ? { paid_for: this.args.paidFor } : {}),
          ...fields,
        });
      }
    } catch (error) {
      // Not saved: the same id goes with the next try (NFR-08).
      this.refusal = entryRefusal(error, 'fund_in');
      if (!this.refusal) throw error;
      return;
    }
    this.args.onSaved?.(saved);
    this.startAgain();
  }

  /** Saved: the form is empty again, for the next payment, with a new id. */
  private startAgain(): void {
    this.id = newId();
    this.typedDate = null;
    this.amount = '';
    this.method = 'bkash';
    this.transactionRef = '';
    this.holderId = null;
    this.receipt = null;
  }

  <template>
    <form {{on "submit" this.submit}} data-test-payment-form>
      <Stack>
        <div class="grid grid-cols-[repeat(auto-fit,minmax(150px,1fr))] gap-3">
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
            @label="Transaction ID"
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
          data-test-field="holder_id"
        >
          <legend class="pb-1.5 text-xs text-muted">Who got the money?</legend>
          <div class="flex flex-wrap gap-2">
            {{#each @fund.holders as |holder|}}
              <label
                class={{choiceClasses (eq holder.id this.holderId)}}
                data-test-who-got-it={{holder.id}}
              >
                <input
                  type="radio"
                  class="sr-only"
                  name="holder"
                  value={{holder.id}}
                  checked={{eq holder.id this.holderId}}
                  {{on "change" (fn this.choose holder.id)}}
                />
                {{this.holderLabel holder}}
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
        {{#if @entry}}
          <Field
            @label="Why (optional)"
            @errors={{get this.fieldErrors "reason"}}
            data-test-field="reason"
            as |id|
          >
            <TextInput
              id={{id}}
              placeholder="e.g. typo"
              @value={{this.reason}}
              @onInput={{this.setReason}}
              data-test-payment-reason
            />
          </Field>
          <Button
            type="submit"
            class="self-start"
            disabled={{this.waitsForReceipt}}
            data-test-save-payment
          >{{this.editLabel}}</Button>
        {{else}}
          <p
            class="rounded-field bg-tag-rent px-3.5 py-3 text-sm/normal text-tag-rent-ink"
            data-test-payment-who-confirms
          >{{this.whoConfirms}}</p>
          <Button
            type="submit"
            class="self-start"
            data-test-save-payment
          >{{this.saveLabel}}</Button>
        {{/if}}
      </Stack>
    </form>
  </template>
}
