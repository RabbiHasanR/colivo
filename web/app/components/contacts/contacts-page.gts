import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { concat, fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type ContactsService from '../../services/contacts';
import type UploadsService from '../../services/uploads';
import type { Contact, PublicContact } from '../../services/contacts';
import { kindLabel } from '../../utils/contacts';
import { formatDate, formatDateRange } from '../../utils/dates';
import Button, { buttonClasses } from '../ui/button';
import SettingsSections from '../settings/settings-sections';
import Card from '../ui/card';
import FormCard from '../ui/form-card';
import ScrollBox from '../ui/scroll-box';
import Tag from '../ui/tag';
import { SEGMENT_TRACK, segmentClasses } from '../ui/segment-classes';
import { eq } from '../../utils/template';
import ContactForm from './contact-form';
import EndContactDialog from './end-contact-dialog';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-3 text-left align-top';

interface ContactsPageSignature {
  Args: {
    current: Array<Contact | PublicContact>;
    /** The owner and managers add, edit and end contacts (FR-109). */
    canChange: boolean;
  };
}

/**
 * Everything about a contact, or what members see (FR-112). By value, not
 * `in`: a cached record has every field of its type, sent or not (group 10).
 */
function isFull(contact: Contact | PublicContact): contact is Contact {
  return (contact as Partial<Contact>).methods !== undefined;
}

/** A contact's phones and emails: all for the staff, phones for members. */
function methodsOf(contact: Contact | PublicContact) {
  return isFull(contact) ? contact.methods : contact.phones;
}

/** The bills paid to a contact, "Cook, Gas", or "—" (FR-111). */
function billsText(contact: Contact | PublicContact): string {
  return isFull(contact) && contact.bills.length
    ? contact.bills.join(', ')
    : '—';
}

function isPhone(method: { kind: string }): boolean {
  return method.kind === 'phone';
}

function isLandlord(contact: Contact | PublicContact): boolean {
  return contact.kind === 'landlord';
}

/** Contacts (colivo-design/web/WebSetContacts.html). */
export default class ContactsPage extends Component<ContactsPageSignature> {
  @service declare contacts: ContactsService;
  @service declare uploads: UploadsService;

  /** Current contacts read again after a change; until then, the route's. */
  @tracked reloadedCurrent: Contact[] | null = null;
  /** The tab shown: Current, or Past (owner and managers, B68). */
  @tracked tab: 'current' | 'past' = 'current';
  /** Past contacts, read the first time the Past tab opens. */
  @tracked loadedPast: Contact[] | null = null;
  /** Whether the "Add a contact" form is open. */
  @tracked adding = false;
  /** The contact whose edit form is open, if any. */
  @tracked editing: Contact | null = null;
  /** The contact being marked as left (the dialog is open), if any. */
  @tracked ending: Contact | null = null;

  /** Open a contact's document in a new tab, through its link. */
  @action viewDocument(id: string): Promise<void> {
    return this.uploads.open(id);
  }

  @action askToEnd(contact: Contact): void {
    this.ending = contact;
  }

  @action closeDialog(): void {
    this.ending = null;
  }

  get current(): Array<Contact | PublicContact> {
    return this.reloadedCurrent ?? this.args.current;
  }

  get past(): Contact[] {
    return this.loadedPast ?? [];
  }

  /** "Past · 1": from the list once read, else from the sidebar's summary. */
  get pastLabel(): string {
    const count = this.loadedPast?.length ?? this.contacts.summary?.pastCount;
    return count === undefined ? 'Past' : `Past · ${count}`;
  }

  /** Show a tab; Past is read from the API the first time it opens. */
  @action
  async showTab(tab: 'current' | 'past'): Promise<void> {
    this.tab = tab;
    if (tab === 'past' && this.loadedPast === null) {
      this.loadedPast = (await this.contacts.list('past')) as Contact[];
    }
  }

  /** The contact being edited, as a list of one: a new form for each. */
  get editingList(): Contact[] {
    return this.editing ? [this.editing] : [];
  }

  @action edit(contact: Contact): void {
    this.adding = false;
    this.editing = contact;
  }

  @action startAdding(): void {
    this.editing = null;
    this.adding = true;
  }

  /** Close the Add or Edit form without saving. */
  @action closeForm(): void {
    this.adding = false;
    this.editing = null;
  }

  @action
  async reload(): Promise<void> {
    this.closeForm();
    this.ending = null;
    // Past is read again only if its tab was opened (B68).
    const [current, past] = await Promise.all([
      this.contacts.list('current'),
      this.loadedPast === null ? null : this.contacts.list('past'),
    ]);
    this.reloadedCurrent = current as Contact[];
    if (past) this.loadedPast = past as Contact[];
    // The sidebar's Contacts card shows the change too.
    void this.contacts.loadSummary().catch(() => undefined);
  }

  <template>
    <header class="flex flex-col gap-1">
      <p class="text-[13px] text-muted">Home settings · people and companies the
        home deals with</p>
      <h1 class="text-3xl font-semibold">Contacts</h1>
    </header>
    <div class="flex flex-wrap items-start gap-4">
      <div class="flex min-w-0 flex-[999_1_560px] flex-col gap-4">
        {{#if @canChange}}
          <div
            role="tablist"
            aria-label="Current or past contacts"
            class="{{SEGMENT_TRACK}} grid grid-cols-2 sm:max-w-80"
          >
            <button
              type="button"
              role="tab"
              aria-selected={{if (eq this.tab "current") "true" "false"}}
              class="{{segmentClasses (eq this.tab 'current')}} min-h-[42px]"
              data-test-contacts-tab="current"
              {{on "click" (fn this.showTab "current")}}
            >Current · {{this.current.length}}</button>
            <button
              type="button"
              role="tab"
              aria-selected={{if (eq this.tab "past") "true" "false"}}
              class="{{segmentClasses (eq this.tab 'past')}} min-h-[42px]"
              data-test-contacts-tab="past"
              {{on "click" (fn this.showTab "past")}}
            >{{this.pastLabel}}</button>
          </div>
        {{/if}}
        {{#if (eq this.tab "current")}}
          <Card
            class="overflow-hidden"
            aria-labelledby="current-contacts-title"
          >
            <div
              class="flex flex-wrap items-baseline justify-between gap-x-3 px-4 pt-4 pb-1"
            >
              <h2
                id="current-contacts-title"
                class="font-sans text-[17px] font-semibold"
              >Current · {{this.current.length}}</h2>
              {{#if @canChange}}
                <p class="text-[13px] text-muted">Members see names and phones
                  only, without the landlord</p>
              {{/if}}
            </div>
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
                      <th scope="col" class={{HEAD}}>Account ID, note, documents</th>
                      <th scope="col" class={{HEAD}}>Bills paid to them</th>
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
                      <th scope="row" class="{{CELL}} font-semibold">
                        {{contact.name}}
                        {{#if (isFull contact)}}
                          <span
                            class="block text-xs font-normal text-muted"
                          >Since
                            {{formatDate contact.started_on}}</span>
                        {{/if}}
                      </th>
                      <td class={{CELL}}><Tag>{{kindLabel
                            contact.kind
                          }}</Tag></td>
                      <td class={{CELL}}>
                        <ul class="flex flex-col gap-0.5">
                          {{#each (methodsOf contact) as |method|}}
                            <li class="whitespace-nowrap">
                              {{#if method.label}}<span
                                  class="text-xs text-muted"
                                >{{method.label}}</span>{{/if}}
                              {{#if (isPhone method)}}
                                <span
                                  class="font-semibold text-primary tabular-nums"
                                >{{method.shown}}</span>
                              {{else}}
                                <span
                                  class="text-xs text-muted"
                                >{{method.shown}}</span>
                              {{/if}}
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
                            {{#if contact.documents.length}}
                              <p class="text-ink" data-test-contact-documents>
                                {{#each contact.documents as |document index|}}
                                  {{#if index}} · {{/if}}<button
                                    type="button"
                                    class="text-start hover:underline"
                                    data-test-view-document={{document.filename}}
                                    {{on
                                      "click"
                                      (fn this.viewDocument document.id)
                                    }}
                                  >{{document.filename}}</button>
                                {{/each}}
                              </p>
                            {{else}}
                              <p>No documents</p>
                            {{/if}}
                          {{/if}}
                        </td>
                        <td
                          class="{{CELL}} text-[13px] text-muted"
                          data-test-contact-bills
                        >{{billsText contact}}</td>
                        <td class="{{CELL}} text-right whitespace-nowrap">
                          {{#if (isLandlord contact)}}
                            <LinkTo
                              @route="authenticated.settings.home"
                              class={{buttonClasses "secondary"}}
                            >Edit on Home &amp; landlord</LinkTo>
                          {{else if (isFull contact)}}
                            <span class="inline-flex gap-2">
                              <Button
                                @variant="secondary"
                                data-test-edit-contact={{contact.name}}
                                {{on "click" (fn this.edit contact)}}
                              >Edit</Button>
                              <Button
                                @variant="danger-outline"
                                data-test-end-contact={{contact.name}}
                                {{on "click" (fn this.askToEnd contact)}}
                              >Mark as left</Button>
                            </span>
                          {{/if}}
                        </td>
                      {{/if}}
                    </tr>
                  {{/each}}
                </tbody>
              </table>
            </ScrollBox>
          </Card>
        {{/if}}
        {{#if (eq this.tab "past")}}
          <Card class="overflow-hidden" aria-labelledby="past-contacts-title">
            <div
              class="flex flex-wrap items-baseline justify-between gap-x-3 px-4 pt-4 pb-1"
            >
              <h2
                id="past-contacts-title"
                class="font-sans text-[17px] font-semibold"
              >Past · {{this.past.length}}</h2>
              <p class="text-[13px] text-muted">Never deleted; their details and
                payments stay on record</p>
            </div>
            <ScrollBox>
              <table
                class="w-full border-collapse text-sm"
                data-test-contacts-past
              >
                <thead>
                  <tr>
                    <th scope="col" class={{HEAD}}>Name</th>
                    <th scope="col" class={{HEAD}}>Kind</th>
                    <th scope="col" class={{HEAD}}>Phones and emails</th>
                    <th scope="col" class={{HEAD}}>Note</th>
                  </tr>
                </thead>
                <tbody>
                  {{#each this.past as |contact|}}
                    <tr
                      class="border-t border-divider"
                      data-test-contact-row={{contact.name}}
                    >
                      <th scope="row" class="{{CELL}} font-semibold">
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
                      <td class={{CELL}}><Tag>{{kindLabel
                            contact.kind
                          }}</Tag></td>
                      <td class={{CELL}}>
                        {{#each contact.methods as |method|}}
                          <p class="whitespace-nowrap">
                            {{#if method.label}}<span
                                class="text-xs text-muted"
                              >{{method.label}}</span>{{/if}}
                            <span class="tabular-nums">{{method.shown}}</span>
                          </p>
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
        {{/if}}
        {{#if @canChange}}
          {{#each this.editingList key="id" as |contact|}}
            <FormCard
              @title={{concat "Edit " contact.name}}
              @onCancel={{this.closeForm}}
              data-test-contact-form-title
            >
              <ContactForm @contact={{contact}} @onSaved={{this.reload}} />
            </FormCard>
          {{else}}
            {{#if this.adding}}
              <FormCard
                @title="Add a contact"
                @onCancel={{this.closeForm}}
                data-test-contact-form-title
              >
                <ContactForm @onSaved={{this.reload}} />
              </FormCard>
            {{else}}
              <Button
                @variant="outline"
                class="self-start"
                data-test-add-contact
                {{on "click" this.startAdding}}
              >+ Add a contact</Button>
            {{/if}}
          {{/each}}
        {{/if}}
      </div>
      {{#if @canChange}}
        <SettingsSections class="min-w-0 flex-[1_1_280px]" />
      {{/if}}
    </div>
    {{#if this.ending}}
      <EndContactDialog
        @contact={{this.ending}}
        @onDone={{this.reload}}
        @onCancel={{this.closeDialog}}
      />
    {{/if}}
  </template>
}
