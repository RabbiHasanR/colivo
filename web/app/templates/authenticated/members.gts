import type { TOC } from '@ember/component/template-only';
import MembersPage from '../../components/members/members-page';
import type { Member } from '../../services/members';
import type { Rooms } from '../../services/rooms';

const MembersTemplate: TOC<{
  Args: { model: { members: Member[]; rooms: Rooms } };
}> = <template>
  <MembersPage @members={{@model.members}} @rooms={{@model.rooms}} />
</template>;

export default MembersTemplate;
