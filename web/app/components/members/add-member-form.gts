import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MembersService from '../../services/members';
import type SessionService from '../../services/session';
import {
  checksRefusal,
  fieldErrorsUnder,
  refusalFrom,
  type Refusal,
} from '../../utils/refusal';
import { checkFields, required } from '../../utils/form-checks';
import { idDocumentFrom, NO_ID, type IdDraft } from '../../utils/id-documents';
import type { Member } from '../../services/members';
import {
  roomChoices,
  type RoomChoice,
  type RoomsToChoose,
} from '../../utils/rooms';
import Button from '../ui/button';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Select from '../ui/select';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';
import IdDocumentFields from './id-document-fields';

interface AddMemberFormSignature {
  Args: {
    /** The home's rooms, for the Room select (Phase 2); none: no select. */
    rooms?: RoomsToChoose;
    /** The room chosen at first, when added from a room (B120). */
    roomId?: string;
    onAdded: (member: Member) => void;
  };
}

type NewRole = 'member' | 'manager';

const ROLE_CHOICES: Array<{ value: NewRole; label: string }> = [
  { value: 'member', label: 'Member' },
  { value: 'manager', label: 'Manager' },
];

/**
 * "Add a member" from colivo-design/web/WebMembers.html: they get an SMS or
 * email so they can log in (FR-79).
 */
export default class AddMemberForm extends Component<AddMemberFormSignature> {
  @service declare members: MembersService;
  @service declare session: SessionService;

  /** Only the owner makes managers (FR-64); a manager adds members only. */
  get roleChoices(): typeof ROLE_CHOICES {
    return this.session.isOwner
      ? ROLE_CHOICES
      : ROLE_CHOICES.filter((choice) => choice.value === 'member');
  }

  @tracked name = '';
  @tracked contact = '';
  @tracked joinedOn = '';
  @tracked role: NewRole = 'member';
  /** The chosen room's id; empty for no room. */
  @tracked roomId = this.args.roomId ?? '';
  /** Their ID, sent once its front is uploaded (optional, FR-60). */
  @tracked idDraft: IdDraft = NO_ID;

  get roomChoices(): RoomChoice[] {
    const { rooms } = this.args;
    return rooms ? roomChoices(rooms.rooms, rooms.room_months) : [];
  }
  /** Why the API refused the member: per field (422), or one message. */
  @tracked refusal: Refusal | null = null;

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  get idErrors(): Record<string, string[]> {
    return fieldErrorsUnder(this.fieldErrors, 'id_document');
  }

  @action setIdDraft(draft: IdDraft): void {
    this.idDraft = draft;
  }

  @action setName(value: string): void {
    this.name = value;
  }

  @action setContact(value: string): void {
    this.contact = value;
  }

  @action setJoinedOn(value: string): void {
    this.joinedOn = value;
  }

  @action setRole(value: string): void {
    this.role = value as NewRole;
  }

  @action setRoom(value: string): void {
    this.roomId = value;
  }

  /** The ID to send with the member, if one was given. */
  get idDocument(): {
    id_document?: NonNullable<ReturnType<typeof idDocumentFrom>>;
  } {
    const fields = idDocumentFrom(this.idDraft);
    return fields ? { id_document: fields } : {};
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = checksRefusal(
      checkFields({
        name: required(this.name, 'Name'),
        contact: required(this.contact, 'Phone or email'),
      }),
    );
    if (this.refusal) return;
    let added: Member;
    try {
      added = await this.members.add({
        name: this.name,
        contact: this.contact,
        joined_on: this.joinedOn,
        role: this.role,
        ...(this.roomId ? { room_id: this.roomId } : {}),
        ...this.idDocument,
      });
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.clear();
    this.args.onAdded(added);
  }

  /** Empty the form for the next member (B57). */
  clear(): void {
    this.name = '';
    this.contact = '';
    this.joinedOn = '';
    this.role = 'member';
    this.roomId = this.args.roomId ?? '';
    this.idDraft = NO_ID;
  }

  <template>
    <form data-test-add-member-form {{on "submit" this.submit}}>
      <Stack>
        <div
          class="grid grid-cols-[repeat(auto-fit,minmax(150px,1fr))] gap-2.5"
        >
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
              data-test-add-member-name
            />
          </Field>
          <Field
            @label="Phone or email"
            @errors={{get this.fieldErrors "contact"}}
            data-test-field="contact"
            as |id|
          >
            <TextInput
              id={{id}}
              @value={{this.contact}}
              @onInput={{this.setContact}}
              data-test-add-member-contact
            />
          </Field>
          <Field
            @label="Joins on"
            @errors={{get this.fieldErrors "joined_on"}}
            data-test-field="joined_on"
            as |id|
          >
            <DateInput
              id={{id}}
              @value={{this.joinedOn}}
              @onInput={{this.setJoinedOn}}
              data-test-add-member-joined-on
            />
          </Field>
        </div>
        {{#if @rooms}}
          <Field
            @label="Room"
            @errors={{get this.fieldErrors "room_id"}}
            data-test-field="room_id"
            as |id|
          >
            <Select
              id={{id}}
              @options={{this.roomChoices}}
              @value={{this.roomId}}
              @onChange={{this.setRoom}}
              data-test-add-member-room
            />
          </Field>
        {{/if}}
        <Field @label="Role" as |id|>
          <Select
            id={{id}}
            @options={{this.roleChoices}}
            @value={{this.role}}
            @onChange={{this.setRole}}
            data-test-add-member-role
          />
        </Field>
        <IdDocumentFields
          @draft={{this.idDraft}}
          @onChange={{this.setIdDraft}}
          @label="+ ID front and back (optional)"
          @errors={{this.idErrors}}
        />
        {{#if this.refusal.message}}
          <FormError data-test-add-member-error>
            {{this.refusal.message}}
          </FormError>
        {{/if}}
        <Button type="submit" @size="lg" data-test-add-member-submit>Add member</Button>
      </Stack>
    </form>
  </template>
}
