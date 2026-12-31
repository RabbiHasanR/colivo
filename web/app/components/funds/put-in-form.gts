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
import {
  corrects,
  keepsSource,
  NEW_RECEIPT_LABEL,
  payerOptions,
  reasonCheck,
  reasonLabelText,
  saveChangeText,
  sendsAgain,
} from '../../utils/entries';
import type { UploadedFile } from '../../utils/files';
import {
  fundNamed,
  holderChoice,
  moneyInConfirmsText,
  NEW_FUND,
  newFundHolders,
  NO_FUND_NAME,
} from '../../utils/funds';
import { newId } from '../../utils/ids';
import { amountToType } from '../../utils/money';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import { PAYMENT_METHODS, PURPOSES } from '../../utils/payments';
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
import NewFundField from './new-fund-field';

const RECEIPT_LABEL = '+ Receipt, screenshot or photo (required)';
const NO_RECEIPT = 'Add a receipt, screenshot or photo.';
const NO_HOLDER = 'Choose who got the money.';
const NO_WORDS = 'Say what it is for.';

/** What it is for, in the payer's own words: a general payment (B66). */
const OTHER = 'other';

interface PutInFormSignature {
  Args: {
    /** The home's funds, to choose where it goes. */
    funds: Fund[];
    /** The fund it starts on, "home" from Home's links; none is the first. */
    fund?: string | null;
    /** Whose money it can be; none when I put in only my own (B65). */
    members?: Array<{ id: string; name: string }>;
    /** A payment to edit, its purpose kept (B8), or to correct (B39). */
    entry?: Entry;
    /** The current time; tests fix it. */
    now?: Date;
    /** Told the payment as saved. */
    onSaved?: (entry: Entry) => void;
  };
}

/**
 * Move money → Put money in (Phase 5, B65): which fund, or a new one (B127),
 * what it is for, whose money and who got it, how it was paid, and a receipt.
 * It waits for whoever has to confirm it, or is saved right away when I got
 * it. Each new payment gets its own id, kept until it is saved. Given an
 * entry, it edits that waiting payment instead (B8), or corrects a confirmed
 * one (B39).
 */
export default class PutInForm extends Component<PutInFormSignature> {
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  @tracked id = newId();
  @tracked typedDate: string | null = null;
  @tracked amount = '';
  /** bKash first, as the design's Method shows it. */
  @tracked method: PaymentMethod | null = 'bkash';
  @tracked typedFund: string | null = null;
  /** What + New fund is called (B127). */
  @tracked newFundName = '';
  /** What money for the home fund is for. */
  @tracked purpose: PaidFor | typeof OTHER = 'rent';
  /** What it is for in my own words, for Something else (B66). */
  @tracked words = '';
  @tracked typedGiver: string | null = null;
  @tracked transactionRef = '';
  @tracked holderId = '';
  @tracked receipt: UploadedFile | null = null;
  @tracked refusal: Refusal | null = null;
  /** Why an edit was made, for its history row (B8). */
  @tracked reason = '';

  readonly purposes = [
    ...PURPOSES,
    { value: OTHER, label: 'Something else' } as const,
  ];

  /** An edit starts from the payment as it is (B8). */
  constructor(owner: Owner, args: PutInFormSignature['Args']) {
    super(owner, args);
    const { entry } = args;
    if (!entry) return;
    this.typedDate = entry.occurred_on;
    this.amount = amountToType(entry.amount);
    this.method = entry.method;
    if (entry.paid_for) this.purpose = entry.paid_for;
    if (entry.paid_for === 'general' && entry.note) {
      this.purpose = OTHER;
      this.words = entry.note;
    }
    this.transactionRef = entry.transaction_ref ?? '';
    this.holderId = entry.holder?.id ?? '';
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
    return saveChangeText(this.args.entry, this.session.isOwnerOrManager);
  }

  /** The ways to pay; an entry that doesn't say how may stay so. */
  get methods(): SelectOption[] {
    const { entry } = this.args;
    const notSaid =
      entry && !entry.method ? [{ value: '', label: 'Not said' }] : [];
    return [...notSaid, ...PAYMENT_METHODS];
  }

  /** The home's funds, then + New fund for the owner and managers (B129). */
  get fundChoices(): SelectOption[] {
    const funds = this.args.funds.map(({ id, name }) => ({
      value: id,
      label: name,
    }));
    return this.session.isOwnerOrManager ? [...funds, NEW_FUND] : funds;
  }

  get makesFund(): boolean {
    return this.typedFund === NEW_FUND.value;
  }

  get fundChosen(): string {
    return this.makesFund ? NEW_FUND.value : (this.fund?.id ?? '');
  }

