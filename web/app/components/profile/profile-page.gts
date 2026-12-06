import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type { ContactKind } from '../../services/profile';
import type ProfileService from '../../services/profile';
import type { CodeSent, IdDocument } from '../../services/profile';
import type SessionService from '../../services/session';
import { hasChanges } from '../../utils/changes';
import { formatMonth } from '../../utils/months';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import { roleLabel } from '../../utils/roles';
import ContactEditor from '../contact/contact-editor';
import IdDocumentRow from './id-document-row';
import FilePicker, { type Uploaded } from '../files/file-picker';
import Avatar from '../ui/avatar';
import Button from '../ui/button';
import Card from '../ui/card';
import Fact from '../ui/fact';
import Field from '../ui/field';
import FormDialog from '../ui/form-dialog';
import FormError from '../ui/form-error';
import TextInput from '../ui/text-input';

/**
 * My profile (colivo-design/web/WebProfile.html): who you are in this home,
 * and the phone and email you log in with everywhere (Phase 1c), as text.
 * Edit changes the name in place; the phone and email change in a popup
 * (B143, B145).
 */
export default class ProfilePage extends Component {
  @service declare session: SessionService;
  @service declare profile: ProfileService;

  /** The name form is open, in place of the details. */
  @tracked editing = false;
  /** The phone and email popup is open. */
  @tracked changingContact = false;

  @action edit(): void {
    this.editing = true;
  }

  @action stopEditing(): void {
    this.editing = false;
    this.typedName = null;
    this.nameRefusal = null;
  }

  @action changeContact(): void {
    this.changingContact = true;
  }

  @action closeContact(): void {
    this.changingContact = false;
  }

  /** The name being typed, until it is saved. */
  @tracked typedName: string | null = null;
  /** Why the API refused the name (409 taken, 422 not valid), if it did. */
  @tracked nameRefusal: Refusal | null = null;

  get nameErrors(): string[] {
    return this.nameRefusal?.fieldErrors['name'] ?? [];
  }

  /** "+ Add a photo", or "Change photo" once there is one (FR-59). */
  get photoLabel(): string {
    return this.session.me?.membership.photo_url
      ? 'Change photo'
      : '+ Add a photo';
  }

  @action
  async setPhoto(uploaded: Uploaded): Promise<void> {
    await this.session.setMyPhoto(uploaded.id);
  }

  /** Your ID's type; none: "ID missing" (Phase 2). */
  get idType(): IdDocument['doc_type'] | null {
    return this.session.me?.membership.id_document_type ?? null;
  }

  /** Your ID, read only when View is pressed (B94). */
  @action viewIdDocument(): Promise<IdDocument | null> {
    return this.profile.myIdDocument();
  }

  get name(): string {
    return this.session.me?.membership.name ?? '';
  }

  get nameValue(): string {
    return this.typedName ?? this.name;
  }

  /** Save is on once the name changed (B95). */
  get nameChanged(): boolean {
    return hasChanges({ name: this.name }, { name: this.nameValue });
  }

  @action setName(value: string): void {
    this.typedName = value;
  }

  /** Fix your own name in this home (FR-86, `PATCH /me`). */
  @action
  async saveName(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.nameRefusal = null;
    try {
      await this.session.updateMe(this.nameValue);
    } catch (error) {
      this.nameRefusal = refusalFrom(error);
      if (!this.nameRefusal) throw error;
      return;
    }
    this.stopEditing();
  }

  get phone(): string | null {
    return this.session.me?.person.phone ?? null;
  }

  get email(): string | null {
    return this.session.me?.person.email ?? null;
  }

  /**
   * "Owner · Room A · member since November 2026"; no room for someone in
   * none, no date for an owner not living here.
   */
  get subtitle(): string {
    const membership = this.session.me?.membership;
    if (!membership) return '';
    const since = membership.joined_on;
    return [
      roleLabel(membership.role),
      membership.room?.name,
      since ? `member since ${formatMonth(since)}` : null,
    ]
      .filter(Boolean)
      .join(' · ');
  }

  @action
  sendContactCode(contact: string): Promise<CodeSent> {
    return this.profile.sendContactCode(contact);
  }

  @action
  async saveContact(contact: string, code: string): Promise<void> {
    await this.profile.setContact(contact, code);
    this.closeContact();
  }

  @action
  async removeContact(kind: ContactKind): Promise<void> {
    await this.profile.removeContact(kind);
    this.closeContact();
  }

  <template>
    <header class="flex flex-col gap-1">
      <h1 class="text-3xl font-semibold">My profile</h1>
    </header>
    <Card
      class="flex max-w-[720px] min-w-0 flex-col gap-4 p-4"
      aria-labelledby="my-details-title"
    >
      <div class="flex min-h-touch items-center justify-between gap-3">
        <h2 id="my-details-title" class="font-sans text-base font-semibold">My
          details</h2>
        {{#unless this.editing}}
          <Button
            @variant="secondary"
            aria-label="Edit my name"
            data-test-edit-profile
            {{on "click" this.edit}}
          >Edit</Button>
        {{/unless}}
      </div>
      <div class="flex items-center gap-3.5">
        <Avatar
          @name={{this.name}}
          @photoUrl={{this.session.me.membership.photo_url}}
          @size="lg"
          data-test-profile-avatar
        />
        <div class="flex min-w-0 flex-col gap-0.5">
          <span
            class="truncate text-lg font-semibold"
            data-test-profile-name
          >{{this.name}}</span>
          <span
            class="text-[13px] text-muted"
            data-test-profile-subtitle
          >{{this.subtitle}}</span>
        </div>
      </div>
      <FilePicker
        @purpose="profile_photo"
        @label={{this.photoLabel}}
        @onUploaded={{this.setPhoto}}
        class="self-start"
        data-test-profile-photo
      />
      {{#if this.editing}}
        <form
          class="flex flex-wrap items-end gap-2"
          {{on "submit" this.saveName}}
        >
          <Field
            @label="Name"
            @errors={{this.nameErrors}}
            class="min-w-0 flex-1"
            data-test-profile-name-field
            as |id|
          >
            <TextInput
              id={{id}}
              @value={{this.nameValue}}
              @onInput={{this.setName}}
              data-test-profile-name-input
            />
          </Field>
          <Button
            type="submit"
            disabled={{unless this.nameChanged true}}
            data-test-profile-name-save
          >Save</Button>
          <Button
            @variant="secondary"
            data-test-profile-name-cancel
            {{on "click" this.stopEditing}}
          >Cancel</Button>
        </form>
        {{#if this.nameRefusal.message}}
          <FormError data-test-profile-name-error>
            {{this.nameRefusal.message}}
          </FormError>
        {{/if}}
      {{/if}}
      <dl class="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <Fact @label="Phone" @value={{this.phone}} />
        <Fact @label="Email" @value={{this.email}} />
      </dl>
      <Button
        @variant="outline"
        class="self-start"
        data-test-change-my-contact
        {{on "click" this.changeContact}}
      >Change phone or email</Button>
      <IdDocumentRow @type={{this.idType}} @onView={{this.viewIdDocument}} />
    </Card>
    {{#if this.changingContact}}
      <FormDialog
        @title="Change phone or email"
        @closeLabel="Close"
        @onClose={{this.closeContact}}
      >
        <ContactEditor
          @phone={{this.phone}}
          @email={{this.email}}
          @onSendCode={{this.sendContactCode}}
          @onSave={{this.saveContact}}
          @onRemove={{this.removeContact}}
        />
      </FormDialog>
    {{/if}}
  </template>
}
