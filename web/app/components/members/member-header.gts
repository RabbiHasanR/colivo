import Component from '@glimmer/component';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type MembersService from '../../services/members';
import type { Member, PublicMember } from '../../services/members';
import PersonPhoto from '../files/person-photo';
import PageHeader from '../ui/page-header';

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
export default class MemberHeader extends Component<MemberHeaderSignature> {
  @service declare members: MembersService;

  @action renewLink(): Promise<void> {
    return this.members.renewPhotoLinks();
  }

  @action setPhoto(attachmentId: string | null): Promise<Member> {
    return this.members.setPhoto(this.args.member.id, attachmentId);
  }

  <template>
    <PageHeader
      @title={{@member.name}}
      @back="Members"
      @route="authenticated.members"
      data-test-back-to-members
    >
      <PersonPhoto
        @name={{@member.name}}
        @photoUrl={{@member.photo_url}}
        @purpose="profile_photo"
        @faded={{@faded}}
        @onShow={{this.renewLink}}
        @onChange={{if @canChange this.setPhoto}}
      />
    </PageHeader>
  </template>
}