  /** The fund it goes into: an entry keeps its own; none while it is new. */
  get fund(): Fund | undefined {
    if (this.makesFund) return undefined;
    const { entry, fund, funds } = this.args;
    const asked = entry?.fund?.id ?? this.typedFund ?? fund ?? '';
    return fundNamed(funds, asked) ?? funds[0];
  }

  /** Only money for the home fund says what it is for. */
  get paidFor(): PaidFor | null {
    if (this.fund?.kind !== 'home') return null;
    return this.purpose === OTHER ? 'general' : this.purpose;
  }

  /** Something else says what, in the payer's own words (B66). */
  get asksWords(): boolean {
    return this.paidFor !== null && this.purpose === OTHER;
  }

  /** An edit keeps what it was for (B8); a correction may change it (B42). */
  get choosesPurpose(): boolean {
    const { entry } = this.args;
    return this.paidFor !== null && (!entry || corrects(entry));
  }

  /** Whose money it can be: mine first, then the others A to Z. */
  get givers(): SelectOption[] {
    const [mine, ...others] = payerOptions(this.args.members ?? [], this.myId);
    return mine ? [{ ...mine, label: 'Mine' }, ...others] : [];
  }

  /** Whose money: mine unless chosen. */
  get giver(): string {
    return this.typedGiver ?? this.myId;
  }

  /** Who holds the fund, or can hold the new one. */
  get fundHolders(): Fund['holders'] {
    return this.fund?.holders ?? newFundHolders(this.args.funds);
  }

  /** Who can have got it; a member's correction keeps who did (B41). */
  get holders(): SelectOption[] {
    const { entry } = this.args;
    const holders = this.fundHolders.map((each) =>
      holderChoice(each, this.myId),
    );
    return keepsSource(entry, this.session.isOwnerOrManager)
      ? holders.filter(({ value }) => value === entry?.holder?.id)
      : [{ value: '', label: 'Choose who got it' }, ...holders];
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
    const giver = this.args.members?.find((each) => each.id === this.giver);
    const holder = this.fundHolders.find((each) => each.id === this.holderId);
    return moneyInConfirmsText(giver, holder, this.myId);
  }

