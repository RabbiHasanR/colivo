import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { EntriesMonth } from '../../services/entries';
import type MembersService from '../../services/members';
import type SessionService from '../../services/session';
import AddGroceries from '../expenses/add-groceries';
import Card from '../ui/card';
import FormDialog from '../ui/form-dialog';

/**
 * Home's Quick actions (colivo-design/web/WebManagerHome.html): Add
 * groceries, opening the Expenses form in a dialog (B43), for the owner
 * and managers Record payment (Phase 5 B6), and Bills to pay (Phase 5 B13).
 */
export default class QuickActions extends Component {
  @service declare entries: EntriesService;
  @service declare members: MembersService;
  @service declare session: SessionService;

  @tracked adding = false;

  /** Bought by's choices: read on opening, for everyone (B2; Phase 5 B31). */
  @tracked buyers: Array<{ id: string; name: string }> = [];

  /** What each member can spend, for Paid from: read on opening (B60). */
  @tracked spendableBy: EntriesMonth['spendable_by'] = [];

  @action async open(): Promise<void> {
    [this.spendableBy, this.buyers] = await Promise.all([
      this.entries.spendableBy(),
      // Anyone records groceries someone else bought (Phase 5 B31).
      this.members.current(),
    ]);
    this.adding = true;
  }

  @action close(): void {
    this.adding = false;
  }

  <template>
    <Card aria-label="Quick actions" data-test-quick-actions>
      <h2 class="px-4 pt-3.5 pb-1.5 text-base font-semibold">Quick actions</h2>
      <div class="grid grid-cols-2 gap-2 px-4 pb-4">
        <button
          type="button"
          class="min-h-11 rounded-field bg-primary-tint px-2 text-[13px] font-semibold text-primary"
          data-test-quick-add-groceries
          {{on "click" this.open}}
        >Add groceries</button>
        {{#if this.session.isOwnerOrManager}}
          <LinkTo
            @route="authenticated.expenses.payments"
            class="inline-flex min-h-11 items-center justify-center rounded-field bg-primary-tint px-2 text-[13px] font-semibold text-primary"
            data-test-quick-record-payment
          >Record payment</LinkTo>
        {{/if}}
        <LinkTo
          @route="authenticated.bills-to-pay"
          class="inline-flex min-h-11 items-center justify-center rounded-field bg-primary-tint px-2 text-[13px] font-semibold text-primary"
          data-test-quick-bills-to-pay
        >Bills to pay</LinkTo>
      </div>
    </Card>
    {{#if this.adding}}
      <FormDialog
        @title="Add groceries"
        @onClose={{this.close}}
        data-test-add-groceries-dialog
      >
        <AddGroceries
          @members={{this.buyers}}
          @spendableBy={{this.spendableBy}}
          @onSaved={{this.close}}
        />
      </FormDialog>
    {{/if}}
  </template>
}
