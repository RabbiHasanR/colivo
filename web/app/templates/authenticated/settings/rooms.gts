import type { TOC } from '@ember/component/template-only';
import RoomsPage from '../../../components/settings/rooms-page';
import type { Rooms } from '../../../services/rooms';

const RoomsTemplate: TOC<{ Args: { model: Rooms } }> = <template>
  <RoomsPage @rooms={{@model}} />
</template>;

export default RoomsTemplate;