  /** Cash has no transaction ID (B65). */
  get asksTransactionRef(): boolean {
    return this.method !== 'cash';
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  get newFundErrors(): string[] | undefined {
    return this.fieldErrors['new_fund.name'];
  }

  @action setDate(value: string): void {
    this.typedDate = value;
  }

  @action setAmount(value: string): void {
    this.amount = value;
  }

  @action setMethod(value: string): void {
    const chosen = PAYMENT_METHODS.find((each) => each.value === value);
    this.method = chosen?.value ?? null;
  }

  /** Another fund has other holders. */
  @action setFund(id: string): void {
    this.typedFund = id;
    this.holderId = '';
  }

  @action setNewFundName(name: string): void {
    this.newFundName = name;
  }

  @action setPurpose(purpose: PaidFor | typeof OTHER): void {
    this.purpose = purpose;
  }

  @action setWords(value: string): void {
    this.words = value;
  }

  @action setGiver(value: string): void {
    this.typedGiver = value;
  }

  @action setTransactionRef(value: string): void {
    this.transactionRef = value;
  }

  @action setReason(value: string): void {
    this.reason = value;
  }

  @action setHolder(id: string): void {
    this.holderId = id;
  }

  @action uploaded(file: UploadedFile): void {
    this.receipt = file;
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const { fund, holderId, receipt, method, transactionRef } = this;
    const newFundName = this.newFundName.trim();
    // A new fund's name, what it is for, who got it and the receipt are
    // needed before anything is sent.
    this.refusal = checksRefusal({
      ...(this.makesFund && !newFundName
        ? { 'new_fund.name': [NO_FUND_NAME] }
        : {}),
      ...(this.asksWords && !this.words.trim() ? { note: [NO_WORDS] } : {}),
      ...(holderId ? {} : { holder_id: [NO_HOLDER] }),
      ...(receipt ? {} : { receipt_id: [NO_RECEIPT] }),
      ...reasonCheck(this.args.entry, this.reason),
    });
    if (this.refusal || !receipt) return;
    const fields = {
      occurred_on: this.date,
      amount: this.amount,
      receipt_id: receipt.id,
      method,
      ...(this.asksTransactionRef && transactionRef
        ? { transaction_ref: transactionRef }
        : {}),
      holder_id: holderId,
      ...(this.paidFor ? { paid_for: this.paidFor } : {}),
      ...(this.asksWords ? { note: this.words } : {}),
    };
    const { entry } = this.args;
    let saved: Entry;
    try {
      if (entry && corrects(entry)) {
        saved = await this.entries.correct(entry.id, {
          kind: 'fund_in',
          id: this.id,
          ...fields,
          reason: this.reason,
        });
      } else if (entry) {
        saved = await this.entries.edit(entry.id, {
          kind: 'fund_in',
          ...fields,
          reason: this.reason || null,
        });
      } else {
        saved = await this.entries.putMoneyIn({
          id: this.id,
          ...(fund
            ? { fund_id: fund.id }
            : { new_fund: { name: newFundName } }),
          // None means mine.
          ...(this.giver !== this.myId ? { member_id: this.giver } : {}),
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
  }

  <template>
    <form {{on "submit" this.submit}} data-test-payment-form>
      <Stack>
        {{#unless @entry}}
          <fieldset class="flex min-w-0 flex-col">
            <legend class="pb-1.5 text-xs text-muted">Which fund?</legend>
            <div class="flex flex-wrap gap-1.5">
              {{#each this.fundChoices key="value" as |choice|}}
                <label
                  class={{choiceClasses (eq choice.value this.fundChosen)}}
                  data-test-put-in-fund={{choice.value}}
                >
                  <input
                    type="radio"
                    class="sr-only"
                    name="put-in-fund"
                    value={{choice.value}}
                    checked={{eq choice.value this.fundChosen}}
                    {{on "change" (fn this.setFund choice.value)}}
                  />
                  {{choice.label}}
                </label>
              {{/each}}
            </div>
          </fieldset>
          {{#if this.makesFund}}
            <NewFundField
              @name={{this.newFundName}}
              @errors={{this.newFundErrors}}
              @onInput={{this.setNewFundName}}
            />
          {{/if}}
        {{/unless}}
        {{#if this.choosesPurpose}}
          <fieldset class="flex min-w-0 flex-col" data-test-field="paid_for">
            <legend class="pb-1.5 text-xs text-muted">What is it for?</legend>
            <div class="flex flex-wrap gap-1.5">
              {{#each this.purposes as |choice|}}
                <label
                  class={{choiceClasses (eq choice.value this.purpose)}}
                  data-test-payment-purpose={{choice.value}}
                >
                  <input
                    type="radio"
                    class="sr-only"
                    name="put-in-purpose"
                    value={{choice.value}}
                    checked={{eq choice.value this.purpose}}
                    {{on "change" (fn this.setPurpose choice.value)}}
                  />
                  {{choice.label}}
                </label>
              {{/each}}
            </div>
            {{#each (get this.fieldErrors "paid_for") as |error|}}
              <FormError class="pt-1.5">{{error}}</FormError>
            {{/each}}
          </fieldset>
        {{/if}}
        {{#if this.asksWords}}
          <Field
            @label="Say what it is for"
            @errors={{get this.fieldErrors "note"}}
            data-test-field="note"
            as |id|
          >
            <TextInput
              id={{id}}
              placeholder="e.g. new sofa"
              maxlength="200"
              @value={{this.words}}
              @onInput={{this.setWords}}
              data-test-payment-words
            />
          </Field>
        {{/if}}
        {{#if this.givers.length}}
          <Field
            @label="Whose money is it?"
            @errors={{get this.fieldErrors "member_id"}}
            data-test-field="member_id"
            as |id|
          >
            <Select
              id={{id}}
              @options={{this.givers}}
              @value={{this.giver}}
              @onChange={{this.setGiver}}
              data-test-whose-money
            />
          </Field>
        {{/if}}
        <Field
          @label="Who got the money?"
          @errors={{get this.fieldErrors "holder_id"}}
          data-test-field="holder_id"
          as |id|
        >
          <Select
            id={{id}}
            @options={{this.holders}}
            @value={{this.holderId}}
            @onChange={{this.setHolder}}
            data-test-who-got-it
          />
        </Field>
        <div
          class="grid grid-cols-[repeat(auto-fit,minmax(150px,1fr))] items-start gap-3"
        >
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
          <Field
            @label="How was it paid?"
            @errors={{get this.fieldErrors "method"}}
            data-test-field="method"
            as |id|
          >
            <Select
              id={{id}}
              @options={{this.methods}}
              @value={{if this.method this.method ""}}
              @onChange={{this.setMethod}}
              data-test-payment-method
            />
          </Field>
          {{#if this.asksTransactionRef}}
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
          {{/if}}
        </div>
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
            @label={{reasonLabelText @entry}}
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
            disabled={{this.waitsForReceipt}}
            data-test-save-payment
          >{{this.editLabel}}</Button>
        {{else}}
          <Button type="submit" data-test-save-payment>Save</Button>
          <p class="text-xs text-muted" data-test-payment-who-confirms>
            {{this.whoConfirms}}
          </p>
        {{/if}}
      </Stack>
    </form>
  </template>
}
