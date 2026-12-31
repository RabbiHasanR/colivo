import Component from '@glimmer/component';
import { get } from '@ember/helper';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type SessionService from '../../services/session';
import {
  paidToShown,
  payeeText,
  SOMEONE_NEW,
  type PaidToTyped,
  type Payee,
} from '../../utils/paid-to';
import Field from '../ui/field';
import Select, { type SelectOption } from '../ui/select';
import TextInput from '../ui/text-input';

interface PaidToSignature {
  Args: {
    /** The home's current contacts. */
    contacts?: Payee[];
    /** Whom it starts with; offered too if they left since. */
    starting?: Payee | null;
    paidTo: PaidToTyped;
    onChange: (paidTo: PaidToTyped) => void;
    /** The form's field errors. */
    errors: Record<string, string[]>;
  };
}

/**
 * Whom an expense was paid to, or a bill is owed to (Phase 5, B99, B102): no
 * one, a contact or, for the owner and managers, someone new, who is saved to
 * Contacts with it (B101).
 */
export default class PaidTo extends Component<PaidToSignature> {
  @service declare session: SessionService;

  get options(): SelectOption[] {
    const { contacts = [], starting } = this.args;
    const left = starting && !contacts.some(({ id }) => id === starting.id);
    return [
      { value: '', label: 'No one named' },
      ...(left ? [...contacts, starting] : contacts).map((payee) => ({
        value: payee.id,
        label: payeeText(payee),
      })),
      ...(this.session.isOwnerOrManager ? [SOMEONE_NEW] : []),
    ];
  }

  get shown(): string {
    return paidToShown(this.args.paidTo, this.args.starting);
  }

  get isNew(): boolean {
    return this.shown === SOMEONE_NEW.value;
  }

  // Read here, as the `get` helper takes the dot for a path.
  get nameErrors(): string[] | undefined {
    return this.args.errors['new_paid_to.name'];
  }

  get phoneErrors(): string[] | undefined {
    return this.args.errors['new_paid_to.phone'];
  }

  @action choose(choice: string): void {
    this.args.onChange({ ...this.args.paidTo, choice });
  }

  @action setName(name: string): void {
    this.args.onChange({ ...this.args.paidTo, name });
  }

  @action setPhone(phone: string): void {
    this.args.onChange({ ...this.args.paidTo, phone });
  }

  <template>
    <Field
      @label="Paid to (optional)"
      @errors={{get @errors "paid_to_contact_id"}}
      data-test-field="paid_to_contact_id"
      as |id|
    >
      <Select
        id={{id}}
        @options={{this.options}}
        @value={{this.shown}}
        @onChange={{this.choose}}
        data-test-expense-paid-to
      />
    </Field>
    {{#if this.isNew}}
      <Field
        @label="Name"
        @errors={{this.nameErrors}}
        data-test-field="paid_to_name"
        as |id|
      >
        <TextInput
          id={{id}}
          placeholder="e.g. Karim Store"
          @value={{@paidTo.name}}
          @onInput={{this.setName}}
          data-test-expense-paid-to-name
        />
      </Field>
      <Field
        @label="Phone (optional)"
        @errors={{this.phoneErrors}}
        data-test-field="paid_to_phone"
        as |id|
      >
        <TextInput
          id={{id}}
          type="tel"
          placeholder="e.g. 01711-234567"
          @value={{@paidTo.phone}}
          @onInput={{this.setPhone}}
          data-test-expense-paid-to-phone
        />
      </Field>
    {{/if}}
  </template>
}
