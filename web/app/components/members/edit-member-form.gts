import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MembersService from '../../services/members';
import type {
  CodeSent,
  ContactKind,
  Member,
  MemberChanges,
} from '../../services/members';
import { changedFields } from '../../utils/changes';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import type SessionService from '../../services/session';
import { sharesEqually, type RoomsToChoose } from '../../utils/rooms';
import ContactEditor from '../contact/contact-editor';
import FilePicker, { type Uploaded } from '../files/file-picker';
import IdDocumentEditor from './id-document-editor';
import RentShareEditor from './rent-share-editor';
import RoomEditor from './room-editor';
import Button from '../ui/button';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';

interface EditMemberFormSignature {
  Args: {
    member: Member;
    /** The home's rooms: shows the Room editor (Phase 2). */
    rooms?: RoomsToChoose;
    onSaved: (member: Member) => void;
    /** Shows a Cancel button that closes the form without saving. */
    onCancel?: () => void;
    /** Their phone or email changed (Phase 1c); the page keeps the tab open. */
    onContactChanged?: (member: Member) => void;
  };
}

interface Draft {
  memberId: string;
  name?: string;
  joinedOn?: string;
}

/** Change a member's name or join date (FR-86), owner and managers only. */
export default class EditMemberForm extends Component<EditMemberFormSignature> {
  @service declare members: MembersService;
  @service declare session: SessionService;

  /**
   * What was typed, and for whom. The page reuses this form when Edit is
   * pressed on someone else, so typing for one member never shows for another.
   */
  @tracked typed: Draft | null = null;
  @tracked refusal: Refusal | null = null;

  /** What was typed for the member shown now; nothing if it was for another. */
  get draft(): Draft | null {
    return this.typed?.memberId === this.args.member.id ? this.typed : null;
  }

  get name(): string {
    return this.draft?.name ?? this.args.member.name;
  }

  get joinedOn(): string {
    return this.draft?.joinedOn ?? this.args.member.joined_on ?? '';
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  @action setName(value: string): void {
    this.typed = { ...this.draft, memberId: this.args.member.id, name: value };
  }

  @action setJoinedOn(value: string): void {
    this.typed = {
      ...this.draft,
      memberId: this.args.member.id,
      joinedOn: value,
    };
  }

  /** What differs from their details now: only this is sent (B95). */
  get changes(): MemberChanges {
    const { member } = this.args;
    return changedFields<MemberChanges>(
      { name: member.name, joined_on: member.joined_on },
      { name: this.name, joined_on: this.joinedOn || null },
    );
  }

  /** Save is on once something changed (B95). */
  get changed(): boolean {
    return Object.keys(this.changes).length > 0;
  }

  /** Why this home can't change the member's log-in, when it can't. */
  get contactNote(): string {
    return this.args.member.status === 'active'
      ? 'Only they can change their log-in, from My profile.'
      : 'Reactivate them to change their log-in.';
  }

  /** "+ Add a photo", or "Change photo" once they have one (FR-59). */
  get photoLabel(): string {
    return this.args.member.photo_url ? 'Change photo' : '+ Add a photo';
  }

  @action
  async setPhoto(uploaded: Uploaded): Promise<void> {
    const changed = await this.members.setPhoto(
      this.args.member.id,
      uploaded.id,
    );
    this.args.onSaved(changed);
  }

  /** The rooms, for someone living in the home now (B89). */
  get roomsToMoveTo(): RoomsToChoose | undefined {
    return this.args.member.move_from ? this.args.rooms : undefined;
  }

  /** The owner includes someone with no room in an equal share (B128). */
  get canShareRent(): boolean {
    const rooms = this.roomsToMoveTo;
    return (
      this.session.isOwner &&
      !this.args.member.room &&
      rooms !== undefined &&
      sharesEqually(rooms)
    );
  }

  /** The member, as a list of one: the contact editor starts afresh per member. */
  get shownMember(): Member[] {
    return [this.args.member];
  }

  @action
  sendContactCode(contact: string): Promise<CodeSent> {
    return this.members.sendContactCode(this.args.member.id, contact);
  }

  @action
  async saveContact(contact: string, code: string): Promise<void> {
    const changed = await this.members.setContact(
      this.args.member.id,
      contact,
      code,
    );
    this.args.onContactChanged?.(changed);
  }

  @action
  async removeContact(kind: ContactKind): Promise<void> {
    const changed = await this.members.removeContact(this.args.member.id, kind);
    this.args.onContactChanged?.(changed);
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    let saved: Member;
    try {
      saved = await this.members.update(this.args.member.id, this.changes);
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onSaved(saved);
  }

  <template>
    <form data-test-edit-member-form {{on "submit" this.submit}}>
      <Stack>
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
            data-test-edit-member-name
          />
        </Field>
        <Field
          @label="Joined on"
          @errors={{get this.fieldErrors "joined_on"}}
          data-test-field="joined_on"
          as |id|
        >
          <DateInput
            id={{id}}
            @value={{this.joinedOn}}
            @onInput={{this.setJoinedOn}}
            data-test-edit-member-joined-on
          />
        </Field>
        {{#if this.refusal.message}}
          <FormError data-test-edit-member-error>
            {{this.refusal.message}}
          </FormError>
        {{/if}}
        <div class="flex flex-wrap justify-end gap-2">
          {{#if @onCancel}}
            <Button
              @variant="secondary"
              data-test-edit-member-cancel
              {{on "click" @onCancel}}
            >Cancel</Button>
          {{/if}}
          <Button
            type="submit"
            disabled={{unless this.changed true}}
            data-test-edit-member-submit
          >Save</Button>
        </div>
      </Stack>
    </form>
    {{#if this.roomsToMoveTo}}
      {{#each this.shownMember key="id" as |shown|}}
        <RoomEditor
          class="mt-4 border-t border-divider pt-4"
          @member={{shown}}
          @rooms={{this.roomsToMoveTo}}
          @onMoved={{@onSaved}}
        />
        {{#if this.canShareRent}}
          <RentShareEditor class="mt-2" @member={{shown}} />
        {{/if}}
      {{/each}}
    {{/if}}
    <FilePicker
      @purpose="profile_photo"
      @label={{this.photoLabel}}
      @onUploaded={{this.setPhoto}}
      class="mt-4 border-t border-divider pt-4"
      data-test-member-photo
    />
    {{#each this.shownMember key="id" as |shown|}}
      <IdDocumentEditor
        class="mt-4 border-t border-divider pt-4"
        @member={{shown}}
        @onSaved={{@onSaved}}
      />
    {{/each}}
    {{#each this.shownMember key="id" as |shown|}}
      <ContactEditor
        class="mt-4 border-t border-divider pt-4"
        @phone={{shown.phone}}
        @email={{shown.email}}
        @editable={{shown.contact_editable}}
        @note={{this.contactNote}}
        @onSendCode={{this.sendContactCode}}
        @onSave={{this.saveContact}}
        @onRemove={{this.removeContact}}
      />
    {{/each}}
  </template>
}
