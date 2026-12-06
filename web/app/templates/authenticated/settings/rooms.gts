import type { TOC } from '@ember/component/template-only';
import RoomsPage from '../../../components/settings/rooms-page';
import type { RoomsModel } from '../../../routes/authenticated/settings/rooms';

const RoomsTemplate: TOC<{ Args: { model: RoomsModel } }> = <template>
  <RoomsPage @rooms={{@model.rooms}} @readOnly={{@model.readOnly}} />
</template>;

export default RoomsTemplate;
