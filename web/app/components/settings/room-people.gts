import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type RoomsService from '../../services/rooms';
import type { Room, Rooms } from '../../services/rooms';
import { formatDate } from '../../utils/dates';
import { fullText } from '../../utils/rooms';
import AddMemberForm from '../members/add-member-form';
import Avatar from '../ui/avatar';
import Button from '../ui/button';
import Dialog from '../ui/dialog';
import RoomPersonPicker, { type PickedPerson } from './room-person-picker';

interface RoomPeopleSignature {
  Args: {
    room: Room;
    /** Every room, for the Add a member form. */
    rooms: Rooms;
    /**
     * Someone was added, and saved: the rooms table the API answered. Only
     * the owner and managers add people; a member just looks.
     */
    onChanged?: (rooms: Rooms) => void;
  };
}

/** Who lives in a room and since when, and adding someone (B117 to B120). */
export default class RoomPeople extends Component<RoomPeopleSignature> {
  @service declare rooms: RoomsService;

  /** Whether the Add a member form is open, for a new person. */
  @tracked addingNew = false;

  get ids(): string[] {
    return this.args.room.people.map(({ membership_id }) => membership_id);
  }

  /** "Room B is full: 2 beds.", while it is. */
  get full(): string | null {
    return fullText(this.args.room);
  }

  @action
  async add({ member, on: day }: PickedPerson): Promise<void> {
    const { room, onChanged } = this.args;
    onChanged?.(await this.rooms.addPerson(room.id, member.id, day));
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
    {{#if @room.people.length}}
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
              <span class="text-muted">since
                {{formatDate person.since}}</span></span>
          </li>
        {{/each}}
      </ul>
    {{else}}
      <p class="text-sm text-muted">Nobody lives here now.</p>
    {{/if}}
    {{#if @onChanged}}
      {{#if this.full}}
        <p class="text-[13px] text-muted" data-test-room-full>{{this.full}}</p>
      {{else}}
        <RoomPersonPicker
          @without={{this.ids}}
          @onPicked={{this.add}}
          @onNew={{this.openNew}}
        />
      {{/if}}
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
