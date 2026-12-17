import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type FundsService from '../../services/funds';
import type MealsService from '../../services/meals';
import type MembersService from '../../services/members';
import type SessionService from '../../services/session';
import { fundOf } from '../../utils/funds';
import AddGroceries from '../expenses/add-groceries';
import Card from '../ui/card';
import FormDialog from '../ui/form-dialog';

type Holders = Array<{ id: string; can_spend: string }>;

/**
 * Home's Quick actions (colivo-design/web/WebManagerHome.html): only Add
 * groceries in Phase 4, opening the Expenses form in a dialog (B43).
 */
export default class QuickActions extends Component {
  @service declare funds: FundsService;
  @service declare meals: MealsService;
  @service declare members: MembersService;
  @service declare session: SessionService;

  @tracked adding = false;

  /** Bought by's choices: read on opening, for the owner and managers (B2). */
  @tracked buyers: Array<{ id: string; name: string }> = [];

  /** Who holds the grocery fund's cash, for Paid from (B19). */
  get holders(): Holders {
    return fundOf(this.funds.shown, 'grocery')?.holders ?? [];
  }

  /** Who holds the home fund's cash (B33). */
  get homeHolders(): Holders {
    return fundOf(this.funds.shown, 'home')?.holders ?? [];
  }

  /** Who was given grocery money (B27). */
  get shoppers(): Holders {
    return fundOf(this.funds.shown, 'grocery')?.with_shoppers ?? [];
  }

  @action async open(): Promise<void> {
    if (this.session.isOwnerOrManager) {
      this.buyers = await this.members.current();
    }
    this.adding = true;
  }

  @action close(): void {
    this.adding = false;
  }

  /**
   * Saved: Home's stat cards read the month's meals again, which a confirmed
   * save marked stale; a waiting one changes nothing, so the cache answers
   * (B43).
   */
  @action async saved(): Promise<void> {
    this.adding = false;
    await this.meals.readMonth();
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
          @holders={{this.holders}}
          @homeHolders={{this.homeHolders}}
          @shoppers={{this.shoppers}}
          @onSaved={{this.saved}}
        />
      </FormDialog>
    {{/if}}
  </template>
}
