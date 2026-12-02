import type { TOC } from '@ember/component/template-only';
import type { PublicMember } from '../../services/members';
import { formatDate } from '../../utils/dates';
import { roleLabel, roleTone } from '../../utils/roles';
import Avatar from '../ui/avatar';
import Card from '../ui/card';
import ScrollBox from '../ui/scroll-box';
import Tag from '../ui/tag';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-[11px] text-left whitespace-nowrap';

/**
 * Members & roles as a member sees it (B80): the table of
 * colivo-design/web/WebMembers.html with only what everyone may know, and
 * nothing to change. The owner and managers get `members-page.gts`.
 */
const MemberDirectory: TOC<{ Args: { members: PublicMember[] } }> = <template>
  <header class="flex flex-col gap-1">
    <p class="text-[13px] text-muted">Home settings · who lives here and what
      they do</p>
    <h1 class="text-3xl font-semibold">Members &amp; roles</h1>
  </header>
  <Card
    class="flex min-w-0 flex-col"
    aria-labelledby="member-directory-title"
    data-test-member-directory
  >
    <h2
      id="member-directory-title"
      class="px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold"
    >Current members</h2>
    <ScrollBox>
      <table class="w-full border-collapse text-sm tabular-nums">
        <thead>
          <tr>
            <th scope="col" class={{HEAD}}>Name</th>
            <th scope="col" class={{HEAD}}>Room</th>
            <th scope="col" class={{HEAD}}>Role</th>
            <th scope="col" class={{HEAD}}>Joined</th>
          </tr>
        </thead>
        <tbody>
          {{#each @members as |member|}}
            <tr
              class="border-t border-divider"
              data-test-member-row={{member.name}}
            >
              <th scope="row" class="{{CELL}} font-medium">
                <span class="inline-flex items-center gap-2.5">
                  <Avatar
                    @name={{member.name}}
                    @photoUrl={{member.photo_url}}
                  />
                  {{member.name}}
                </span>
              </th>
              <td class={{CELL}} data-test-cell>{{if
                  member.room
                  member.room.name
                  "—"
                }}</td>
              <td class={{CELL}} data-test-cell><Tag
                  @tone={{roleTone member.role}}
                >{{roleLabel member.role}}</Tag></td>
              <td class={{CELL}} data-test-cell>{{if
                  member.joined_on
                  (formatDate member.joined_on)
                  "—"
                }}</td>
            </tr>
          {{/each}}
        </tbody>
      </table>
    </ScrollBox>
  </Card>
</template>;

export default MemberDirectory;
