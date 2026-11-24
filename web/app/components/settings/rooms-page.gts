import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type RoomsService from '../../services/rooms';
import type { Rooms } from '../../services/rooms';
import Button from '../ui/button';
import RoomForm from './room-form';
import { formatTaka } from '../../utils/money';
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

  get shown(): Rooms {
    return this.reloaded ?? this.args.rooms;
  }

  @action startAdding(): void {
    this.adding = true;
  }

  @action
  async reload(): Promise<void> {
    this.adding = false;
    this.reloaded = await this.rooms.list();
  }

  <template>
    <Card class="overflow-hidden" data-test-rooms-page>
      <ScrollBox>
        <table class="w-full border-collapse text-sm tabular-nums">
          <thead>
            <tr>
              <th scope="col" class={{HEAD}}>Room</th>
              <th scope="col" class={{HEAD}}>People</th>
              <th scope="col" class="{{HEAD}} text-right">Rent</th>
              <th scope="col" class="{{HEAD}} text-right">Each pays</th>
            </tr>
          </thead>
          <tbody>
            {{#each this.shown.rooms as |room|}}
              <tr
                class="border-t border-divider"
                data-test-room-row={{room.name}}
              >
                <th scope="row" class="{{CELL}} font-medium">{{room.name}}</th>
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
              <td class={{CELL}}></td>
            </tr>
          </tfoot>
        </table>
      </ScrollBox>
    </Card>
    {{#if this.adding}}
      <Card class="flex flex-col gap-3 p-4" aria-labelledby="room-form-title">
        <h2 id="room-form-title" class="font-sans text-base font-semibold">Add a
          room</h2>
        <RoomForm @onSaved={{this.reload}} />
      </Card>
    {{else}}
      <Button
        @variant="outline"
        data-test-add-room
        {{on "click" this.startAdding}}
      >+ Add a room</Button>
    {{/if}}
  </template>
}
