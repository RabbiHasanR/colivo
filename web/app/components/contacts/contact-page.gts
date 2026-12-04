import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { concat, fn } from '@ember/helper';
import { on } from '@ember/modifier';
import type Owner from '@ember/owner';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type ContactsService from '../../services/contacts';
import type { Contact, PublicContact } from '../../services/contacts';
import { kindLabel } from '../../utils/contacts';
import { formatDate, formatDateRange } from '../../utils/dates';
import PersonPhoto from '../files/person-photo';
import Button, { buttonClasses } from '../ui/button';
import Card from '../ui/card';
import Fact from '../ui/fact';
import FormCard from '../ui/form-card';
import PageHeader from '../ui/page-header';
import ContactDocuments from './contact-documents';
import { billsText, isFull, methodsOf } from './contact-facts';
import ContactForm from './contact-form';
import ContactMethods from './contact-methods';
import EndContactDialog from './end-contact-dialog';
import ReactivateContactDialog from './reactivate-contact-dialog';

interface ContactPageSignature {
  Args: {
    contact: Contact | PublicContact;
    /** The owner and managers see everything and change it (FR-109). */
    canChange: boolean;
  };
}

/**
 * A contact's own page, opened from their row (B139, B140): no design has
 * one, so it looks like a member's. The landlord is changed on Home &
 * landlord, and a past contact only comes back.
 */
export default class ContactPage extends Component<ContactPageSignature> {
  @service declare contacts: ContactsService;

  /** Whether the form is open: at once when Edit in the table led here. */
  @tracked editing = false;
  /** Asking for the day they left, or before they come back. */
  @tracked dialog: 'end' | 'reactivate' | null = null;

  constructor(owner: Owner, args: ContactPageSignature['Args']) {
    super(owner, args);
    this.editing = this.contacts.takeEditing(args.contact.id);
  }

  /** All there is about them, for the owner and managers. */
  get full(): Contact | null {
    const { contact, canChange } = this.args;
    return canChange && isFull(contact) ? contact : null;
  }

  /** The contact, when they can be changed here: not the landlord, not past. */
  get changeable(): Contact | null {
    const { full } = this;
    return full && full.kind !== 'landlord' && !full.ended_on ? full : null;
  }

  get isPast(): boolean {
    return Boolean(this.full?.ended_on);
  }

  get isLandlord(): boolean {
    return this.full?.kind === 'landlord';
  }

  get ending(): boolean {
    return this.dialog === 'end';
  }

  @action edit(): void {
    this.editing = true;
  }

  @action showDetails(): void {
    this.editing = false;
  }

  @action open(dialog: 'end' | 'reactivate'): void {
    this.dialog = dialog;
  }

  @action closeDialog(): void {
    this.dialog = null;
  }

  @action renewLink(): Promise<void> {
    return this.contacts.renewPhotoLinks(this.isPast ? 'past' : 'current');
  }

  @action setPhoto(attachmentId: string | null): Promise<Contact> {
    return this.contacts.setPhoto(this.args.contact.id, attachmentId);
  }

  <template>
    <PageHeader
      @title={{@contact.name}}
      @back="Contacts"
      @route="authenticated.contacts"
      data-test-back-to-contacts
    >
      <PersonPhoto
        @name={{@contact.name}}
        @photoUrl={{@contact.photo_url}}
        @purpose="contact_photo"
        @faded={{this.isPast}}
        @onShow={{this.renewLink}}
        @onChange={{if this.changeable this.setPhoto}}
      />
    </PageHeader>
    {{#if (shows this.editing this.changeable)}}
      <FormCard
        @title={{concat "Edit " @contact.name}}
        @onCancel={{this.showDetails}}
      >
        <ContactForm
          @contact={{this.changeable}}
          @onSaved={{this.showDetails}}
        />
      </FormCard>
    {{else}}
      <Card
        class="flex min-w-0 flex-col gap-3 p-4"
        aria-labelledby="contact-card-title"
      >
        <div class="flex min-h-touch items-center justify-between gap-3">
          <h2
            id="contact-card-title"
            class="font-sans text-[17px] font-semibold"
          >Contact</h2>
          {{#if this.changeable}}
            <Button
              @variant="secondary"
              aria-label="Edit {{@contact.name}}"
              data-test-edit-this-contact
              {{on "click" this.edit}}
            >Edit</Button>
          {{else if this.isLandlord}}
            <LinkTo
              @route="authenticated.settings.home"
              class={{buttonClasses "secondary"}}
            >Edit on Home &amp; landlord</LinkTo>
          {{/if}}
        </div>
        <dl class="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <Fact @label="Kind" @value={{kindLabel @contact.kind}} />
          {{#if this.full}}
            {{#if this.full.ended_on}}
              <Fact
                @label="Worked here"
                @value={{formatDateRange
                  this.full.started_on
                  this.full.ended_on
                }}
              />
            {{else}}
              <Fact @label="Since" @value={{formatDate this.full.started_on}} />
            {{/if}}
            <Fact @label="Account ID" @value={{this.full.account_ref}} />
          {{/if}}
          <ContactMethods
            @methods={{methodsOf @contact}}
            @phonesOnly={{unless this.full true}}
          />
          {{#if this.full}}
            <Fact @label="Bills paid to them" @value={{billsText @contact}} />
            <Fact @label="Note" @value={{this.full.note}} />
          {{/if}}
        </dl>
        {{#if this.changeable}}
          <Button
            @variant="danger-outline"
            class="self-start"
            data-test-end-contact={{@contact.name}}
            {{on "click" (fn this.open "end")}}
          >Mark as left</Button>
        {{else if this.isPast}}
          <Button
            @variant="outline"
            class="self-start"
            data-test-reactivate-contact={{@contact.name}}
            {{on "click" (fn this.open "reactivate")}}
          >Working again</Button>
        {{/if}}
      </Card>
    {{/if}}
    {{#if this.full}}
      <Card class="p-4">
        <ContactDocuments
          @contact={{this.full}}
          @canChange={{if this.changeable true false}}
        />
      </Card>
      {{#if this.ending}}
        <EndContactDialog
          @contact={{this.full}}
          @onDone={{this.closeDialog}}
          @onCancel={{this.closeDialog}}
        />
      {{else if this.dialog}}
        <ReactivateContactDialog
          @contact={{this.full}}
          @onDone={{this.closeDialog}}
          @onCancel={{this.closeDialog}}
        />
      {{/if}}
    {{/if}}
  </template>
}

/** The form shows only for someone who can be changed here. */
function shows(editing: boolean, changeable: Contact | null): boolean {
  return editing && changeable !== null;
}
