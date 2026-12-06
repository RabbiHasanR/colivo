import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type RoomsService from '../../services/rooms';
import type { Room, RoomPerson, Rooms } from '../../services/rooms';
import type SessionService from '../../services/session';
import { formatMonth } from '../../utils/months';
import { sharesEqually } from '../../utils/rooms';
import Checkbox from '../ui/checkbox';
import ConfirmDialog from '../ui/confirm-dialog';
import MonthSelect from '../ui/month-select';

interface RemovePersonDialogSignature {
  Args: {
    room: Room;
    /** Someone living in it, or with a plan to. */
    person: RoomPerson;
    /** Every room: the months allowed, and how the rent is shared. */
    rooms: Rooms;
    /** Removed: the whole rooms table, as the API answers. */
    onDone: (rooms: Rooms) => void;
    onCancel: () => void;
  };
}

/**
 * Take someone out of a room from a month (B126): they stay a member of the
 * home. Someone who is only coming loses the plan.
 */
export default class RemovePersonDialog extends Component<RemovePersonDialogSignature> {
  @service declare rooms: RoomsService;
  @service declare session: SessionService;

  @tracked startsOn = this.args.rooms.room_months[0] ?? '';
  /** Whether they go on sharing the rent with no room (B128). */
  @tracked sharesRent = false;

  get coming(): boolean {
    return this.args.room.coming.includes(this.args.person);
  }

  /** Only the owner includes someone, and only in an equal share. */
  get canShare(): boolean {
    return this.session.isOwner && sharesEqually(this.args.rooms);
  }

  @action setStartsOn(month: string): void {
    this.startsOn = month;
  }

  @action setSharesRent(checked: boolean): void {
    this.sharesRent = checked;
  }

  @action
  async remove(): Promise<void> {
    const { room, person, onDone } = this.args;
    onDone(
      await this.rooms.removePerson(room.id, person.membership_id, {
        starts_on: this.coming ? person.since : this.startsOn,
        shares_rent: this.sharesRent,
      }),
    );
  }

  <template>
    <ConfirmDialog
      @title="Remove {{@person.name}} from {{@room.name}}?"
      @confirm="Remove"
      @onConfirm={{this.remove}}
      @onCancel={{@onCancel}}
      data-test-remove-person-dialog
    >
      {{#if this.coming}}
        <p class="text-sm leading-normal text-muted">They were to move in from
          {{formatMonth @person.since}}. They stay where they are now.</p>
      {{else}}
        <p class="text-sm leading-normal text-muted">They stay a member of the
          home, in no room.
          {{#unless this.sharesRent}}They share no rent or bills.{{/unless}}</p>
        <MonthSelect
          @months={{@rooms.room_months}}
          @value={{this.startsOn}}
          @onChange={{this.setStartsOn}}
          data-test-leave-from
        />
        {{#if this.canShare}}
          <Checkbox
            @checked={{this.sharesRent}}
            @onChange={{this.setSharesRent}}
            data-test-go-on-sharing
          >Still shares the rent</Checkbox>
        {{/if}}
      {{/if}}
    </ConfirmDialog>
  </template>
}
