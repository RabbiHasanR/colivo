import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type BillsService from '../../services/bills';
import type { Bill } from '../../services/bills';
import type { BillCategory } from '../../services/bill-categories';
import type EntriesService from '../../services/entries';
import type { BillPaymentFields, Entry } from '../../services/entries';
import type SessionService from '../../services/session';
import { todayIn } from '../../utils/dates';
import type { UploadedFile } from '../../utils/files';
import { newId } from '../../utils/ids';
import { DEFAULT_TIME_ZONE, formatMonth } from '../../utils/months';
import { checksRefusal, refusalFrom, type Refusal } from '../../utils/refusal';
import FilePicker from '../files/file-picker';
import Button from '../ui/button';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Select, { type SelectOption } from '../ui/select';
import TextInput from '../ui/text-input';

/** Who paid a bill: no one yet, a member, or a holder of the home fund. */
const PAYERS: SelectOption[] = [
  { value: 'unpaid', label: 'Not paid yet' },
  { value: 'member', label: 'A member' },
  { value: 'home_fund', label: 'The home fund' },
];

/** Paid from the home fund's cash, or that and the payer's pocket (FR-69). */
const FUND_SOURCES: SelectOption[] = [
  { value: 'home_fund', label: 'Home fund cash' },
  { value: 'home_fund+pocket', label: 'Home fund cash + their pocket' },
];

const RECEIPT_LABEL = '+ Receipt, screenshot or photo (required)';
const NO_RECEIPT = 'Add a receipt, screenshot or photo.';

/** Someone who can pay a bill, or be paid one. */
interface Person {
  id: string;
  name: string;
}

interface AddBillSignature {
  Args: {
    /** The home's bills (bill categories) that are not removed. */
    categories: BillCategory[];
    /** The months a bill can be for: the home's first month to this month. */
    months: string[];
    /** The month on screen, where a new bill starts. */
    month: string;
    /** The home's current members, who may have paid it (B11). */
    members?: Person[];
    /** The home fund's holders, who may have paid it from its cash (B11). */
    holders?: Person[];
    /** The home's current contacts, whom it may have been paid to. */
    contacts?: Person[];
    /** The current time; tests fix it. */
    now?: Date;
    /** Called once the bill, or the bill paid, is saved. */
    onSaved?: (saved: Bill | Entry) => void;
  };
}

/**
 * Add a bill (colivo-design/mobile/Bazar.html's Bills form): a bill not
 * paid yet, for a month, with a due date and a note (B10); or one paid on
 * the spot, by a member from their pocket or by a holder from the home
 * fund's cash, with what it was, whom it was paid to and a receipt (B11).
 * Each new one gets its own id, kept until it is saved, so a retry saves it
 * once.
 */
export default class AddBill extends Component<AddBillSignature> {
  @service declare bills: BillsService;
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  readonly payers = PAYERS;
  readonly fundSources = FUND_SOURCES;
  readonly receiptLabel = RECEIPT_LABEL;

  @tracked id = newId();
  @tracked typedCategory: string | null = null;
  @tracked payer = 'unpaid';
  @tracked typedMonth: string | null = null;
  @tracked amount = '';
  @tracked dueOn = '';
  @tracked note = '';
  @tracked typedDate: string | null = null;
  @tracked typedPayer: string | null = null;
  @tracked fundSource = 'home_fund';
  @tracked sharedPart = '';
  @tracked typedPaidTo: string | null = null;
  @tracked receipt: UploadedFile | null = null;
  @tracked refusal: Refusal | null = null;

  get categoryOptions(): SelectOption[] {
    return this.args.categories.map(({ id, name }) => ({
      value: id,
      label: name,
    }));
  }

  get categoryId(): string {
    return this.typedCategory ?? this.args.categories[0]?.id ?? '';
  }

  get category(): BillCategory | undefined {
    return this.args.categories.find((each) => each.id === this.categoryId);
  }

  get isPaid(): boolean {
    return this.payer !== 'unpaid';
  }

