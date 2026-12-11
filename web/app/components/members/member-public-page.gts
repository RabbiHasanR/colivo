import Component from '@glimmer/component';
import type { PublicMember } from '../../services/members';
import { formatDate } from '../../utils/dates';
import { roleLabel } from '../../utils/roles';
import Card from '../ui/card';
import Fact from '../ui/fact';
import MemberHeader from './member-header';

interface MemberPublicPageSignature {
  Args: { members: PublicMember[]; memberId: string };
}

/**
 * A member's page as another member sees it (B130): only what everyone may
 * know (B80; their phone and email too, Phase 3b), and nothing to change.
 */
export default class MemberPublicPage extends Component<MemberPublicPageSignature> {
  get member(): PublicMember | undefined {
    return this.args.members.find(({ id }) => id === this.args.memberId);
  }

  get joinedOn(): string {
    return formatDate(this.member?.joined_on) || "Doesn't live here";
  }

  <template>
    {{#let this.member as |member|}}
      {{#if member}}
        <MemberHeader @member={{member}} />
        <Card
          class="flex min-w-0 flex-col gap-3 p-4"
          aria-labelledby="member-card-title"
        >
          <h2
            id="member-card-title"
            class="font-sans text-[17px] font-semibold"
          >Member</h2>
          <dl class="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <Fact @label="Phone" @value={{member.phone}} />
            <Fact @label="Email" @value={{member.email}} />
            <Fact
              @label="Room"
              @value={{if member.room member.room.name "No room"}}
            />
            <Fact @label="Role" @value={{roleLabel member.role}} />
            <Fact @label="Joined on" @value={{this.joinedOn}} />
          </dl>
        </Card>
      {{/if}}
    {{/let}}
  </template>
}
