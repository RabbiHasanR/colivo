import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type ContactsService from '../../services/contacts';
import type { Contact, PublicContact } from '../../services/contacts';
import { kindLabel } from '../../utils/contacts';
import { formatDateRange } from '../../utils/dates';
import Button from '../ui/button';
import Card from '../ui/card';
import ScrollBox from '../ui/scroll-box';
import Tag from '../ui/tag';
import ContactForm from './contact-form';
import EndContactDialog from './end-contact-dialog';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-3 text-left align-top';

interface ContactsPageSignature {
  Args: {
    current: Array<Contact | PublicContact>;
    /** Past contacts, for the owner and managers; null for members. */
    past: Contact[] | null;
    /** The owner and managers add, edit and end contacts (FR-109). */
    canChange: boolean;
  };
}

/** Everything about a contact, or what members see (FR-112). */
function isFull(contact: Contact | PublicContact): contact is Contact {
  return 'methods' in contact;
}

/** A contact's phones and emails: all for the staff, phones for members. */
function methodsOf(contact: Contact | PublicContact) {
  return isFull(contact) ? contact.methods : contact.phones;
}

function isLandlord(contact: Contact | PublicContact): boolean {
  return contact.kind === 'landlord';
}

/** Contacts (colivo-design/web/WebSetContacts.html). */
export default class ContactsPage extends Component<ContactsPageSignature> {
  @service declare contacts: ContactsService;

  /** The lists read again after a change; until then, the route's. */
  @tracked reloaded: { current: Contact[]; past: Contact[] } | null = null;
  /** The contact whose edit form is open, if any. */
  @tracked editing: Contact | null = null;
  /** The contact being marked as left (the dialog is open), if any. */
  @tracked ending: Contact | null = null;

  @action askToEnd(contact: Contact): void {
    this.ending = contact;
  }

  @action closeDialog(): void {
    this.ending = null;
  }

  get current(): Array<Contact | PublicContact> {
    return this.reloaded?.current ?? this.args.current;
  }

  get past(): Contact[] {
    return this.reloaded?.past ?? this.args.past ?? [];
  }

  /** The contact being edited, as a list of one: a new form for each. */
  get editingList(): Contact[] {
    return this.editing ? [this.editing] : [];
  }

  @action edit(contact: Contact): void {
    this.editing = contact;
  }

  @action stopEditing(): void {
    this.editing = null;
  }

  @action
  async reload(): Promise<void> {
    this.editing = null;
    this.ending = null;
    const [current, past] = await Promise.all([
      this.contacts.list('current'),
      this.contacts.list('past'),
    ]);
    this.reloaded = { current: current as Contact[], past: past as Contact[] };
    // The sidebar's Contacts card shows the change too.
    void this.contacts.loadSummary(true).catch(() => undefined);
  }

