import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type RoomsService from '../../services/rooms';
import type { Room, Rooms } from '../../services/rooms';
import Button from '../ui/button';
import RemoveRoomDialog from './remove-room-dialog';
import RoomForm from './room-form';
import SettingsSections from './settings-sections';
import { formatTaka, gapText } from '../../utils/money';
import { peopleText } from '../../utils/rooms';
import Card from '../ui/card';
import ScrollBox from '../ui/scroll-box';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-[11px] text-left whitespace-nowrap';

interface RoomsPageSignature {
  Args: { rooms: Rooms };
}

function eachPays(amount: string | null | undefined): string {
  return amount ? formatTaka(amount) : '—';
}

/** Settings · Rooms (colivo-design/web/WebSetRooms.html). */
export default class RoomsPage extends Component<RoomsPageSignature> {
  @service declare rooms: RoomsService;

  /** The list read again after a change; until then, the route's. */
  @tracked reloaded: Rooms | null = null;
  /** Whether the "Add a room" form is open. */
  @tracked adding = false;
  /** The room whose edit form is open, if any. */
  @tracked editing: Room | null = null;
  /** The room being removed (the dialog is open), if any. */
  @tracked removing: Room | null = null;

  @action askToRemove(): void {
    this.removing = this.editing;
  }

  @action closeDialog(): void {
    this.removing = null;
  }

  /** The room being edited, as a list of one: a new form for each room. */
  get editingList(): Room[] {
    return this.editing ? [this.editing] : [];
  }

  @action edit(room: Room): void {
    this.adding = false;
    this.editing = room;
  }

  get shown(): Rooms {
    return this.reloaded ?? this.args.rooms;
  }

  @action startAdding(): void {
    this.editing = null;
    this.adding = true;
  }

  @action
  async reload(): Promise<void> {
    this.adding = false;
    this.editing = null;
    this.removing = null;
    this.reloaded = await this.rooms.list();
  }

  <template>
    <header class="flex flex-col gap-1">
      <p class="text-[13px] text-muted">Home settings · rooms, beds and rent per
        room</p>
      <h1 class="text-3xl font-semibold">Rooms</h1>
    </header>
    <div class="flex flex-wrap items-start gap-4">
      <div class="flex min-w-0 flex-[999_1_560px] flex-col gap-4">
        <Card
          class="overflow-hidden"
          aria-labelledby="rooms-title"
          data-test-rooms-page
        >
          <h2
            id="rooms-title"
            class="px-4 pt-4 pb-1 font-sans text-[17px] font-semibold"
          >Rooms</h2>
          <ScrollBox>
            <table class="w-full border-collapse text-sm tabular-nums">
              <thead>
                <tr>
                  <th scope="col" class={{HEAD}}>Room</th>
                  <th scope="col" class={{HEAD}}>People</th>
                  <th scope="col" class="{{HEAD}} text-right">Rent</th>
                  <th scope="col" class="{{HEAD}} text-right">Each pays</th>
                  <th scope="col" class={{HEAD}}><span
                      class="sr-only"
                    >Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {{#each this.shown.rooms as |room|}}
                  <tr
                    class="border-t border-divider"
                    data-test-room-row={{room.name}}
                  >
                    <th
                      scope="row"
                      class="{{CELL}} font-medium"
                    >{{room.name}}</th>
                    <td class={{CELL}} data-test-room-people>{{peopleText
                        room
                      }}</td>
                    <td
                      class="{{CELL}} text-right"
                      data-test-room-row-rent
                    >{{formatTaka room.rent}}</td>
                    <td
                      class="{{CELL}} text-right"
                      data-test-room-each-pays
                    >{{eachPays room.each_pays}}</td>
                    <td class="{{CELL}} text-right">
                      <Button
                        @variant="secondary"
                        aria-label="Edit {{room.name}}"
                        data-test-edit-room={{room.name}}
                        {{on "click" (fn this.edit room)}}
                      >Edit</Button>
                    </td>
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
                  <td
                    class="{{CELL}} text-right"
                    data-test-rooms-total-rent
                  >{{formatTaka this.shown.rent_total}}</td>
                  <td class="{{CELL}} text-right" data-test-rooms-gap>{{gapText
                      this.shown.rent_gap
                    }}</td>
                  <td class={{CELL}}></td>
                </tr>
              </tfoot>
            </table>
          </ScrollBox>
        </Card>
        {{#each this.editingList key="id" as |room|}}
          <Card
            class="flex flex-col gap-3 p-4"
            aria-labelledby="edit-room-title"
          >
            <h2
              id="edit-room-title"
              class="font-sans text-[17px] font-semibold"
              data-test-room-form-title
            >Edit {{room.name}}</h2>
            <RoomForm
              @room={{room}}
              @onSaved={{this.reload}}
              @onAdd={{this.startAdding}}
              @onRemove={{this.askToRemove}}
            />
          </Card>
        {{else}}
          {{#if this.adding}}
            <Card
              class="flex flex-col gap-3 p-4"
              aria-labelledby="add-room-title"
            >
              <h2
                id="add-room-title"
                class="font-sans text-[17px] font-semibold"
                data-test-room-form-title
              >Add a room</h2>
              <RoomForm @onSaved={{this.reload}} />
            </Card>
          {{else}}
            <Button
              @variant="outline"
              class="self-start"
              data-test-add-room
              {{on "click" this.startAdding}}
            >+ Add a room</Button>
          {{/if}}
        {{/each}}
      </div>
      <SettingsSections class="min-w-0 flex-[1_1_280px]" />
    </div>
    {{#if this.removing}}
      <RemoveRoomDialog
        @room={{this.removing}}
        @onDone={{this.reload}}
        @onCancel={{this.closeDialog}}
      />
    {{/if}}
  </template>
}
