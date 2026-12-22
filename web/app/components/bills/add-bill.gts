import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type BillsService from '../../services/bills';
import type { Bill } from '../../services/bills';
import type { BillCategory } from '../../services/bill-categories';
import { newId } from '../../utils/ids';
import { formatMonth } from '../../utils/months';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import Button from '../ui/button';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Select, { type SelectOption } from '../ui/select';
import TextInput from '../ui/text-input';

/** Who paid a bill: no one yet, a member, or a holder of the home fund. */
const PAYERS: SelectOption[] = [{ value: 'unpaid', label: 'Not paid yet' }];

interface AddBillSignature {
  Args: {
    /** The home's bills (bill categories) that are not removed. */
    categories: BillCategory[];
    /** The months a bill can be for: the home's first month to this month. */
    months: string[];
    /** The month on screen, where a new bill starts. */
    month: string;
    /** Called once the bill is saved. */
    onSaved?: (saved: Bill) => void;
  };
}

/**
 * Add a bill (colivo-design/mobile/Bazar.html's Bills form): a bill not
 * paid yet, for a month, with a due date and a note (B10). Each new bill
 * gets its own id, kept until it is saved, so a retry saves it once.
 */
export default class AddBill extends Component<AddBillSignature> {
  @service declare bills: BillsService;

  readonly payers = PAYERS;

  @tracked id = newId();
  @tracked typedCategory: string | null = null;
  @tracked payer = 'unpaid';
  @tracked typedMonth: string | null = null;
  @tracked amount = '';
  @tracked dueOn = '';
  @tracked note = '';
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
    let saved: Bill;
    try {
      saved = await this.bills.add({
        id: this.id,
        bill_category_id: this.categoryId,
        month: this.month,
        amount: this.amount,
        ...(this.dueOn ? { due_on: this.dueOn } : {}),
        ...(this.note ? { note: this.note } : {}),
      });
    } catch (error) {
      // Not saved: the same id goes with the next try (NFR-08).
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.refusal = null;
    this.id = newId();
    this.amount = '';
    this.dueOn = '';
    this.note = '';
    this.args.onSaved?.(saved);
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
      {{#if this.refusal.message}}
        <FormError data-test-add-bill-error>{{this.refusal.message}}</FormError>
      {{/if}}
      <Button type="submit" data-test-save-bill>Save bill</Button>
      <p class="text-xs text-muted">Added to Bills to pay until someone pays it.</p>
    </form>
  </template>
}
