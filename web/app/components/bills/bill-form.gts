import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type BillsService from '../../services/bills';
import type { Bill, BillClass, BillFields } from '../../services/bills';
import type { Contact } from '../../services/contacts';
import { kindLabel } from '../../utils/contacts';
import { changedFields } from '../../utils/changes';
import { checksRefusal, refusalFrom, type Refusal } from '../../utils/refusal';
import { amount, checkFields, required } from '../../utils/form-checks';
import Button from '../ui/button';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Select from '../ui/select';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';

/** The groups, in the design's order (FR-05). */
const CLASSES: Array<{ value: BillClass; label: string }> = [
  { value: 'postpaid', label: 'Postpaid' },
  { value: 'prepaid', label: 'Prepaid' },
  { value: 'rent', label: 'Rent' },
  { value: 'other', label: 'Other' },
];

interface Draft {
  name: string;
  billClass: BillClass;
  estimate: string;
  paidTo: string;
}

interface BillFormSignature {
  Args: {
    bill?: Bill;
    /** The home's current contacts, for Paid to. */
    contacts: Contact[];
    onSaved: (bill: Bill) => void;
    /** Editing a bill the home added: shows Remove bill. */
    onRemove?: () => void;
  };
}

/** An estimate as the form shows it: "2500", no paisa when there are none. */
function estimateToType(estimate: string | null | undefined): string {
  if (!estimate) return '';
  return estimate.endsWith('.00') ? estimate.slice(0, -3) : estimate;
}

/** "Add a bill", or "Edit Cook" (colivo-design/web/WebSetBills.html). */
export default class BillForm extends Component<BillFormSignature> {
  @service declare bills: BillsService;

  readonly classes = CLASSES;

  /** What was typed; a field not typed in shows the bill's value. */
  @tracked typed: Partial<Draft> = {};
  @tracked refusal: Refusal | null = null;

  get name(): string {
    return this.typed.name ?? this.args.bill?.name ?? '';
  }

  get billClass(): BillClass {
    return this.typed.billClass ?? this.args.bill?.bill_class ?? 'postpaid';
  }

  get estimate(): string {
    return (
      this.typed.estimate ?? estimateToType(this.args.bill?.default_estimate)
    );
  }

  get paidTo(): string {
    return this.typed.paidTo ?? this.args.bill?.paid_to?.id ?? '';
  }

  /** What the form shows, as the API takes it. */
  get fields(): BillFields {
    return {
      name: this.name,
      bill_class: this.billClass,
      default_estimate: this.estimate.trim() || null,
      paid_to_contact_id: this.paidTo || null,
    };
  }

  /** What differs from the bill being edited: only this is sent (B95). */
  changesTo(bill: Bill): Partial<BillFields> {
    return changedFields<BillFields>(
      {
        name: bill.name,
        bill_class: bill.bill_class,
        default_estimate: estimateToType(bill.default_estimate) || null,
        paid_to_contact_id: bill.paid_to?.id ?? null,
      },
      this.fields,
    );
  }

  /** Adding, or editing with a changed field: Save is on (B60). */
  get changed(): boolean {
    const { bill } = this.args;
    return !bill || Object.keys(this.changesTo(bill)).length > 0;
  }

  /** "No contact", then each current contact as "Rahima Begum (Cook)". */
  get paidToChoices(): Array<{ value: string; label: string }> {
    return [
      { value: '', label: 'No contact' },
      ...this.args.contacts.map((contact) => ({
        value: contact.id,
        label: `${contact.name} (${kindLabel(contact.kind)})`,
      })),
    ];
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  type(changes: Partial<Draft>): void {
    this.typed = { ...this.typed, ...changes };
  }

  @action setName(value: string): void {
    this.type({ name: value });
  }

  @action setClass(value: string): void {
    this.type({ billClass: value as BillClass });
  }

  @action setEstimate(value: string): void {
    this.type({ estimate: value });
  }

  @action setPaidTo(value: string): void {
    this.type({ paidTo: value });
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = checksRefusal(
      checkFields({
        name: required(this.name, 'Name'),
        default_estimate: amount(this.estimate, 'Estimate'),
      }),
    );
    if (this.refusal) return;
    const { bill } = this.args;
    let saved: Bill;
    try {
      saved = bill
        ? await this.bills.update(bill.id, this.changesTo(bill))
        : await this.bills.add(this.fields);
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onSaved(saved);
  }

  <template>
    <form data-test-bill-form {{on "submit" this.submit}}>
      <Stack>
        <div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2 xl:grid-cols-4">
          <Field
            @label="Name"
            @errors={{get this.fieldErrors "name"}}
            data-test-field="name"
            as |id|
          >
            <TextInput
              id={{id}}
              @value={{this.name}}
              @onInput={{this.setName}}
              data-test-bill-name
            />
          </Field>
          <Field
            @label="Group"
            @errors={{get this.fieldErrors "bill_class"}}
            data-test-field="bill_class"
            as |id|
          >
            <Select
              id={{id}}
              @options={{this.classes}}
              @value={{this.billClass}}
              @onChange={{this.setClass}}
              data-test-bill-class
            />
          </Field>
          <Field
            @label="Estimate every month (optional)"
            @errors={{get this.fieldErrors "default_estimate"}}
            data-test-field="default_estimate"
            as |id|
          >
            <TextInput
              id={{id}}
              inputmode="decimal"
              placeholder="Actual only"
              @value={{this.estimate}}
              @onInput={{this.setEstimate}}
              data-test-bill-estimate
            />
          </Field>
          <Field
            @label="Paid to (optional)"
            @errors={{get this.fieldErrors "paid_to_contact_id"}}
            data-test-field="paid_to_contact_id"
            as |id|
          >
            <Select
              id={{id}}
              @options={{this.paidToChoices}}
              @value={{this.paidTo}}
              @onChange={{this.setPaidTo}}
              data-test-bill-paid-to
            />
          </Field>
        </div>
        {{#if this.refusal.message}}
          <FormError data-test-bill-error>{{this.refusal.message}}</FormError>
        {{/if}}
        <div class="flex flex-wrap items-center gap-2">
          <Button
            type="submit"
            disabled={{unless this.changed true}}
            data-test-bill-submit
          >{{if @bill "Save bill" "Add bill"}}</Button>
          {{#if @onRemove}}
            <Button
              @variant="danger-link"
              class="ms-auto"
              data-test-remove-bill
              {{on "click" @onRemove}}
            >Remove bill</Button>
          {{/if}}
        </div>
      </Stack>
    </form>
  </template>
}
