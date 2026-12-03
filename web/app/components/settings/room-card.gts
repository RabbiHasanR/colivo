import type { TOC } from '@ember/component/template-only';
import { on } from '@ember/modifier';
import type { Room, Rooms } from '../../services/rooms';
import { formatTaka } from '../../utils/money';
import { bedsText, eachPaysText } from '../../utils/rooms';
import { eq } from '../../utils/template';
import Button from '../ui/button';
import Card from '../ui/card';
import Fact from '../ui/fact';
import RoomPhotos from './room-photos';

interface RoomCardSignature {
  Args: {
    room: Room;
    rooms: Rooms;
    /** Shows Edit, and lets photos be changed: the owner and managers. */
    onEdit?: () => void;
  };
}

/** A room's facts and photos on its own page, as text (B117). */
const RoomCard: TOC<RoomCardSignature> = <template>
  <Card
    class="flex min-w-0 flex-col gap-3 p-4"
    aria-labelledby="room-card-title"
    data-test-room-card
  >
    <div class="flex min-h-touch items-center justify-between gap-3">
      <h2 id="room-card-title" class="font-sans text-[17px] font-semibold">The
        room</h2>
      {{#if @onEdit}}
        <Button
          @variant="secondary"
          aria-label="Edit {{@room.name}}"
          data-test-edit-this-room
          {{on "click" @onEdit}}
        >Edit</Button>
      {{/if}}
    </div>
    <dl class="grid grid-cols-1 gap-3 sm:grid-cols-3">
      <Fact @label="Beds" @value={{bedsText @room @rooms.room_months}} />
      {{! Under Everyone equally a room's own rent is nobody's share. }}
      {{#if (eq @rooms.rent_basis "by_room")}}
        <Fact @label="Rent" @value={{formatTaka @room.rent}} />
      {{/if}}
      <Fact @label="Each pays" @value={{eachPaysText @room.each_pays}} />
    </dl>
    <RoomPhotos
      @room={{@room}}
      @most={{@rooms.room_photos_max}}
      @canChange={{if @onEdit true false}}
    />
  </Card>
</template>;

export default RoomCard;
