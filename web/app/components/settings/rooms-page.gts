import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { concat, fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { LinkTo } from '@ember/routing';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type RoomsService from '../../services/rooms';
import type { Room, Rooms } from '../../services/rooms';
import Button from '../ui/button';
import RemoveRoomDialog from './remove-room-dialog';
import RoomForm from './room-form';
import RoomPeople from './room-people';
import RoomPhotos from './room-photos';
import { formatTaka, gapText } from '../../utils/money';
import {
  eachPaysText,
  peopleText,
  rentBasisChangeText,
  shareText,
} from '../../utils/rooms';
import { onOwnControl } from '../../utils/rows';
import Notice from '../ui/notice';
import Card from '../ui/card';
import FormCard from '../ui/form-card';
import FormDialog from '../ui/form-dialog';
import ScrollBox from '../ui/scroll-box';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-[11px] text-left whitespace-nowrap';

interface RoomsPageSignature {
  Args: {
    rooms: Rooms;
    /** For members: the table, with nothing to change (B79). */
    readOnly?: boolean;
  };
}

/** Settings · Rooms (colivo-design/web/WebSetRooms.html). */
export default class RoomsPage extends Component<RoomsPageSignature> {
  @service declare rooms: RoomsService;
  @service declare router: RouterService;

  /** The table a save here answered; until then, the route's. */
  @tracked answered: Rooms | null = null;
  /** Whether the "Add a room" form is open. */
  @tracked adding = false;
  /** The room whose edit form is open, by id, if any. */
  @tracked editingId: string | null = null;
  /** The room being removed (the dialog is open), if any. */
  @tracked removing: Room | null = null;

  @action askToRemove(): void {
    this.removing = this.editing;
  }

  @action closeDialog(): void {
    this.removing = null;
  }

  /** The room being edited, as the table shows it now. */
  get editing(): Room | null {
    return this.shown.rooms.find(({ id }) => id === this.editingId) ?? null;
  }

  /** The room being edited, as a list of one: a new form for each room. */
  get editingList(): Room[] {
    return this.editing ? [this.editing] : [];
  }

  /** Open a room's form; its photo needs a link that still works (B100). */
  @action
  async edit(room: Room): Promise<void> {
    try {
      await this.rooms.renewPhotoLinks();
    } finally {
      this.adding = false;
      this.editingId = room.id;
    }
  }

  /** A click anywhere on a row opens the room, but for its own buttons. */
  @action open(room: Room, event: Event): void {
    if (onOwnControl(event)) return;
    this.router.transitionTo('authenticated.settings.room', room.id);
  }

  get shown(): Rooms {
    return this.answered ?? this.args.rooms;
  }

  /** Rent by room: the rent column and the gap make sense (BR-3). */
  get byRoom(): boolean {
    return this.shown.rent_basis === 'by_room';
  }

  @action startAdding(): void {
    this.editingId = null;
    this.adding = true;
  }

  /** Close the Add or Edit form without saving. */
  @action closeForm(): void {
    this.adding = false;
    this.editingId = null;
  }

  /** Show the table the API answered: someone was added to a room. */
  @action show(rooms: Rooms): void {
    this.answered = rooms;
  }

  /** A room was added, changed or removed: its form is done too. */
  @action saved(rooms: Rooms): void {
    this.closeForm();
    this.closeDialog();
    this.show(rooms);
  }

  <template>
    <header class="flex flex-col gap-1">
      <p class="text-[13px] text-muted">Home settings · rooms, beds and rent per
        room</p>
      <h1 class="text-3xl font-semibold">Rooms</h1>
    </header>
    <div class="flex min-w-0 flex-col gap-4">
      {{#if this.shown.rent_basis_change}}
        <Notice
          @tone="success"
          role="status"
          data-test-rent-basis-change
        >{{rentBasisChangeText this.shown.rent_basis_change}}</Notice>
      {{/if}}
      <Card
        class="overflow-hidden"
        aria-labelledby="rooms-title"
        data-test-rooms-page
      >
        <div
          class="flex flex-wrap items-center justify-between gap-3 px-4 pt-4 pb-1"
        >
          <h2
            id="rooms-title"
            class="font-sans text-[17px] font-semibold"
          >Rooms</h2>
          {{#unless @readOnly}}
            <Button
              @variant="outline"
              data-test-add-room
              {{on "click" this.startAdding}}
            >+ Add a room</Button>
          {{/unless}}
        </div>
        {{#unless this.byRoom}}
          <p class="px-4 pb-1 text-[13px] text-muted" data-test-rooms-share>
            {{#if this.shown.share}}
              {{shareText this.shown}}
            {{else if this.shown.landlord_rent}}
              Each pays —. Nobody has a room yet.
            {{else if @readOnly}}
              Each pays —. The landlord's rent isn't set yet.
            {{else}}
              Each pays —. Set the landlord's rent on
              <LinkTo
                @route="authenticated.settings.home"
                class="text-primary underline"
              >Home &amp; landlord</LinkTo>.
            {{/if}}
          </p>
        {{/unless}}
        <ScrollBox>
          <table class="w-full border-collapse text-sm tabular-nums">
            <thead>
              <tr>
                <th scope="col" class={{HEAD}}>Room</th>
                <th scope="col" class={{HEAD}}>People</th>
                <th
                  scope="col"
                  class="{{HEAD}} text-right"
                  data-test-rooms-beds-head
                >Beds</th>
                {{#if this.byRoom}}
                  <th scope="col" class="{{HEAD}} text-right">Rent</th>
                {{/if}}
                <th scope="col" class="{{HEAD}} text-right">Each pays</th>
                {{#unless @readOnly}}
                  <th scope="col" class={{HEAD}}><span
                      class="sr-only"
                    >Actions</span></th>
                {{/unless}}
              </tr>
            </thead>
            <tbody>
              {{#each this.shown.rooms as |room|}}
                {{! The name is the link, for keyboards and screen readers. }}
                {{! template-lint-disable no-invalid-interactive }}
                <tr
                  class="cursor-pointer border-t border-divider hover:bg-page"
                  data-test-room-row={{room.name}}
                  {{on "click" (fn this.open room)}}
                >
                  <th scope="row" class="{{CELL}} font-medium"><LinkTo
                      @route="authenticated.settings.room"
                      @model={{room.id}}
                      class="hover:text-primary hover:underline"
                      data-test-open-room={{room.name}}
                    >{{room.name}}<span
                        aria-hidden="true"
                        class="ms-1.5 text-muted"
                      >›</span></LinkTo></th>
                  <td class={{CELL}} data-test-room-people>{{peopleText
                      room
                    }}</td>
                  <td
                    class="{{CELL}} text-right"
                    data-test-room-row-beds
                  >{{room.beds}}</td>
                  {{#if this.byRoom}}
                    <td
                      class="{{CELL}} text-right"
                      data-test-room-row-rent
                    >{{formatTaka room.rent}}</td>
                  {{/if}}
                  <td
                    class="{{CELL}} text-right"
                    data-test-room-each-pays
                  >{{eachPaysText room.each_pays}}</td>
                  {{#unless @readOnly}}
                    <td class="{{CELL}} text-right">
                      <Button
                        @variant="secondary"
                        aria-label="Edit {{room.name}}"
                        data-test-edit-room={{room.name}}
                        {{on "click" (fn this.edit room)}}
                      >Edit</Button>
                    </td>
                  {{/unless}}
                </tr>
              {{/each}}
            </tbody>
            <tfoot>
              <tr class="border-t border-line font-semibold">
                <th scope="row" class={{CELL}}>All rooms</th>
                <td
                  class={{CELL}}
                  data-test-rooms-total-people
                >{{this.shown.people}}</td>
                <td class={{CELL}}></td>
                {{#if this.byRoom}}
                  <td
                    class="{{CELL}} text-right"
                    data-test-rooms-total-rent
                  >{{formatTaka this.shown.rent_total}}</td>
                  <td class="{{CELL}} text-right" data-test-rooms-gap>{{gapText
                      this.shown.rent_gap
                    }}</td>
                {{else}}
                  <td class={{CELL}}></td>
                {{/if}}
                {{#unless @readOnly}}<td class={{CELL}}></td>{{/unless}}
              </tr>
            </tfoot>
          </table>
        </ScrollBox>
      </Card>
      {{#unless @readOnly}}
        {{#each this.editingList key="id" as |room|}}
          <FormCard
            @title={{concat "Edit " room.name}}
            @onCancel={{this.closeForm}}
            data-test-room-form-title
          >
            <RoomForm
              @room={{room}}
              @rentBasis={{this.shown.rent_basis}}
              @onSaved={{this.saved}}
              @onAdd={{this.startAdding}}
              @onRemove={{this.askToRemove}}
            >
              <RoomPhotos
                @room={{room}}
                @most={{this.shown.room_photos_max}}
                @canChange={{true}}
              />
              <div class="flex flex-col gap-2">
                <span class="text-xs text-muted">People</span>
                <RoomPeople
                  @room={{room}}
                  @rooms={{this.shown}}
                  @onChanged={{this.show}}
                />
              </div>
            </RoomForm>
          </FormCard>
        {{/each}}
      {{/unless}}
    </div>
    {{#if this.adding}}
      <FormDialog
        class="max-w-2xl!"
        @title="Add a room"
        @onClose={{this.closeForm}}
      >
        <RoomForm
          @rentBasis={{this.shown.rent_basis}}
          @photosMax={{this.shown.room_photos_max}}
          @months={{this.shown.room_months}}
          @onSaved={{this.saved}}
        />
      </FormDialog>
    {{/if}}
    {{#if this.removing}}
      <RemoveRoomDialog
        @room={{this.removing}}
        @onDone={{this.saved}}
        @onCancel={{this.closeDialog}}
      />
    {{/if}}
  </template>
}
