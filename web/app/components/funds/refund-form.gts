import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { fn, get } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { Entry, PaymentMethod } from '../../services/entries';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import { todayIn } from '../../utils/dates';
import type { UploadedFile } from '../../utils/files';
import { fundName, fundWords, heldBy, isNone } from '../../utils/funds';
import { newId } from '../../utils/ids';
import { formatTaka } from '../../utils/money';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import { byName } from '../../utils/names';
import { PAYMENT_METHODS } from '../../utils/payments';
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
const NO_ONE = 'Choose who gets the money.';

interface RefundFormSignature {
  Args: {
    /** The home's funds, in the order they are listed. */
    funds: Fund[];
    /** The home's current members, who can be refunded. */
    members: Array<{ id: string; name: string }>;
    /** The current time; tests fix it. */
    now?: Date;
    onSaved?: (saved: Entry) => void;
  };
}

/**
 * Move money → Refund a member (Phase 5, B71): the owner or a manager pays
 * a member back from the cash they hold of any fund (B124); the member
 * confirms it. It keeps its id until it is saved, so a retry refunds once.
 */
export default class RefundForm extends Component<RefundFormSignature> {
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  readonly id = newId();
  @tracked fundId = '';
  @tracked memberId = '';
  @tracked amount = '';
  @tracked typedDate: string | null = null;
  @tracked method: PaymentMethod = 'bkash';
  @tracked transactionRef = '';
  @tracked receipt: UploadedFile | null = null;
  @tracked refusal: Refusal | null = null;

  readonly methods: SelectOption[] = [...PAYMENT_METHODS];
  readonly receiptLabel = RECEIPT_LABEL;

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  /** The funds I hold cash of, with what a handover locks left out. */
  get choices(): Array<{ fund: Fund; label: string }> {
    return this.args.funds.flatMap((fund) => {
      const mine = heldBy(fund, this.myId)?.can_spend ?? '0';
      if (isNone(mine)) return [];
      const label = `${fundName(fund.kind)} · you hold ${formatTaka(mine)}`;
      return [{ fund, label }];
    });
  }

  /** The fund it comes from: the one chosen, or the first. */
  get fund(): Fund | undefined {
    const funds = this.choices.map((choice) => choice.fund);
    return funds.find(({ id }) => id === this.fundId) ?? funds[0];
  }

  /** Who can get it: everyone but me (B49), A to Z. */
  get people(): SelectOption[] {
    const others = this.args.members.filter(({ id }) => id !== this.myId);
    return [
      { value: '', label: 'Choose who gets it' },
      ...byName(others).map(({ id, name }) => ({ value: id, label: name })),
    ];
  }

  /** Cash has no transaction ID (B65). */
  get asksTransactionRef(): boolean {
    return this.method !== 'cash';
  }

  get date(): string {
    return (
      this.typedDate ?? todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE)
    );
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  @action setFund(id: string): void {
    this.fundId = id;
  }

  @action setMember(value: string): void {
    this.memberId = value;
  }

  @action setAmount(value: string): void {
    this.amount = value;
  }

  @action setDate(value: string): void {
    this.typedDate = value;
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
    const { fund, memberId, receipt, transactionRef } = this;
    this.refusal = checksRefusal({
      ...(memberId ? {} : { member_id: [NO_ONE] }),
      ...(receipt ? {} : { receipt_id: [NO_RECEIPT] }),
    });
    if (this.refusal || !receipt || !fund) return;
    try {
      const saved = await this.entries.refund({
        id: this.id,
        fund_id: fund.id,
        member_id: memberId,
        occurred_on: this.date,
        amount: this.amount,
        method: this.method,
        ...(this.asksTransactionRef && transactionRef
          ? { transaction_ref: transactionRef }
          : {}),
        receipt_id: receipt.id,
      });
      this.args.onSaved?.(saved);
    } catch (error) {
      // Not saved: the form keeps what was typed, and the same id goes with
      // the next try (NFR-08).
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
    }
  }

  <template>
    {{#if this.fund}}
      <form {{on "submit" this.submit}} data-test-refund-form>
        <Stack>
          <fieldset class="flex min-w-0 flex-col">
            <legend class="pb-1.5 text-xs text-muted">Which fund?</legend>
            <div class="flex flex-wrap gap-1.5">
              {{#each this.choices as |choice|}}
                <label
                  class={{choiceClasses (eq choice.fund.id this.fund.id)}}
                  data-test-refund-fund={{choice.fund.kind}}
                >
                  <input
                    type="radio"
                    class="sr-only"
                    name="refund-fund"
                    value={{choice.fund.id}}
                    checked={{eq choice.fund.id this.fund.id}}
                    {{on "change" (fn this.setFund choice.fund.id)}}
                  />
                  {{choice.label}}
                </label>
              {{/each}}
            </div>
          </fieldset>
          <Field
            @label="Who gets the money?"
            @errors={{get this.fieldErrors "member_id"}}
            data-test-field="member_id"
            as |id|
          >
            <Select
              id={{id}}
              @options={{this.people}}
              @value={{this.memberId}}
              @onChange={{this.setMember}}
              data-test-refund-to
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
                data-test-refund-amount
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
                data-test-refund-date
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
                @value={{this.method}}
                @onChange={{this.setMethod}}
                data-test-refund-method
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
                  data-test-refund-ref
                />
              </Field>
            {{/if}}
          </div>
          <FilePicker
            @purpose="receipt"
            @look="required"
            @label={{if this.receipt this.receipt.name this.receiptLabel}}
            @onUploaded={{this.uploaded}}
            data-test-refund-receipt
          />
          {{#each (get this.fieldErrors "receipt_id") as |error|}}
            <FormError>{{error}}</FormError>
          {{/each}}
          {{#if this.refusal.message}}
            <FormError
              data-test-refund-error
            >{{this.refusal.message}}</FormError>
          {{/if}}
          <Button type="submit" data-test-save-refund>Refund</Button>
          <p class="text-xs text-muted" data-test-refund-hint>Not an expense: it
            gives a member back money they paid in. It lowers the
            {{fundWords this.fund.kind}}
            once they confirm they got it.</p>
        </Stack>
      </form>
    {{else}}
      <p class="text-sm text-muted" data-test-no-cash-to-refund>You hold no cash
        to refund from.</p>
    {{/if}}
  </template>
}
