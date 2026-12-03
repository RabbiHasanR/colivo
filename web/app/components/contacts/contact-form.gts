import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn, get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type ContactsService from '../../services/contacts';
import type {
  Contact,
  ContactDocument,
  ContactFields,
  ContactKind,
} from '../../services/contacts';
import {
  draftsFrom,
  methodsToSend,
  type MethodDraft,
} from '../../utils/contacts';
import { changedFields } from '../../utils/changes';
import { checksRefusal, refusalFrom, type Refusal } from '../../utils/refusal';
import { checkFields, required } from '../../utils/form-checks';
import DocumentList from '../files/document-list';
import FilePicker, { type Uploaded } from '../files/file-picker';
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
  /** The contact as the API last answered (Edit: after a file change). */
  @tracked current: Contact | null = null;
  /** Add: the files picked, sent with the contact (B92). */
  @tracked pendingPhoto: Uploaded | null = null;
  @tracked pendingDocuments: Uploaded[] = [];

  get shown(): Contact | undefined {
    return this.current ?? this.args.contact;
  }

  get photoUrl(): string | null {
    return this.shown?.photo_url ?? null;
  }

  get photoLabel(): string {
    if (this.photoUrl) return 'Change photo';
    if (this.pendingPhoto) return `Photo ✓ ${this.pendingPhoto.name}`;
    return '+ Photo (optional)';
  }

  get documents(): ContactDocument[] {
    return this.shown?.documents ?? [];
  }

  /** Edit: on the contact at once. Add: kept until the contact is saved. */
  @action
  async setPhoto(uploaded: Uploaded): Promise<void> {
    const { contact } = this.args;
    if (contact) {
      this.current = await this.contacts.setPhoto(contact.id, uploaded.id);
    } else {
      this.pendingPhoto = uploaded;
    }
  }

  @action
  async addDocument(uploaded: Uploaded): Promise<void> {
    const { contact } = this.args;
    if (contact) {
      this.current = await this.contacts.addDocument(contact.id, uploaded.id);
    } else {
      this.pendingDocuments = [...this.pendingDocuments, uploaded];
    }
  }

  @action
  async removeDocument(document: ContactDocument): Promise<void> {
    const { contact } = this.args;
    if (!contact) return;
    this.current = await this.contacts.removeDocument(contact.id, document.id);
  }

  /** What to send of the files picked: nothing when there are none. */
  get pendingFiles(): Pick<ContactFields, 'photo_id' | 'document_ids'> {
    const documents = this.pendingDocuments.map((each) => each.id);
    return {
      ...(this.pendingPhoto ? { photo_id: this.pendingPhoto.id } : {}),
      ...(documents.length ? { document_ids: documents } : {}),
    };
  }

  /** Add: don't send this document after all. */
  @action dropPending(document: Uploaded): void {
    this.pendingDocuments = this.pendingDocuments.filter(
      (each) => each !== document,
    );
  }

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

  /** What the form shows, as the API takes it. */
  get fields(): ContactFields {
    return {
      kind: this.kind,
      name: this.name,
      started_on: this.startedOn,
      account_ref: this.accountRef.trim() || null,
      note: this.note.trim() || null,
      methods: methodsToSend(this.methods),
    };
  }

  /** What differs from the contact being edited: only this is sent (B95). */
  changesTo(contact: Contact): Partial<ContactFields> {
    return changedFields<ContactFields>(
      {
        kind: contact.kind,
        name: contact.name,
        started_on: contact.started_on,
        account_ref: contact.account_ref,
        note: contact.note,
        methods: methodsToSend(draftsFrom(contact.methods)),
      },
      this.fields,
    );
  }

  /** Adding, or editing with a changed field: Save is on (B60). */
  get changed(): boolean {
    const { contact } = this.args;
    return !contact || Object.keys(this.changesTo(contact)).length > 0;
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
    this.refusal = checksRefusal(
      checkFields({
        name: required(this.name, 'Name'),
        started_on: required(this.startedOn, 'Start date'),
      }),
    );
    if (this.refusal) return;
    const { contact } = this.args;
    let saved: Contact;
    try {
      saved = contact
        ? await this.contacts.update(contact.id, this.changesTo(contact))
        : await this.contacts.add({ ...this.fields, ...this.pendingFiles });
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
        <FilePicker
          @purpose="contact_photo"
          @look={{if this.photoUrl "round" "add"}}
          @label={{this.photoLabel}}
          @imageUrl={{this.photoUrl}}
          @onUploaded={{this.setPhoto}}
          class="self-start"
          data-test-contact-photo
        />
        {{#if @contact}}
          <DocumentList
            @documents={{this.documents}}
            @onAdd={{this.addDocument}}
            @onRemove={{this.removeDocument}}
            @addLabel="+ Document (optional)"
          />
        {{else}}
          <DocumentList
            @documents={{this.documents}}
            @onAdd={{this.addDocument}}
            @addLabel="+ Document (optional)"
          >
            {{#each this.pendingDocuments as |document|}}
              <div
                class="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 rounded-lg bg-page px-3 py-1.5 text-[13px] sm:max-w-[584px]"
                data-test-pending-document={{document.name}}
              >
                <span class="min-w-0 break-words">{{document.name}} ✓</span>
                <Button
                  @variant="danger-link"
                  aria-label="Remove {{document.name}}"
                  data-test-remove-pending={{document.name}}
                  {{on "click" (fn this.dropPending document)}}
                >Remove</Button>
              </div>
            {{/each}}
          </DocumentList>
        {{/if}}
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
          name and phones. Account ID, note and documents are for the owner and
          managers only; documents are stored encrypted.</p>
        {{#if this.refusal.message}}
          <FormError
            data-test-contact-error
          >{{this.refusal.message}}</FormError>
        {{/if}}
        <Button
          type="submit"
          class="self-start"
          disabled={{unless this.changed true}}
          data-test-contact-submit
        >{{if @contact "Save contact" "Add contact"}}</Button>
      </Stack>
    </form>
  </template>
}
