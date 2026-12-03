import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type { Member } from '../../services/members';
import type { Rooms } from '../../services/rooms';
import { roomsWithMembers, type RoomsToChoose } from '../../utils/rooms';
import { eq } from '../../utils/template';
import Card from '../ui/card';
import DeactivateDialog from './deactivate-dialog';
import EditMemberForm from './edit-member-form';
import MemberCard from './member-card';
import MemberHeader from './member-header';
import ReactivateDialog from './reactivate-dialog';

interface MemberPageSignature {
  Args: {
    /** The cached list, which every save's answer updates (B91). */
    members: Member[];
    rooms: Rooms;
    memberId: string;
    /** Shows the edit form instead of the details (B131). */
    editing?: boolean;
  };
}

/**
 * A member's own page for the owner and managers, opened from their row
 * (B130, B131; colivo-design/web/WebMemberDetail.html).
 */
export default class MemberPage extends Component<MemberPageSignature> {
  @service declare router: RouterService;

  /** Which dialog is open, if any. */
  @tracked dialog: 'deactivate' | 'reactivate' | null = null;

  get member(): Member | undefined {
    return this.args.members.find(({ id }) => id === this.args.memberId);
  }

  /** The rooms to choose from, full or not by who lives in them now. */
  get roomsToChoose(): RoomsToChoose {
    return roomsWithMembers(this.args.rooms, this.args.members);
  }

  /** Done with the form, saved or not; Back doesn't open it again. */
  @action showDetails(): void {
    this.router.replaceWith('authenticated.members.member', this.args.memberId);
  }

  /** A phone or email was saved: the form stays open, with the new one. */
  @action stay(): void {}

  @action askToDeactivate(): void {
    this.dialog = 'deactivate';
  }

  @action askToReactivate(): void {
    this.dialog = 'reactivate';
  }

  @action closeDialog(): void {
    this.dialog = null;
  }

  <template>
    {{#let this.member as |member|}}
      {{#if member}}
        <MemberHeader
          @name={{member.name}}
          @photoUrl={{member.photo_url}}
          @faded={{eq member.status "inactive"}}
        />
        {{#if @editing}}
          <Card
            class="flex w-full max-w-2xl min-w-0 flex-col gap-3 p-4"
            aria-labelledby="edit-member-title"
          >
            <h2
              id="edit-member-title"
              class="font-sans text-[17px] font-semibold"
            >Edit {{member.name}}</h2>
            <EditMemberForm
              @member={{member}}
              @rooms={{this.roomsToChoose}}
              @onSaved={{this.showDetails}}
              @onCancel={{this.showDetails}}
              @onContactChanged={{this.stay}}
            />
          </Card>
        {{else}}
          <MemberCard
            @member={{member}}
            @onDeactivate={{this.askToDeactivate}}
            @onReactivate={{this.askToReactivate}}
          />
        {{/if}}
        {{#if (eq this.dialog "deactivate")}}
          <DeactivateDialog
            @member={{member}}
            @onDone={{this.closeDialog}}
            @onCancel={{this.closeDialog}}
          />
        {{else if (eq this.dialog "reactivate")}}
          <ReactivateDialog
            @member={{member}}
            @onDone={{this.closeDialog}}
            @onCancel={{this.closeDialog}}
          />
        {{/if}}
      {{/if}}
    {{/let}}
  </template>
}
