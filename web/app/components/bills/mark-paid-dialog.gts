import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type BillsService from '../../services/bills';
import type { ToPayLine } from '../../services/bills';
import type EntriesService from '../../services/entries';
import { todayIn } from '../../utils/dates';
import type { UploadedFile } from '../../utils/files';
import { newId } from '../../utils/ids';
import { amountToType, formatTaka } from '../../utils/money';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import { checksRefusal, refusalFrom, type Refusal } from '../../utils/refusal';
import FilePicker from '../files/file-picker';
import Button from '../ui/button';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormDialog from '../ui/form-dialog';
import FormError from '../ui/form-error';
import Select, { type SelectOption } from '../ui/select';
import TextInput from '../ui/text-input';

const RECEIPT_LABEL = '+ Receipt, screenshot or photo (required)';
const NO_RECEIPT = 'Add a receipt, screenshot or photo.';

interface MarkPaidDialogSignature {
  Args: {
    /** The bill left to pay. */
    line: ToPayLine;
    /** The home's current contacts, whom it may have been paid to. */
    contacts?: Array<{ id: string; name: string }>;
    /** The current time; tests fix it. */
    now?: Date;
    onClose: () => void;
  };
}

/**
 * Mark paid (colivo-design/web/WebBillsToPay.html): a home fund holder pays
 * a bill from the cash they hold, up to what is left of it, naming whom it
 * was paid to, with a receipt (B16). A worked-out line asks the actual
 * amount, is added as a bill, then paid (B17). Each keeps its id until it
 * is saved, so a retry saves it once.
 */
export default class MarkPaidDialog extends Component<MarkPaidDialogSignature> {
  @service declare bills: BillsService;
  @service declare entries: EntriesService;

  readonly receiptLabel = RECEIPT_LABEL;

  @tracked id = newId();
  /** An estimate isn't what is owed: the actual amount is typed (B17). */
  @tracked amount = this.args.line.estimated
    ? ''
    : amountToType(this.args.line.amount);
  /** The bill a worked-out line became, once added (B17). */
  @tracked addedBillId: string | null = null;
  /** The id a worked-out line is added with, kept for a retry. */
  readonly newBillId = newId();
  @tracked typedDate: string | null = null;
  @tracked paidTo = this.args.line.paid_to?.id ?? '';
  @tracked receipt: UploadedFile | null = null;
  @tracked refusal: Refusal | null = null;

  get title(): string {
    return `Mark ${this.args.line.bill_category.name} paid`;
  }

  /** The bill paid: the line's, or the one it became. */
  get billId(): string | null {
    return this.args.line.bill_id ?? this.addedBillId;
  }

  get amountHint(): string | undefined {
    const { line } = this.args;
    return line.estimated ? `Estimated ${formatTaka(line.amount)}` : undefined;
  }

  get date(): string {
    return (
      this.typedDate ?? todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE)
    );
  }

  get paidToOptions(): SelectOption[] {
    const people = (this.args.contacts ?? []).map(({ id, name }) => ({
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

  @action setAmount(value: string): void {
    this.amount = value;
  }

  @action setDate(value: string): void {
    this.typedDate = value;
  }

  @action setPaidTo(value: string): void {
    this.paidTo = value;
  }

  @action uploaded(file: UploadedFile): void {
    this.receipt = file;
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    // Every bill paid needs its receipt (FR-74).
    this.refusal = this.receipt
      ? null
      : checksRefusal({ receipt_id: [NO_RECEIPT] });
    if (!this.receipt) return;
    try {
      const billId = this.billId ?? (await this.addBill());
      await this.entries.payBill({
        id: this.id,
        bill_id: billId,
        occurred_on: this.date,
        amount: this.amount,
        paid_from: 'home_fund',
        with_pocket: false,
        ...(this.paidTo ? { paid_to_contact_id: this.paidTo } : {}),
        receipt_id: this.receipt.id,
      });
    } catch (error) {
      // Not saved: the same id goes with the next try (NFR-08).
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onClose();
  }

  /** A worked-out line becomes a bill at the actual amount (B17). */
  private async addBill(): Promise<string> {
    const { line } = this.args;
    const added = await this.bills.add({
      id: this.newBillId,
      bill_category_id: line.bill_category.id,
      month: line.month,
      amount: this.amount,
    });
    this.addedBillId = added.id;
    return added.id;
  }

  <template>
    <FormDialog
      @title={{this.title}}
      @onClose={{@onClose}}
      data-test-mark-paid-dialog
    >
      <form class="flex flex-col gap-3" {{on "submit" this.submit}}>
        <Field
          @label="Amount (৳)"
          @hint={{this.amountHint}}
          @errors={{get this.fieldErrors "amount"}}
          as |id|
        >
          <TextInput
            id={{id}}
            inputmode="decimal"
            @value={{this.amount}}
            @onInput={{this.setAmount}}
            data-test-mark-paid-amount
          />
        </Field>
        <Field
          @label="Date"
          @errors={{get this.fieldErrors "occurred_on"}}
          as |id|
        >
          <DateInput
            id={{id}}
            @value={{this.date}}
            @onInput={{this.setDate}}
            data-test-mark-paid-date
          />
        </Field>
        <Field
          @label="Paid to"
          @errors={{get this.fieldErrors "paid_to_contact_id"}}
          as |id|
        >
          <Select
            id={{id}}
            @options={{this.paidToOptions}}
            @value={{this.paidTo}}
            @onChange={{this.setPaidTo}}
            data-test-mark-paid-paid-to
          />
        </Field>
        <FilePicker
          @purpose="receipt"
          @look="required"
          @label={{if this.receipt this.receipt.name this.receiptLabel}}
          @onUploaded={{this.uploaded}}
          data-test-receipt
        />
        {{#if this.receiptError}}
          <FormError data-test-receipt-error>{{this.receiptError}}</FormError>
        {{/if}}
        {{#if this.refusal.message}}
          <FormError
            data-test-mark-paid-error
          >{{this.refusal.message}}</FormError>
        {{/if}}
        <Button type="submit" data-test-save-mark-paid>Mark paid</Button>
        <p class="text-xs text-muted">Paid from the home fund cash you hold.</p>
      </form>
    </FormDialog>
  </template>
}
