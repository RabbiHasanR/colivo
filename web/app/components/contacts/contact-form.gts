import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type ContactsService from '../../services/contacts';
import type { Contact, ContactKind } from '../../services/contacts';
import {
  draftsFrom,
  methodsToSend,
  type MethodDraft,
} from '../../utils/contacts';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import Button from '../ui/button';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Select from '../ui/select';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';
import ContactMethodsEditor from './contact-methods-editor';

/** The kinds a contact can be here; the landlord is on Home & landlord. */
const KINDS: Array<{ value: ContactKind; label: string }> = [
  { value: 'cook', label: 'Cook' },
  { value: 'internet', label: 'Internet' },
  { value: 'electricity', label: 'Electricity' },
  { value: 'gas', label: 'Gas' },
  { value: 'caretaker', label: 'Caretaker' },
  { value: 'other', label: 'Other' },
];

interface Draft {
  kind: ContactKind;
  name: string;
  startedOn: string;
  accountRef: string;
  note: string;
  methods: MethodDraft[];
}

interface ContactFormSignature {
  Args: { contact?: Contact; onSaved: (contact: Contact) => void };
}

/** "Add a contact", or "Edit Rahima Begum" (colivo-design/web/WebSetContacts.html). */
export default class ContactForm extends Component<ContactFormSignature> {
  @service declare contacts: ContactsService;

  readonly kinds = KINDS;

  /** What was typed; a field not typed in shows the contact's value. */
  @tracked typed: Partial<Draft> = {};
  @tracked refusal: Refusal | null = null;

  get kind(): ContactKind {
    return this.typed.kind ?? this.args.contact?.kind ?? 'cook';
  }

  get name(): string {
    return this.typed.name ?? this.args.contact?.name ?? '';
  }

  get startedOn(): string {
    return this.typed.startedOn ?? this.args.contact?.started_on ?? '';
  }

  get accountRef(): string {
    return this.typed.accountRef ?? this.args.contact?.account_ref ?? '';
  }

  get note(): string {
    return this.typed.note ?? this.args.contact?.note ?? '';
  }

  get methods(): MethodDraft[] {
    return this.typed.methods ?? draftsFrom(this.args.contact?.methods ?? []);
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  /** The API's messages about any phone or email ("methods.0", …). */
  get methodErrors(): string[] {
    return Object.entries(this.fieldErrors)
      .filter(([field]) => field === 'methods' || field.startsWith('methods.'))
      .flatMap(([, messages]) => messages);
  }

  type(changes: Partial<Draft>): void {
    this.typed = { ...this.typed, ...changes };
  }

  @action setKind(value: string): void {
    this.type({ kind: value as ContactKind });
  }

  @action setName(value: string): void {
    this.type({ name: value });
  }

  @action setStartedOn(value: string): void {
    this.type({ startedOn: value });
  }

  @action setAccountRef(value: string): void {
    this.type({ accountRef: value });
  }

  @action setNote(value: string): void {
    this.type({ note: value });
  }

  @action setMethods(methods: MethodDraft[]): void {
    this.type({ methods });
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    const fields = {
      kind: this.kind,
      name: this.name,
      started_on: this.startedOn,
      account_ref: this.accountRef.trim() || null,
      note: this.note.trim() || null,
      methods: methodsToSend(this.methods),
    };
    let saved: Contact;
    try {
      saved = this.args.contact
        ? await this.contacts.update(this.args.contact.id, fields)
        : await this.contacts.add(fields);
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onSaved(saved);
  }

  <template>
    <form data-test-contact-form {{on "submit" this.submit}}>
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
              data-test-contact-name
            />
          </Field>
          <Field @label="Kind" as |id|>
            <Select
              id={{id}}
              @options={{this.kinds}}
              @value={{this.kind}}
              @onChange={{this.setKind}}
              data-test-contact-kind
            />
          </Field>
          <Field
            @label="Started"
            @errors={{get this.fieldErrors "started_on"}}
            data-test-field="started_on"
            as |id|
          >
            <DateInput
              id={{id}}
              @value={{this.startedOn}}
              @onInput={{this.setStartedOn}}
              data-test-contact-started-on
            />
          </Field>
          <Field
            @label="Account or customer ID (optional)"
            @errors={{get this.fieldErrors "account_ref"}}
            data-test-field="account_ref"
            as |id|
          >
            <TextInput
              id={{id}}
              @value={{this.accountRef}}
              @onInput={{this.setAccountRef}}
              data-test-contact-account
            />
          </Field>
        </div>
        <ContactMethodsEditor
          @methods={{this.methods}}
          @onChange={{this.setMethods}}
          @errors={{this.methodErrors}}
        />
        <Field
          @label="Note (optional)"
          @errors={{get this.fieldErrors "note"}}
          data-test-field="note"
          as |id|
        >
          <TextInput
            id={{id}}
            @value={{this.note}}
            @onInput={{this.setNote}}
            data-test-contact-note
          />
        </Field>
        <p class="text-[13px] leading-normal text-muted">Every member sees the
          name and phones. Account ID and note are for the owner and managers
          only.</p>
        {{#if this.refusal.message}}
          <FormError
            data-test-contact-error
          >{{this.refusal.message}}</FormError>
        {{/if}}
        <Button type="submit" class="self-start" data-test-contact-submit>{{if
            @contact
            "Save contact"
            "Add contact"
          }}</Button>
      </Stack>
    </form>
  </template>
}
