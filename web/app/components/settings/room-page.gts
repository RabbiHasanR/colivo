import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { concat } from '@ember/helper';
import { LinkTo } from '@ember/routing';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type { Room, Rooms } from '../../services/rooms';
import Card from '../ui/card';
import FormCard from '../ui/form-card';
import RemoveRoomDialog from './remove-room-dialog';
import RoomCard from './room-card';
import RoomForm from './room-form';
import RoomPeople from './room-people';

interface RoomPageSignature {
  Args: {
    /** The rooms table, which has every room in full. */
    rooms: Rooms;
    roomId: string;
    /** For members: nothing to change. */
    readOnly?: boolean;
  };
}

/**
 * One room's own page, opened from its row on Rooms (B117, B118): no design
 * has one, so it looks like Home & landlord's cards.
 */
export default class RoomPage extends Component<RoomPageSignature> {
  @service declare router: RouterService;

  /** The table a save here answered; until then, the route's. */
  @tracked answered: Rooms | null = null;
  @tracked editing = false;
  /** Whether the Remove room dialog is open. */
  @tracked removing = false;

  get shown(): Rooms {
    return this.answered ?? this.args.rooms;
  }

  /** None once someone else removed it and the table was read again. */
  get room(): Room | undefined {
    return this.shown.rooms.find(({ id }) => id === this.args.roomId);
  }

  @action edit(): void {
    this.editing = true;
  }

  @action closeForm(): void {
    this.editing = false;
  }

  @action askToRemove(): void {
    this.removing = true;
  }

  @action closeDialog(): void {
    this.removing = false;
  }

  @action show(rooms: Rooms): void {
    this.answered = rooms;
  }

  @action saved(rooms: Rooms): void {
    this.show(rooms);
    this.closeForm();
  }

  @action removed(): void {
    this.router.transitionTo('authenticated.settings.rooms');
  }

  <template>
    <header class="flex flex-col gap-1">
      <p class="text-[13px] text-muted">
        <LinkTo
          @route="authenticated.settings.rooms"
          class="-my-3 inline-flex min-h-touch items-center text-primary hover:text-primary-hover"
          data-test-back-to-rooms
        >‹ Rooms</LinkTo>
      </p>
      <h1 class="text-3xl font-semibold break-words">{{if
          this.room
          this.room.name
          "This room was removed"
        }}</h1>
    </header>
    {{#if this.room}}
      {{#if this.editing}}
        <FormCard
          @title={{concat "Edit " this.room.name}}
          @onCancel={{this.closeForm}}
          data-test-room-form-title
        >
          <RoomForm
            @room={{this.room}}
            @rentBasis={{this.shown.rent_basis}}
            @onSaved={{this.saved}}
            @onRemove={{this.askToRemove}}
          />
        </FormCard>
      {{else}}
        <RoomCard
          @room={{this.room}}
          @rooms={{this.shown}}
          @onEdit={{unless @readOnly this.edit}}
        />
      {{/if}}
      <Card
        class="flex min-w-0 flex-col gap-3 p-4"
        aria-labelledby="room-people-title"
      >
        <h2
          id="room-people-title"
          class="font-sans text-[17px] font-semibold"
        >People</h2>
        <RoomPeople
          @room={{this.room}}
          @rooms={{this.shown}}
          @onChanged={{unless @readOnly this.show}}
        />
      </Card>
      {{#if this.removing}}
        <RemoveRoomDialog
          @room={{this.room}}
          @onDone={{this.removed}}
          @onCancel={{this.closeDialog}}
        />
      {{/if}}
    {{/if}}
  </template>
}
