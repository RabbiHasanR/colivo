import type { TOC } from '@ember/component/template-only';
import { LinkTo } from '@ember/routing';
import type { PublicMember } from '../../services/members';
import Avatar from '../ui/avatar';

interface MemberNameSignature {
  Args: {
    member: Pick<PublicMember, 'id' | 'name' | 'photo_url'>;
    faded?: boolean;
  };
}

/** A member's photo and name in a table, linked to their page (B130). */
const MemberName: TOC<MemberNameSignature> = <template>
  <LinkTo
    @route="authenticated.members.member"
    @model={{@member.id}}
    class="inline-flex items-center gap-2.5 align-middle hover:text-primary hover:underline"
    data-test-open-member={{@member.name}}
  >
    <Avatar
      @name={{@member.name}}
      @photoUrl={{@member.photo_url}}
      @faded={{@faded}}
    />
    <span>{{@member.name}}<span
        aria-hidden="true"
        class="ms-1.5 text-muted"
      >›</span></span>
  </LinkTo>
</template>;

export default MemberName;