  <template>
    <header class="flex flex-col gap-1">
      <p class="text-[13px] text-muted">Home settings · people and companies the
        home deals with</p>
      <h1 class="text-3xl font-semibold">Contacts</h1>
    </header>
    <Card class="overflow-hidden" aria-labelledby="current-contacts-title">
      <h2
        id="current-contacts-title"
        class="px-4 pt-4 pb-1 font-sans text-[17px] font-semibold"
      >Current · {{this.current.length}}</h2>
      <ScrollBox>
        <table
          class="w-full border-collapse text-sm"
          data-test-contacts-current
        >
          <thead>
            <tr>
              <th scope="col" class={{HEAD}}>Name</th>
              <th scope="col" class={{HEAD}}>Kind</th>
              <th scope="col" class={{HEAD}}>Phones and emails</th>
              {{#if @canChange}}
                <th scope="col" class={{HEAD}}>Account ID, note</th>
                <th scope="col" class={{HEAD}}><span
                    class="sr-only"
                  >Actions</span></th>
              {{/if}}
            </tr>
          </thead>
          <tbody>
            {{#each this.current as |contact|}}
              <tr
                class="border-t border-divider"
                data-test-contact-row={{contact.name}}
              >
                <th
                  scope="row"
                  class="{{CELL}} font-medium"
                >{{contact.name}}</th>
                <td class={{CELL}}><Tag>{{kindLabel contact.kind}}</Tag></td>
                <td class={{CELL}}>
                  <ul class="flex flex-col gap-0.5">
                    {{#each (methodsOf contact) as |method|}}
                      <li>
                        {{#if method.label}}<span
                            class="text-xs text-muted"
                          >{{method.label}}</span>{{/if}}
                        <span class="tabular-nums">{{method.shown}}</span>
                      </li>
                    {{/each}}
                  </ul>
                </td>
                {{#if @canChange}}
                  <td class="{{CELL}} text-[13px] text-muted">
                    {{#if (isFull contact)}}
                      {{#if contact.account_ref}}<p
                        >{{contact.account_ref}}</p>{{/if}}
                      {{#if contact.note}}<p>{{contact.note}}</p>{{/if}}
                    {{/if}}
                  </td>
                  <td class="{{CELL}} text-right whitespace-nowrap">
                    {{#if (isLandlord contact)}}
                      <LinkTo
                        @route="authenticated.settings.home"
                        class="text-[13px] font-semibold text-primary"
                      >Edit on Home &amp; landlord</LinkTo>
                    {{else if (isFull contact)}}
                      <Button
                        @variant="link"
                        data-test-edit-contact={{contact.name}}
                        {{on "click" (fn this.edit contact)}}
                      >Edit</Button>
                      <Button
                        @variant="danger-link"
                        data-test-end-contact={{contact.name}}
                        {{on "click" (fn this.askToEnd contact)}}
                      >Mark as left</Button>
                    {{/if}}
                  </td>
                {{/if}}
              </tr>
            {{/each}}
          </tbody>
        </table>
      </ScrollBox>
    </Card>
    {{#if @canChange}}
      <Card class="overflow-hidden" aria-labelledby="past-contacts-title">
        <div class="flex flex-wrap items-baseline gap-x-3 px-4 pt-4 pb-1">
          <h2
            id="past-contacts-title"
            class="font-sans text-[17px] font-semibold"
          >Past · {{this.past.length}}</h2>
          <p class="text-[13px] text-muted">Never deleted; their details and
            payments stay on record</p>
        </div>
        <ScrollBox>
          <table class="w-full border-collapse text-sm" data-test-contacts-past>
            <tbody>
              {{#each this.past as |contact|}}
                <tr
                  class="border-t border-divider"
                  data-test-contact-row={{contact.name}}
                >
                  <th scope="row" class="{{CELL}} font-medium">
                    {{contact.name}}
                    {{#if contact.ended_on}}
                      <span
                        class="block text-xs font-normal text-muted"
                      >{{formatDateRange
                          contact.started_on
                          contact.ended_on
                        }}</span>
                    {{/if}}
                  </th>
                  <td class={{CELL}}><Tag>{{kindLabel contact.kind}}</Tag></td>
                  <td class={{CELL}}>
                    {{#each contact.methods as |method|}}
                      <p class="tabular-nums">{{method.shown}}</p>
                    {{/each}}
                  </td>
                  <td
                    class="{{CELL}} text-[13px] text-muted"
                  >{{contact.note}}</td>
                </tr>
              {{/each}}
            </tbody>
          </table>
        </ScrollBox>
      </Card>
      {{#each this.editingList key="id" as |contact|}}
        <Card
          class="flex flex-col gap-3 p-4"
          aria-labelledby="edit-contact-title"
        >
          <h2
            id="edit-contact-title"
            class="font-sans text-[17px] font-semibold"
            data-test-contact-form-title
          >Edit {{contact.name}}</h2>
          <ContactForm @contact={{contact}} @onSaved={{this.reload}} />
          <Button
            @variant="link"
            class="self-start"
            {{on "click" this.stopEditing}}
          >Cancel</Button>
        </Card>
      {{else}}
        <Card
          class="flex flex-col gap-3 p-4"
          aria-labelledby="add-contact-title"
        >
          <h2
            id="add-contact-title"
            class="font-sans text-[17px] font-semibold"
            data-test-contact-form-title
          >Add a contact</h2>
          <ContactForm @onSaved={{this.reload}} />
        </Card>
      {{/each}}
    {{/if}}
    {{#if this.ending}}
      <EndContactDialog
        @contact={{this.ending}}
        @onDone={{this.reload}}
        @onCancel={{this.closeDialog}}
      />
    {{/if}}
  </template>
}
