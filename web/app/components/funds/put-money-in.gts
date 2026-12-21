import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn, get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import { todayIn } from '../../utils/dates';
import type { UploadedFile } from '../../utils/files';
import { moneyInConfirmsText } from '../../utils/funds';
import { newId } from '../../utils/ids';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import { byName } from '../../utils/names';
import { checksRefusal, refusalFrom, type Refusal } from '../../utils/refusal';
import { eq } from '../../utils/template';
import FilePicker from '../files/file-picker';
import Button from '../ui/button';
import { choiceClasses } from '../ui/choice-classes';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormDialog from '../ui/form-dialog';
import FormError from '../ui/form-error';
import Select, { type SelectOption } from '../ui/select';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';

const RECEIPT_LABEL = '+ Receipt, screenshot or photo (required)';
const NO_RECEIPT = 'Add a receipt, screenshot or photo.';
const NO_HOLDER = 'Choose who got the money.';

interface PutMoneyInSignature {
  Args: {
    /** The grocery fund: who holds it, to choose who got the money. */
    fund: Fund;
    /** The home's current members, for Whose money (B54). */
    members?: Array<{ id: string; name: string }>;
    onClose: () => void;
    /** The current time; tests fix it. */
    now?: Date;
  };
}

/**
 * Put money in the grocery fund: the day, the amount, whose money it is
 * (B54), the holder who got it and a receipt (B16). It waits for the member
 * when it isn't my money (B68), then for that holder, or is saved right away
 * when that is me. Each new entry gets its
 * own id, kept until it is saved.
 */
export default class PutMoneyIn extends Component<PutMoneyInSignature> {
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  @tracked id = newId();
  @tracked typedDate: string | null = null;
  @tracked amount = '';
  @tracked holderId: string | null = null;
  @tracked typedGiver: string | null = null;
  @tracked receipt: UploadedFile | null = null;
  @tracked refusal: Refusal | null = null;

  readonly receiptLabel = RECEIPT_LABEL;

  get date(): string {
    return (
      this.typedDate ?? todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE)
    );
  }

  get holders(): Fund['holders'] {
    return this.args.fund.holders;
  }

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  /** Whose money: me unless chosen (B54). */
  get giver(): string {
    return this.typedGiver ?? this.myId;
  }

  /** Whose money: me first, then the others A to Z. */
  get givers(): SelectOption[] {
    const members = this.args.members ?? [];
    const me = members.filter((each) => each.id === this.myId);
    const others = members.filter((each) => each.id !== this.myId);
    return [...me, ...byName(others)].map((each) => ({
      value: each.id,
      label: each.name,
    }));
  }

  get whoConfirms(): string {
    const giver = this.args.members?.find((each) => each.id === this.giver);
    const holder = this.holders.find((each) => each.id === this.holderId);
    return moneyInConfirmsText(giver, holder, this.myId);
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

  @action choose(id: string): void {
    this.holderId = id;
  }

  @action setGiver(value: string): void {
    this.typedGiver = value;
  }

  @action uploaded(file: UploadedFile): void {
    this.receipt = file;
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const { holderId, receipt } = this;
    // Who got it and the receipt are needed before anything is sent.
    this.refusal =
      holderId && receipt
        ? null
        : checksRefusal({
            ...(holderId ? {} : { holder_id: [NO_HOLDER] }),
            ...(receipt ? {} : { receipt_id: [NO_RECEIPT] }),
          });
    if (!holderId || !receipt) return;
    try {
      await this.entries.putMoneyIn({
        id: this.id,
        fund_id: this.args.fund.id,
        ...(this.giver !== this.myId ? { member_id: this.giver } : {}),
        holder_id: holderId,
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
    this.args.onClose();
  }

  <template>
    <FormDialog
      @title="Put money in the grocery fund"
      @onClose={{@onClose}}
      data-test-put-money-in-dialog
    >
      <form {{on "submit" this.submit}}>
        <Stack>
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
              data-test-fund-in-date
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
              data-test-fund-in-amount
            />
          </Field>
          <Field
            @label="Whose money"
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
          <fieldset
            class="flex min-w-0 flex-col gap-1.5"
            data-test-field="holder_id"
          >
            <legend class="pb-1.5 text-xs text-muted">Who got it</legend>
            <div class="flex flex-wrap gap-2">
              {{#each this.holders as |holder|}}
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
                  {{holder.name}}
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
            data-test-fund-in-receipt
          />
          {{#each (get this.fieldErrors "receipt_id") as |error|}}
            <FormError>{{error}}</FormError>
          {{/each}}
          {{#if this.refusal.message}}
            <FormError
              data-test-fund-in-error
            >{{this.refusal.message}}</FormError>
          {{/if}}
          <p
            class="text-[13px] text-muted"
            data-test-fund-in-who-confirms
          >{{this.whoConfirms}}</p>
          <Button type="submit" data-test-save-fund-in>Save</Button>
        </Stack>
      </form>
    </FormDialog>
  </template>
}
