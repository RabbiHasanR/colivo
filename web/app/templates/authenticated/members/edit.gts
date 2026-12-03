import type { TOC } from '@ember/component/template-only';
import MemberPage from '../../../components/members/member-page';
import type { MemberModel } from '../../../routes/authenticated/members/member';

const EditMemberTemplate: TOC<{ Args: { model: MemberModel } }> = <template>
  {{#if @model.staff}}
    <MemberPage
      @members={{@model.staff.members}}
      @rooms={{@model.staff.rooms}}
      @memberId={{@model.memberId}}
      @editing={{true}}
    />
  {{/if}}
</template>;

export default EditMemberTemplate;
