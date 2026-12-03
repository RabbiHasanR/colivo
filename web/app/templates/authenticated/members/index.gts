import type { TOC } from '@ember/component/template-only';
import MemberDirectory from '../../../components/members/member-directory';
import MembersPage from '../../../components/members/members-page';
import type { MembersModel } from '../../../routes/authenticated/members';

const MembersTemplate: TOC<{ Args: { model: MembersModel } }> = <template>
  {{#if @model.staff}}
    <MembersPage
      @members={{@model.staff.members}}
      @rooms={{@model.staff.rooms}}
    />
  {{else if @model.directory}}
    <MemberDirectory @members={{@model.directory}} />
  {{/if}}
</template>;

export default MembersTemplate;
