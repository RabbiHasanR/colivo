import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type SessionService from '../../services/session';
import { todayIn } from '../../utils/dates';
import type { UploadedFile } from '../../utils/files';
import { newId } from '../../utils/ids';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import FilePicker from '../files/file-picker';
import Button from '../ui/button';
import Card from '../ui/card';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Select from '../ui/select';
import TextInput from '../ui/text-input';

const RECEIPT_LABEL = '+ Receipt, screenshot or photo (required)';

interface AddGroceriesSignature {
  Args: {
    /** The current time; tests fix it. */
    now?: Date;
  };
}

/**
 * Add groceries (colivo-design/web/WebExpenses.html): bought from the
 * buyer's own pocket, with a receipt (B1). Each new entry gets its own id,
 * kept until it is saved.
 */
export default class AddGroceries extends Component<AddGroceriesSignature> {
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  @tracked id = newId();
  @tracked typedDate: string | null = null;
  @tracked amount = '';
  @tracked items = '';
  @tracked receipt: UploadedFile | null = null;
  @tracked refusal: Refusal | null = null;

  readonly receiptLabel = RECEIPT_LABEL;

  get date(): string {
    return (
      this.typedDate ?? todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE)
    );
  }

  get paidFrom() {
    return [{ value: 'pocket', label: 'My pocket' }];
  }

  @action setDate(value: string): void {
    this.typedDate = value;
  }

  @action setAmount(value: string): void {
    this.amount = value;
  }

  @action setItems(value: string): void {
    this.items = value;
  }

  @action uploaded(file: UploadedFile): void {
    this.receipt = file;
  }

  @action noop(): void {}

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    try {
      await this.entries.saveGroceries({
        id: this.id,
        occurred_on: this.date,
        amount: this.amount,
        items: this.items,
        receipt_id: this.receipt?.id ?? '',
        paid_from: 'pocket',
      });
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
    }
  }

  <template>
    <Card class="flex min-w-0 flex-col" aria-label="Add groceries">
      <h2 class="px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold">Add
        groceries</h2>
      <form
        class="flex flex-col gap-3 px-4 pt-1 pb-4"
        data-test-add-groceries
        {{on "submit" this.submit}}
      >
        <Field @label="Date" as |id|>
          <DateInput
            id={{id}}
            @value={{this.date}}
            @onInput={{this.setDate}}
            data-test-groceries-date
          />
        </Field>
        <Field @label="Amount (৳)" as |id|>
          <TextInput
            id={{id}}
            inputmode="decimal"
            @value={{this.amount}}
            @onInput={{this.setAmount}}
            data-test-groceries-amount
          />
        </Field>
        <Field @label="Items" as |id|>
          <TextInput
            id={{id}}
            placeholder="e.g. rice, oil, eggs"
            @value={{this.items}}
            @onInput={{this.setItems}}
            data-test-groceries-items
          />
        </Field>
        <Field @label="Paid from" as |id|>
          <Select
            id={{id}}
            @options={{this.paidFrom}}
            @value="pocket"
            @onChange={{this.noop}}
            data-test-groceries-paid-from
          />
        </Field>
        <FilePicker
          @purpose="receipt"
          @label={{if this.receipt this.receipt.name this.receiptLabel}}
          @onUploaded={{this.uploaded}}
          data-test-receipt
        />
        {{#if this.refusal.message}}
          <FormError
            data-test-groceries-error
          >{{this.refusal.message}}</FormError>
        {{/if}}
        <Button type="submit" data-test-save-groceries>Save groceries</Button>
        <p class="text-xs text-muted" data-test-groceries-who-confirms>The owner
          or a manager confirms it before it counts.</p>
      </form>
    </Card>
  </template>
}
