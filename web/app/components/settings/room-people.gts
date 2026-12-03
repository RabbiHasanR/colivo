import type { TOC } from '@ember/component/template-only';
import type { Room } from '../../services/rooms';
import { formatDate } from '../../utils/dates';
import Avatar from '../ui/avatar';

/** Who lives in a room, and since when (B117). */
const RoomPeople: TOC<{ Args: { room: Room } }> = <template>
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
            <span class="text-muted">since {{formatDate person.since}}</span>
          </span>
        </li>
      {{/each}}
    </ul>
  {{else}}
    <p class="text-sm text-muted">Nobody lives here now.</p>
  {{/if}}
</template>;

export default RoomPeople;
