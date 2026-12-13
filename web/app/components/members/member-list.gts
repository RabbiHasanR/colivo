import Component from '@glimmer/component';
import { action } from '@ember/object';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { planText } from '../../utils/rooms';
import type MembersService from '../../services/members';
import type { Member } from '../../services/members';
import type SessionService from '../../services/session';
import type { Me } from '../../services/session';
import { idTypeLabel } from '../../utils/id-documents';
import { canChangeStatus, canEditDetails } from '../../utils/members';
import { eq } from '../../utils/template';
import { roleLabel, roleTone } from '../../utils/roles';
import { onOwnControl } from '../../utils/rows';
import Button from '../ui/button';
import Tag from '../ui/tag';
import AwayUntilTag from './away-until-tag';
import ScrollBox from '../ui/scroll-box';
import MemberName from './member-name';
import RoleEditor from './role-editor';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-[11px] text-left whitespace-nowrap';

interface MemberListSignature {
  Args: {
    members: Member[];
    onDeactivate?: (member: Member) => void;
    onReactivate?: (member: Member) => void;
    onRoleChanged?: (member: Member) => void;
  };
}

/** Members & roles (colivo-design/web/WebMembers.html), one row each. */
export default class MemberList extends Component<MemberListSignature> {
  @service declare members: MembersService;
  @service declare router: RouterService;
  @service declare session: SessionService;

  /** Who is looking at the list: what they may do depends on their role. */
  get viewer(): Member | Me['membership'] | null {
    return this.session.me?.membership ?? null;
  }

  @action open(member: Member, event: Event): void {
    if (onOwnControl(event)) return;
    this.router.transitionTo('authenticated.members.member', member.id);
  }

  /** Their page, with the edit form open (B132). */
  @action edit(member: Member): void {
    this.members.editNext(member.id);
    this.router.transitionTo('authenticated.members.member', member.id);
  }

  <template>
    <ScrollBox>
      <table
        class="w-full border-collapse text-sm tabular-nums"
        data-test-member-list
      >
        <thead>
          <tr>
            <th scope="col" class={{HEAD}}>Name</th>
            <th scope="col" class={{HEAD}}>Phone</th>
            <th scope="col" class={{HEAD}}>Room</th>
            <th scope="col" class={{HEAD}}>Role</th>
            <th scope="col" class={{HEAD}}>Status</th>
            <th scope="col" class={{HEAD}}>ID</th>
            <th scope="col" class="{{HEAD}} text-right"><span
                class="sr-only"
              >Actions</span></th>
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
                <MemberName
                  @member={{member}}
                  @faded={{eq member.status "inactive"}}
                />
                <AwayUntilTag
                  class="ml-2 align-middle"
                  @until={{member.away_until}}
                />
              </th>
              <td class={{CELL}} data-test-member-phone>{{if
                  member.phone
                  member.phone
                  "—"
                }}</td>
              <td class={{CELL}} data-test-member-room-name>
                {{if member.room member.room.name "—"}}
                {{#let (planText member) as |plan|}}
                  {{#if plan}}
                    <span class="block text-xs text-muted">{{plan}}</span>
                  {{/if}}
                {{/let}}
              </td>
              <td class={{CELL}}><Tag @tone={{roleTone member.role}}>{{roleLabel
                    member.role
                  }}</Tag></td>
              <td class={{CELL}}><Tag
                  @tone={{if (eq member.status "active") "teal" "grey"}}
                >{{roleLabel member.status}}</Tag></td>
              <td class={{CELL}} data-test-member-id>
                {{#if member.id_document_type}}
                  {{idTypeLabel member.id_document_type}}
                  ✓
                {{else}}
                  <span class="text-owes">ID missing</span>
                {{/if}}
              </td>
              <td class="{{CELL}} text-right"><span
                  class="inline-flex justify-end gap-x-2"
                >
                  {{#if @onRoleChanged}}
                    {{! The owner's own role never changes (FR-63). }}
                    {{#if this.session.isOwner}}
                      {{#unless (eq member.role "owner")}}
                        <RoleEditor
                          @member={{member}}
                          @onChanged={{@onRoleChanged}}
                        />
                      {{/unless}}
                    {{/if}}
                  {{/if}}
                  {{#if (canEditDetails this.viewer member)}}
                    <Button
                      @variant="link"
                      aria-label="Edit {{member.name}}"
                      data-test-edit-member={{member.name}}
                      {{on "click" (fn this.edit member)}}
                    >Edit</Button>
                  {{/if}}
                  {{#if (eq member.status "active")}}
                    {{#if @onDeactivate}}
                      {{#if (canChangeStatus this.viewer member)}}
                        <Button
                          @variant="danger-link"
                          aria-label="Deactivate {{member.name}}"
                          data-test-deactivate={{member.name}}
                          {{on "click" (fn @onDeactivate member)}}
                        >Deactivate</Button>
                      {{/if}}
                    {{/if}}
                  {{else if @onReactivate}}
                    {{#if (canChangeStatus this.viewer member)}}
                      <Button
                        @variant="link"
                        aria-label="Reactivate {{member.name}}"
                        data-test-reactivate={{member.name}}
                        {{on "click" (fn @onReactivate member)}}
                      >Reactivate</Button>
                    {{/if}}
                  {{/if}}
                </span></td>
            </tr>
          {{/each}}
        </tbody>
      </table>
    </ScrollBox>
  </template>
}