  get fromHomeFund(): boolean {
    return this.payer === 'home_fund';
  }

  get withPocket(): boolean {
    return this.fromHomeFund && this.fundSource.endsWith('+pocket');
  }

  get date(): string {
    return (
      this.typedDate ?? todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE)
    );
  }

  /** Who may have paid: any member, or only the home fund's holders. */
  get payerOptions(): SelectOption[] {
    const people =
      (this.fromHomeFund ? this.args.holders : this.args.members) ?? [];
    return people.map(({ id, name }) => ({ value: id, label: name }));
  }

  /** Who paid: chosen, else me if I'm offered, else the first offered. */
  get paidBy(): string {
    const offered = this.payerOptions.map(({ value }) => value);
    const me = this.session.me?.membership.id ?? '';
    if (this.typedPayer && offered.includes(this.typedPayer)) {
      return this.typedPayer;
    }
    return offered.includes(me) ? me : (offered[0] ?? '');
  }

  get paidToOptions(): SelectOption[] {
    const people = (this.args.contacts ?? []).map(({ id, name }) => ({
      value: id,
      label: name,
    }));
    return [{ value: '', label: 'No one named' }, ...people];
  }

  /** Whom it was paid to: chosen, else the bill's own Paid to (FR-111). */
  get paidTo(): string {
    return this.typedPaidTo ?? this.category?.paid_to?.id ?? '';
  }

  get receiptError(): string | undefined {
    return this.refusal?.fieldErrors['receipt_id']?.[0];
  }

  get monthOptions(): SelectOption[] {
    return this.args.months.map((value) => ({
      value,
      label: formatMonth(value),
    }));
  }

  get month(): string {
    return this.typedMonth ?? this.args.month;
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  @action setCategory(value: string): void {
    this.typedCategory = value;
    // Another bill is paid to its own contact.
    this.typedPaidTo = null;
  }

  @action setDate(value: string): void {
    this.typedDate = value;
  }

  @action setPaidBy(value: string): void {
    this.typedPayer = value;
  }

  @action setFundSource(value: string): void {
    this.fundSource = value;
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

  @action setPayer(value: string): void {
    this.payer = value;
  }

  @action setMonth(value: string): void {
    this.typedMonth = value;
  }

  @action setAmount(value: string): void {
    this.amount = value;
  }

  @action setDueOn(value: string): void {
    this.dueOn = value;
  }

  @action setNote(value: string): void {
    this.note = value;
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    let saved: Bill | Entry;
    try {
      if (this.isPaid) {
        // Every bill paid needs its receipt (FR-74).
        this.refusal = this.receipt
          ? null
          : checksRefusal({ receipt_id: [NO_RECEIPT] });
        if (!this.receipt) return;
        saved = await this.entries.payBill(this.payment(this.receipt.id));
      } else {
        saved = await this.bills.add({
          id: this.id,
          bill_category_id: this.categoryId,
          month: this.month,
          amount: this.amount,
          ...(this.dueOn ? { due_on: this.dueOn } : {}),
          ...(this.note ? { note: this.note } : {}),
        });
      }
    } catch (error) {
      // Not saved: the same id goes with the next try (NFR-08).
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.startAfresh();
    this.args.onSaved?.(saved);
  }

  /** The bill paid as it is sent, with its receipt. */
  private payment(receiptId: string): BillPaymentFields {
    return {
      id: this.id,
      member_id: this.paidBy,
      occurred_on: this.date,
      amount: this.amount,
      bill_category_id: this.categoryId,
      ...(this.note ? { note: this.note } : {}),
      ...(this.paidTo ? { paid_to_contact_id: this.paidTo } : {}),
      receipt_id: receiptId,
      paid_from: this.fromHomeFund ? 'home_fund' : 'pocket',
      with_pocket: this.withPocket,
      // Left empty, the API takes all the payer holds, up to the amount.
      ...(this.withPocket && this.sharedPart
        ? { shared_part: this.sharedPart }
        : {}),
    };
  }

  /** Saved: the next one is new, with an id of its own. */
  private startAfresh(): void {
    this.refusal = null;
    this.id = newId();
    this.amount = '';
    this.dueOn = '';
    this.note = '';
    this.sharedPart = '';
    this.receipt = null;
  }

  <template>
    <form
      class="flex flex-col gap-3"
      data-test-add-bill
      {{on "submit" this.submit}}
    >
      <Field
        @label="Bill"
        @errors={{get this.fieldErrors "bill_category_id"}}
        as |id|
      >
        <Select
          id={{id}}
          @options={{this.categoryOptions}}
          @value={{this.categoryId}}
          @onChange={{this.setCategory}}
          data-test-bill-category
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
          data-test-bill-amount
        />
      </Field>
      <Field @label="Who paid" as |id|>
        <Select
          id={{id}}
          @options={{this.payers}}
          @value={{this.payer}}
          @onChange={{this.setPayer}}
          data-test-bill-payer
        />
      </Field>
      {{#if this.isPaid}}
        <Field
          @label="Paid by"
          @errors={{get this.fieldErrors "member_id"}}
          as |id|
        >
          <Select
            id={{id}}
            @options={{this.payerOptions}}
            @value={{this.paidBy}}
            @onChange={{this.setPaidBy}}
            data-test-bill-member
          />
        </Field>
        {{#if this.fromHomeFund}}
          <Field @label="Paid from" as |id|>
            <Select
              id={{id}}
              @options={{this.fundSources}}
              @value={{this.fundSource}}
              @onChange={{this.setFundSource}}
              data-test-bill-paid-from
            />
          </Field>
          {{#if this.withPocket}}
            <Field
              @label="From the home fund (৳)"
              @errors={{get this.fieldErrors "shared_part"}}
              as |id|
            >
              <TextInput
                id={{id}}
                inputmode="decimal"
                placeholder="All they hold, up to the amount"
                @value={{this.sharedPart}}
                @onInput={{this.setSharedPart}}
                data-test-bill-shared-part
              />
            </Field>
          {{/if}}
        {{/if}}
        <Field
          @label="Date"
          @errors={{get this.fieldErrors "occurred_on"}}
          as |id|
        >
          <DateInput
            id={{id}}
            @value={{this.date}}
            @onInput={{this.setDate}}
            data-test-bill-date
          />
        </Field>
        <Field
          @label="What was it?"
          @errors={{get this.fieldErrors "note"}}
          as |id|
        >
          <TextInput
            id={{id}}
            placeholder="e.g. December salary"
            @value={{this.note}}
            @onInput={{this.setNote}}
            data-test-bill-note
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
            data-test-bill-paid-to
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
      {{else}}
        <Field @label="Month" @errors={{get this.fieldErrors "month"}} as |id|>
          <Select
            id={{id}}
            @options={{this.monthOptions}}
            @value={{this.month}}
            @onChange={{this.setMonth}}
            data-test-bill-month
          />
        </Field>
        <Field
          @label="Due date (optional)"
          @errors={{get this.fieldErrors "due_on"}}
          as |id|
        >
          <DateInput
            id={{id}}
            @value={{this.dueOn}}
            @onInput={{this.setDueOn}}
            data-test-bill-due
          />
        </Field>
        <Field
          @label="Note (optional)"
          @errors={{get this.fieldErrors "note"}}
          as |id|
        >
          <TextInput
            id={{id}}
            placeholder="e.g. December salary"
            @value={{this.note}}
            @onInput={{this.setNote}}
            data-test-bill-note
          />
        </Field>
      {{/if}}
      {{#if this.refusal.message}}
        <FormError data-test-add-bill-error>{{this.refusal.message}}</FormError>
      {{/if}}
      <Button type="submit" data-test-save-bill>Save bill</Button>
      <p class="text-xs text-muted">Added to Bills to pay until someone pays it.</p>
    </form>
  </template>
}
