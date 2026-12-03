import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type RoomsService from '../../services/rooms';
import type { Room, RoomPerson, Rooms } from '../../services/rooms';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import { fullText, openMonths, stayText } from '../../utils/rooms';
import AddMemberForm from '../members/add-member-form';
import Avatar from '../ui/avatar';
import Button from '../ui/button';
import Dialog from '../ui/dialog';
import FormError from '../ui/form-error';
import RemovePersonDialog from './remove-person-dialog';
import RoomPersonPicker, { type PickedPerson } from './room-person-picker';

interface RoomPeopleSignature {
  Args: {
    room: Room;
    /** Every room: the months allowed, and for the Add a member form. */
    rooms: Rooms;
    /**
     * Someone was added or removed, and saved: the rooms table the API
     * answered. Only the owner and managers do that; a member just looks.
     */
    onChanged?: (rooms: Rooms) => void;
  };
}

/**
 * Who lives in a room, since when and until when, and who is coming; adding
 * and removing someone (B117 to B120, B124, B126).
 */
export default class RoomPeople extends Component<RoomPeopleSignature> {
  @service declare rooms: RoomsService;

  /** Whether the Add a member form is open, for a new person. */
  @tracked addingNew = false;
  /** Who is being removed (the dialog is open), by id, if anyone. */
  @tracked removingId: string | null = null;
  /** Why someone couldn't be kept in the room. */
  @tracked refusal: Refusal | null = null;

  get ids(): string[] {
    const { people, coming } = this.args.room;
    return [...people, ...coming].map(({ membership_id }) => membership_id);
  }

  get removing(): RoomPerson | undefined {
    const { people, coming } = this.args.room;
    return [...people, ...coming].find(
      ({ membership_id }) => membership_id === this.removingId,
    );
  }

  /** The months with a free bed (B125). */
  get months(): string[] {
    return openMonths(this.args.room, this.args.rooms.room_months);
  }

  /** "Room B is full: 2 beds.", while no month has one. */
  get full(): string | null {
    return fullText(this.args.room, this.args.rooms.room_months);
  }

  @action
  async add({ member, startsOn }: PickedPerson): Promise<void> {
    const { room, onChanged } = this.args;
    onChanged?.(await this.rooms.addPerson(room.id, member.id, startsOn));
  }

  @action askToRemove(person: RoomPerson): void {
    this.refusal = null;
    this.removingId = person.membership_id;
  }

  @action closeRemove(): void {
    this.removingId = null;
  }

  @action removed(rooms: Rooms): void {
    this.closeRemove();
    this.args.onChanged?.(rooms);
  }

  /** They stay after all: in the room from this month, as they are (B126). */
  @action
  async keep(person: RoomPerson): Promise<void> {
    const { room, rooms, onChanged } = this.args;
    this.refusal = null;
    try {
      onChanged?.(
        await this.rooms.addPerson(
          room.id,
          person.membership_id,
          rooms.room_months[0] ?? '',
        ),
      );
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
    }
  }

  @action openNew(): void {
    this.addingNew = true;
  }

  @action closeNew(): void {
    this.addingNew = false;
  }

  /** Their save answers only them: read the table for every share (B120). */
  @action
  async newAdded(): Promise<void> {
    const rooms = await this.rooms.list();
    this.closeNew();
    this.args.onChanged?.(rooms);
  }

  <template>
    {{#if this.ids.length}}
      <ul class="flex flex-col gap-2.5">
        {{#each @room.people key="membership_id" as |person|}}
          <li
            class="flex items-center gap-2.5 text-sm"
            data-test-person-row={{person.name}}
          >
            <Avatar @name={{person.name}} @photoUrl={{person.photo_url}} />
            <span class="min-w-0 break-words"><span
                class="font-medium"
              >{{person.name}}</span>
              <span class="text-muted">{{stayText person}}</span></span>
            {{#if @onChanged}}
              {{#if person.leaves_on}}
                <Button
                  @variant="link"
                  class="ms-auto"
                  aria-label="Keep {{person.name}} in {{@room.name}}"
                  data-test-keep-person={{person.name}}
                  {{on "click" (fn this.keep person)}}
                >Keep</Button>
              {{else}}
                <Button
                  @variant="danger-link"
                  class="ms-auto"
                  aria-label="Remove {{person.name}} from {{@room.name}}"
                  data-test-remove-person={{person.name}}
                  {{on "click" (fn this.askToRemove person)}}
                >Remove</Button>
              {{/if}}
            {{/if}}
          </li>
        {{/each}}
        {{#each @room.coming key="membership_id" as |person|}}
          <li
            class="flex items-center gap-2.5 text-sm"
            data-test-person-row={{person.name}}
          >
            <Avatar
              @name={{person.name}}
              @photoUrl={{person.photo_url}}
              @faded={{true}}
            />
            <span class="min-w-0 break-words"><span
                class="font-medium"
              >{{person.name}}</span>
              <span class="text-muted">{{stayText person true}}</span></span>
            {{#if @onChanged}}
              <Button
                @variant="danger-link"
                class="ms-auto"
                aria-label="Remove {{person.name}} from {{@room.name}}"
                data-test-remove-person={{person.name}}
                {{on "click" (fn this.askToRemove person)}}
              >Remove</Button>
            {{/if}}
          </li>
        {{/each}}
      </ul>
    {{else}}
      <p class="text-sm text-muted">Nobody lives here now.</p>
    {{/if}}
    {{#if this.refusal.message}}
      <FormError data-test-keep-error>{{this.refusal.message}}</FormError>
    {{/if}}
    {{#if @onChanged}}
      {{#if this.full}}
        <p class="text-[13px] text-muted" data-test-room-full>{{this.full}}</p>
      {{else}}
        <RoomPersonPicker
          @without={{this.ids}}
          @months={{this.months}}
          @onPicked={{this.add}}
          @onNew={{this.openNew}}
        />
      {{/if}}
    {{/if}}
    {{#if this.removing}}
      <RemovePersonDialog
        @room={{@room}}
        @rooms={{@rooms}}
        @person={{this.removing}}
        @onDone={{this.removed}}
        @onCancel={{this.closeRemove}}
      />
    {{/if}}
    {{#if this.addingNew}}
      <Dialog @title="Add a member" @onClose={{this.closeNew}}>
        <AddMemberForm
          @rooms={{@rooms}}
          @roomId={{@room.id}}
          @onAdded={{this.newAdded}}
        />
        <Button
          @variant="secondary"
          class="mt-2 w-full"
          data-test-new-person-cancel
          {{on "click" this.closeNew}}
        >Cancel</Button>
      </Dialog>
    {{/if}}
  </template>
}
