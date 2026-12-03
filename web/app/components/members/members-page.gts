import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type SessionService from '../../services/session';
import type { Member } from '../../services/members';
import type RoomsService from '../../services/rooms';
import type { Rooms } from '../../services/rooms';
import { byName } from '../../utils/names';
import Button from '../ui/button';
import FormCard from '../ui/form-card';
import AddMemberForm from './add-member-form';
import DeactivateDialog from './deactivate-dialog';
import MemberTabs from './member-tabs';
import ReactivateDialog from './reactivate-dialog';

interface MembersPageSignature {
  Args: {
    members: Member[];
  };
}

/**
 * Members & roles (colivo-design/web/WebMembers.html): the list, and the add
 * form once its button is pressed (B129). A row opens the member's own page.
 */
export default class MembersPage extends Component<MembersPageSignature> {
  @service declare rooms: RoomsService;
  @service declare session: SessionService;

  /** The rooms to choose from, while the "Add a member" form is open. */
  @tracked adding: Rooms | null = null;
  /** The member being deactivated (the dialog is open), if any. */
  @tracked deactivating: Member | null = null;
  /** The member being reactivated (the dialog is open), if any. */
  @tracked reactivating: Member | null = null;

  /** The cached list, which every save's answer updates (B91). */
  get shown(): Member[] {
    return byName(this.args.members);
  }

  /** The form needs the rooms: read them unless they are fresh (B136). */
  @action
  async startAdding(): Promise<void> {
    this.adding = await this.rooms.list();
  }

  @action stopAdding(): void {
    this.adding = null;
  }

  @action askToDeactivate(member: Member): void {
    this.deactivating = member;
  }

  @action askToReactivate(member: Member): void {
    this.reactivating = member;
  }

  @action closeDialogs(): void {
    this.deactivating = null;
    this.reactivating = null;
  }

  <template>
    <header class="flex flex-wrap items-end justify-between gap-3">
      <div class="flex flex-col gap-1">
        <p class="text-[13px] text-muted">{{if
            this.session.isOwner
            "You're the owner"
            "You're a manager"
          }}</p>
        <h1 class="text-3xl font-semibold">Members &amp; roles</h1>
      </div>
      {{#unless this.adding}}
        <Button
          @variant="outline"
          data-test-add-member
          {{on "click" this.startAdding}}
        >+ Add a member</Button>
      {{/unless}}
    </header>
    <div class="flex flex-wrap items-start gap-4">
      <div class="flex min-w-0 flex-[999_1_640px] flex-col gap-4">
        <MemberTabs
          @members={{this.shown}}
          @onDeactivate={{this.askToDeactivate}}
          @onReactivate={{this.askToReactivate}}
          @onRoleChanged={{this.closeDialogs}}
        />
      </div>
      {{#if this.adding}}
        {{! Above the list until there is room beside it. }}
        <div
          class="order-first flex min-w-0 flex-[1_1_340px] flex-col gap-4 min-[1360px]:order-none"
        >
          <FormCard @title="Add a member" @onCancel={{this.stopAdding}}>
            <AddMemberForm
              @rooms={{this.adding}}
              @onAdded={{this.stopAdding}}
            />
          </FormCard>
        </div>
      {{/if}}
    </div>
    {{#if this.deactivating}}
      <DeactivateDialog
        @member={{this.deactivating}}
        @onDone={{this.closeDialogs}}
        @onCancel={{this.closeDialogs}}
      />
    {{/if}}
    {{#if this.reactivating}}
      <ReactivateDialog
        @member={{this.reactivating}}
        @onDone={{this.closeDialogs}}
        @onCancel={{this.closeDialogs}}
      />
    {{/if}}
  </template>
}
