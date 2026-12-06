import type { TOC } from '@ember/component/template-only';
import RoomPage from '../../../components/settings/room-page';
import type { RoomModel } from '../../../routes/authenticated/settings/room';

const RoomTemplate: TOC<{ Args: { model: RoomModel } }> = <template>
  <RoomPage
    @rooms={{@model.rooms}}
    @roomId={{@model.roomId}}
    @readOnly={{@model.readOnly}}
  />
</template>;

export default RoomTemplate;
