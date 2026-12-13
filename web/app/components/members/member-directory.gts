import Component from '@glimmer/component';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type { PublicMember } from '../../services/members';
import { formatDate } from '../../utils/dates';
import { roleLabel, roleTone } from '../../utils/roles';
import { onOwnControl } from '../../utils/rows';
import Card from '../ui/card';
import ScrollBox from '../ui/scroll-box';
import Tag from '../ui/tag';
import AwayUntilTag from './away-until-tag';
import MemberName from './member-name';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-[11px] text-left whitespace-nowrap';

/**
 * Members & roles as a member sees it (B80): the table of
 * colivo-design/web/WebMembers.html with only what everyone may know (their
 * phones too, Phase 3b), and nothing to change. The owner and managers get `members-page.gts`.
 */
export default class MemberDirectory extends Component<{
  Args: { members: PublicMember[] };
}> {
  @service declare router: RouterService;

  @action open(member: PublicMember, event: Event): void {
    if (onOwnControl(event)) return;
    this.router.transitionTo('authenticated.members.member', member.id);
  }

  <template>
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
              <th scope="col" class={{HEAD}}>Phone</th>
              <th scope="col" class={{HEAD}}>Room</th>
              <th scope="col" class={{HEAD}}>Role</th>
              <th scope="col" class={{HEAD}}>Joined</th>
            </tr>
          </thead>
          <tbody>
            {{#each @members as |member|}}
              {{! The name is the link, for keyboards and screen readers. }}
              {{! template-lint-disable no-invalid-interactive }}
              <tr
                class="cursor-pointer border-t border-divider hover:bg-page"
                data-test-member-row={{member.name}}
                {{on "click" (fn this.open member)}}
              >
                <th scope="row" class="{{CELL}} font-medium">
                  <MemberName @member={{member}} />
                  <AwayUntilTag
                    class="ml-2 align-middle"
                    @until={{member.away_until}}
                  />
                </th>
                <td class={{CELL}} data-test-cell data-test-member-phone>{{if
                    member.phone
                    member.phone
                    "—"
                  }}</td>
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
  </template>
}
