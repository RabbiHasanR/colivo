import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type MembersService from '../../services/members';
import type { IdDocument, Member } from '../../services/members';
import type SessionService from '../../services/session';
import { formatDate } from '../../utils/dates';
import { canChangeStatus } from '../../utils/members';
import { roleLabel } from '../../utils/roles';
import type RoomsService from '../../services/rooms';
import type { Rooms } from '../../services/rooms';
import { planText, sharesEqually } from '../../utils/rooms';
import { eq } from '../../utils/template';
import IdDocumentRow from '../profile/id-document-row';
import Button, { buttonClasses } from '../ui/button';
import Card from '../ui/card';
import Fact from '../ui/fact';
import FormDialog from '../ui/form-dialog';
import IdDocumentEditor from './id-document-editor';
import RentShareEditor from './rent-share-editor';
import RoleEditor from './role-editor';
import RoomEditor from './room-editor';

interface MemberCardSignature {
  Args: {
    member: Member;
    /** Edits them, and lets their room and ID be changed: who may. */
    onEdit?: () => void;
    onDeactivate: (member: Member) => void;
    onReactivate: (member: Member) => void;
  };
}

function nothing(): void {}

/**
 * A member's details as text, for the owner and managers (B130), with what
 * the viewer may do (colivo-design/web/WebMemberDetail.html → Member). The
 * room and the ID are changed here, each in a popup (B135).
 */
export default class MemberCard extends Component<MemberCardSignature> {
  @service declare members: MembersService;
  @service declare rooms: RoomsService;
  @service declare session: SessionService;

  /** The rooms to choose from, while the Change room popup is open. */
  @tracked changingRoom: Rooms | null = null;
  @tracked changingId = false;

  get viewer(): NonNullable<SessionService['me']>['membership'] | null {
    return this.session.me?.membership ?? null;
  }

  /** An owner who only runs the home has no join date. */
  get joinedOn(): string {
    return formatDate(this.args.member.joined_on) || "Doesn't live here";
  }

  get room(): string {
    const { room, shares_rent } = this.args.member;
    if (room) return room.name;
    return shares_rent ? 'No room · shares the rent' : 'No room';
  }

  /** Only someone living in the home now has a room to change (B89). */
  get canChangeRoom(): boolean {
    return Boolean(this.args.onEdit && this.args.member.move_from);
  }

  /** The owner includes someone with no room in an equal share (B128). */
  get canShareRent(): boolean {
    return (
      this.session.isOwner &&
      !this.args.member.room &&
      this.changingRoom !== null &&
      sharesEqually(this.changingRoom)
    );
  }

  /** The owner changes roles, but never their own (FR-63). */
  get canChangeRole(): boolean {
    return this.session.isOwner && this.args.member.role !== 'owner';
  }

  /** The popup needs the rooms: read them unless they are fresh (B136). */
  @action
  async changeRoom(): Promise<void> {
    this.changingRoom = await this.rooms.list();
  }

  @action changeId(): void {
    this.changingId = true;
  }

  @action closeChange(): void {
    this.changingRoom = null;
    this.changingId = false;
  }

  /** Their ID, read when View is pressed (B94). */
  @action viewId(): Promise<IdDocument | null> {
    return this.members.idDocument(this.args.member.id);
  }

  <template>
    <Card
      class="flex min-w-0 flex-col gap-3 p-4"
      aria-labelledby="member-card-title"
      data-test-member-card
    >
      <div class="flex min-h-touch items-center justify-between gap-3">
        <h2
          id="member-card-title"
          class="font-sans text-[17px] font-semibold"
        >Member</h2>
        {{#if @onEdit}}
          <Button
            @variant="secondary"
            aria-label="Edit {{@member.name}}"
            data-test-edit-this-member
            {{on "click" @onEdit}}
          >Edit</Button>
        {{/if}}
      </div>
      <dl class="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <Fact @label="Phone" @value={{@member.phone}} />
        <Fact @label="Email" @value={{@member.email}} />
        <Fact @label="Joined on" @value={{this.joinedOn}} />
        <Fact @label="Room" @value={{this.room}}>
          {{#if @member.room}}
            <LinkTo
              @route="authenticated.settings.room"
              @model={{@member.room.id}}
              class="{{buttonClasses 'link'}} -my-2.5"
              data-test-open-room
            >Open ›</LinkTo>
          {{/if}}
          {{#if this.canChangeRoom}}
            <Button
              @variant="link"
              class="-my-2.5"
              data-test-change-room
              {{on "click" this.changeRoom}}
            >Change room</Button>
          {{/if}}
          {{#let (planText @member) as |plan|}}
            {{#if plan}}
              <span
                class="basis-full text-xs text-muted"
                data-test-member-plan
              >{{plan}}</span>
            {{/if}}
          {{/let}}
        </Fact>
        <Fact @label="Role" @value={{roleLabel @member.role}} />
        <Fact @label="Status" @value={{roleLabel @member.status}} />
        {{#unless @member.id_document_type}}
          <Fact @label="ID document" @value="ID missing">
            {{#if @onEdit}}
              <Button
                @variant="link"
                class="-my-2.5"
                data-test-change-id
                {{on "click" this.changeId}}
              >Add ID</Button>
            {{/if}}
          </Fact>
        {{/unless}}
      </dl>
      {{#if @member.id_document_type}}
        <IdDocumentRow
          @type={{@member.id_document_type}}
          @onView={{this.viewId}}
          @whose="{{@member.name}}'s"
        >
          {{#if @onEdit}}
            <Button
              @variant="link"
              data-test-change-id
              {{on "click" this.changeId}}
            >Change ID</Button>
          {{/if}}
        </IdDocumentRow>
      {{/if}}
      <div class="flex flex-wrap items-center gap-x-4 gap-y-2 empty:hidden">
        {{#if (canChangeStatus this.viewer @member)}}
          {{#if (eq @member.status "active")}}
            <Button
              @variant="danger-outline"
              data-test-deactivate={{@member.name}}
              {{on "click" (fn @onDeactivate @member)}}
            >Deactivate</Button>
          {{else}}
            <Button
              @variant="outline"
              data-test-reactivate={{@member.name}}
              {{on "click" (fn @onReactivate @member)}}
            >Reactivate</Button>
          {{/if}}
        {{/if}}
        {{#if this.canChangeRole}}
          <RoleEditor @member={{@member}} @onChanged={{nothing}} />
        {{/if}}
      </div>
    </Card>
    {{#if this.changingRoom}}
      <FormDialog
        @title="{{@member.name}}'s room"
        @closeLabel="Close"
        @onClose={{this.closeChange}}
      >
        <RoomEditor
          @member={{@member}}
          @rooms={{this.changingRoom}}
          @onMoved={{this.closeChange}}
        />
        {{#if this.canShareRent}}
          <RentShareEditor class="mt-2" @member={{@member}} />
        {{/if}}
      </FormDialog>
    {{else if this.changingId}}
      <FormDialog
        @title="{{@member.name}}'s ID document"
        @closeLabel="Close"
        @onClose={{this.closeChange}}
      >
        <IdDocumentEditor @member={{@member}} @onSaved={{this.closeChange}} />
      </FormDialog>
    {{/if}}
  </template>
}
