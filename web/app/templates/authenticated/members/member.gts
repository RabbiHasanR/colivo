import type { TOC } from '@ember/component/template-only';
import MemberPage from '../../../components/members/member-page';
import MemberPublicPage from '../../../components/members/member-public-page';
import type { MemberModel } from '../../../routes/authenticated/members/member';

const MemberTemplate: TOC<{ Args: { model: MemberModel } }> = <template>
  {{#if @model.staff}}
    <MemberPage
      @members={{@model.staff}}
      @memberId={{@model.memberId}}
      @stays={{@model.stays}}
      @away={{@model.away}}
    />
  {{else if @model.directory}}
    <MemberPublicPage
      @members={{@model.directory}}
      @memberId={{@model.memberId}}
    />
  {{/if}}
</template>;

export default MemberTemplate;
