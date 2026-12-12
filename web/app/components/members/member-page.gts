import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import type Owner from '@ember/owner';
import { concat } from '@ember/helper';
import { service } from '@ember/service';
import type { AwayDay } from '../../services/meals';
import type MembersService from '../../services/members';
import type { Member, Stays } from '../../services/members';
import type SessionService from '../../services/session';
import { canEditDetails } from '../../utils/members';
import { eq } from '../../utils/template';
import FormCard from '../ui/form-card';
import AwayDaysCard from './away-days-card';
import DeactivateDialog from './deactivate-dialog';
import EditMemberForm from './edit-member-form';
import MemberCard from './member-card';
import MemberHeader from './member-header';
import ReactivateDialog from './reactivate-dialog';
import StaysCard from './stays-card';

interface MemberPageSignature {
  Args: {
    /** The cached list, which every save's answer updates (B91). */
    members: Member[];
    memberId: string;
    /** Their stays, as the route read them (B4). */
    stays?: Stays;
    /** Their away days, as the route read them (B11). */
    away?: AwayDay[];
  };
}

/**
 * A member's own page for the owner and managers, opened from their row
 * (B130, B132; colivo-design/web/WebMemberDetail.html): their details, or the
 * form over them.
 */
export default class MemberPage extends Component<MemberPageSignature> {
  @service declare members: MembersService;
  @service declare session: SessionService;

  /** Whether the form is open: at once when Edit in the table led here. */
  @tracked editing = false;

  /** Which dialog is open, if any. */
  @tracked dialog: 'deactivate' | 'reactivate' | null = null;

  /** Their stays, read again after their status changed here. */
  @tracked readAgain: Stays | null = null;

  constructor(owner: Owner, args: MemberPageSignature['Args']) {
    super(owner, args);
    this.editing = this.members.takeEditing(args.memberId);
  }

  get member(): Member | undefined {
    return this.args.members.find(({ id }) => id === this.args.memberId);
  }

  get canEdit(): boolean {
    const viewer = this.session.me?.membership ?? null;
    return this.member !== undefined && canEditDetails(viewer, this.member);
  }

  get showsForm(): boolean {
    return this.editing && this.canEdit;
  }

  @action edit(): void {
    this.editing = true;
  }

  /** Done with the form, saved or not. */
  @action showDetails(): void {
    this.editing = false;
  }

  @action askToDeactivate(): void {
    this.dialog = 'deactivate';
  }

  @action askToReactivate(): void {
    this.dialog = 'reactivate';
  }

  @action closeDialog(): void {
    this.dialog = null;
  }

  /** Their away days, when read: none is still a card, to add some (B11). */
  get away(): { list: AwayDay[] } | null {
    return this.args.away ? { list: this.args.away } : null;
  }

  get stays(): Stays | undefined {
    return this.readAgain ?? this.args.stays;
  }

  /** Deactivated or back: their stays changed, so the card reads them. */
  @action
  async statusChanged(): Promise<void> {
    this.dialog = null;
    if (this.args.stays) {
      this.readAgain = await this.members.stays(this.args.memberId);
    }
  }

  <template>
    {{#let this.member as |member|}}
      {{#if member}}
        <MemberHeader
          @member={{member}}
          @faded={{eq member.status "inactive"}}
          @canChange={{this.canEdit}}
        />
        {{#if this.showsForm}}
          <FormCard
            @title={{concat "Edit " member.name}}
            @onCancel={{this.showDetails}}
          >
            <EditMemberForm @member={{member}} @onSaved={{this.showDetails}} />
          </FormCard>
        {{else}}
          <MemberCard
            @member={{member}}
            @onEdit={{if this.canEdit this.edit}}
            @onDeactivate={{this.askToDeactivate}}
            @onReactivate={{this.askToReactivate}}
          />
        {{/if}}
        {{#if this.stays}}
          <StaysCard @member={{member}} @stays={{this.stays}} />
        {{/if}}
        {{#if this.away}}
          <AwayDaysCard @member={{member}} @away={{this.away.list}} />
        {{/if}}
        {{#if (eq this.dialog "deactivate")}}
          <DeactivateDialog
            @member={{member}}
            @onDone={{this.statusChanged}}
            @onCancel={{this.closeDialog}}
          />
        {{else if (eq this.dialog "reactivate")}}
          <ReactivateDialog
            @member={{member}}
            @onDone={{this.statusChanged}}
            @onCancel={{this.closeDialog}}
          />
        {{/if}}
      {{/if}}
    {{/let}}
  </template>
}
