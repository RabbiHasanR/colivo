import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { get } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { Entry } from '../../services/entries';
import type SessionService from '../../services/session';
import {
  hasPocketPart,
  isOffered,
  KEEPS_SOURCE_HINT,
  keepsSource,
  paidFromFields,
  paidFromOptions,
  paidFromText,
  reasonCheck,
  reasonLabelText,
  saveChangeText,
  sourceOf,
  spendableOf,
} from '../../utils/entries';
import type { UploadedFile } from '../../utils/files';
import { newId } from '../../utils/ids';
import { amountToType } from '../../utils/money';
import { checksRefusal, entryRefusal, type Refusal } from '../../utils/refusal';
import FilePicker from '../files/file-picker';
import Button from '../ui/button';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Select, { type SelectOption } from '../ui/select';
import TextInput from '../ui/text-input';

interface PartCorrectionSignature {
  Args: {
    /** The confirmed part, on its page. */
    entry: Entry;
    /** Called once the correction is saved, with it as saved. */
    onSaved: (saved: Entry) => void;
  };
}

/**
 * Correct one confirmed part of an expense (Phase 5, B169): how much and from
 * where, with its receipt and why. The date, the items, Paid to and the bill
 * are the whole expense's, so it doesn't ask them.
 */
export default class PartCorrection extends Component<PartCorrectionSignature> {
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  /** Kept until it is saved, so a retry saves it once (NFR-08). */
  readonly id = newId();

  @tracked amount = amountToType(this.args.entry.amount);
  @tracked source = sourceOf(this.args.entry);
  @tracked receipt: UploadedFile | null = this.args.entry.receipt_id
    ? { id: this.args.entry.receipt_id, name: 'Current receipt' }
    : null;
  @tracked reason = '';
  @tracked refusal: Refusal | null = null;

  /** A member's correction keeps where it was paid from (B41). */
  get sourceKept(): boolean {
    return keepsSource(this.args.entry, this.session.isOwnerOrManager);
  }

  get sources(): SelectOption[] {
    const { entry } = this.args;
    const myId = this.session.me?.membership.id ?? '';
    const now = { value: sourceOf(entry), label: paidFromText(entry, myId) };
    if (this.sourceKept) return [now];
    const spendable = entry.spendable ?? spendableOf(undefined, '');
    const offered = paidFromOptions(entry.member.id === myId, spendable);
    return isOffered(offered, now.value) ? offered : [...offered, now];
  }

  get sourceHint(): string | undefined {
    return this.sourceKept ? KEEPS_SOURCE_HINT : undefined;
  }

  get saveLabel(): string {
    return saveChangeText(this.args.entry, this.session.isOwnerOrManager);
  }

  get receiptLabel(): string {
    return this.receipt?.name ?? '+ Receipt, screenshot or photo (required)';
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  get receiptError(): string | undefined {
    return this.fieldErrors['receipt_id']?.[0];
  }

  @action setAmount(value: string): void {
    this.amount = value;
  }

  @action setSource(value: string): void {
    this.source = value;
  }

  @action setReason(value: string): void {
    this.reason = value;
  }

  @action uploaded(file: UploadedFile): void {
    this.receipt = file;
  }

  /**
   * Where it was paid from. The fund's part stays as it is when a member
   * corrects it, or when the pocket already paid some of it.
   */
  private get paidFrom() {
    const { entry } = this.args;
    const isSame = this.source !== 'pocket' && this.source === sourceOf(entry);
    const keepsPart = isSame && (this.sourceKept || hasPocketPart(entry));
    return {
      ...paidFromFields(this.source),
      with_pocket: keepsPart,
      ...(keepsPart ? { shared_part: amountToType(entry.shared_part) } : {}),
    };
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const { entry, onSaved } = this.args;
    this.refusal = checksRefusal({
      ...(this.receipt
        ? {}
        : { receipt_id: ['Add a receipt, screenshot or photo.'] }),
      ...reasonCheck(entry, this.reason),
    });
    if (this.refusal || !this.receipt) return;
    let saved: Entry;
    try {
      saved = await this.entries.correct(entry.id, {
        kind: 'part',
        id: this.id,
        amount: this.amount,
        ...this.paidFrom,
        receipt_id: this.receipt.id,
        reason: this.reason,
      });
    } catch (error) {
      this.refusal = entryRefusal(error, 'part');
      if (!this.refusal) throw error;
      return;
    }
    onSaved(saved);
  }

  <template>
    <form
      class="flex flex-col gap-3"
      data-test-part-correction
      {{on "submit" this.submit}}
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
          data-test-part-amount
        />
      </Field>
      <Field
        @label="Paid from"
        @hint={{this.sourceHint}}
        data-test-field="paid_from"
        as |id|
      >
        <Select
          id={{id}}
          class="disabled:bg-page disabled:text-ink-soft"
          @options={{this.sources}}
          @value={{this.source}}
          @onChange={{this.setSource}}
          disabled={{this.sourceKept}}
          data-test-part-source
        />
      </Field>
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
      {{#if this.refusal.message}}
        <FormError data-test-part-error>{{this.refusal.message}}</FormError>
      {{/if}}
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
          data-test-part-reason
        />
      </Field>
      <Button type="submit" data-test-save-part>{{this.saveLabel}}</Button>
    </form>
  </template>
}
