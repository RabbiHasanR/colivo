import type { TOC } from '@ember/component/template-only';
import { LinkTo } from '@ember/routing';
import type { PublicMember } from '../../services/members';
import MemberPhoto from './member-photo';

interface MemberHeaderSignature {
  Args: {
    member: Pick<PublicMember, 'id' | 'name' | 'photo_url'>;
    /** Someone who no longer lives in the home (grey). */
    faded?: boolean;
    /** Lets their photo be changed. */
    canChange?: boolean;
  };
}

/** The top of a member's page: back to Members, their photo and name (B130). */
const MemberHeader: TOC<MemberHeaderSignature> = <template>
  <header class="flex flex-col gap-2">
    <p class="text-[13px]">
      <LinkTo
        @route="authenticated.members"
        class="-my-3 inline-flex min-h-touch items-center text-primary hover:text-primary-hover"
        data-test-back-to-members
      >‹ Members</LinkTo>
    </p>
    <div class="flex min-w-0 items-center gap-3.5">
      <MemberPhoto
        @member={{@member}}
        @faded={{@faded}}
        @canChange={{@canChange}}
      />
      <h1
        class="min-w-0 text-3xl font-semibold break-words"
      >{{@member.name}}</h1>
    </div>
  </header>
</template>;

export default MemberHeader;
