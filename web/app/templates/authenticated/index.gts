import Component from '@glimmer/component';
import { service } from '@ember/service';
import { LinkTo } from '@ember/routing';
import FundInOut from '../../components/funds/fund-in-out';
import HomeFundCard from '../../components/funds/home-fund-card';
import MoneyGivenCard from '../../components/funds/money-given-card';
import YouHoldCard from '../../components/funds/you-hold-card';
import EmptyState from '../../components/home/empty-state';
import NeedsYou from '../../components/home/needs-you';
import SetupChecklist from '../../components/home/setup-checklist';
import StatCard from '../../components/home/stat-card';
import Welcome from '../../components/home/welcome';
import MyMealsToday from '../../components/meals/my-meals-today';
import TodaysMeals from '../../components/meals/todays-meals';
import { buttonClasses } from '../../components/ui/button';
import type { HomeModel } from '../../routes/authenticated/index';
import type EntriesService from '../../services/entries';
import type MealsService from '../../services/meals';
import type { TodaysMeals as Today } from '../../services/meals';

/**
 * A home page (colivo-design/web/WebHomeEmpty.html). The numbers are empty
 * until their phases record them.
 */
export default class HomeTemplate extends Component<{
  Args: { model: HomeModel };
}> {
  @service declare entries: EntriesService;
  @service declare meals: MealsService;

  /** The wide column: my meals, today's meals, or the checklist. */
  get hasMain(): boolean {
    return Boolean(
      this.args.model.setup ||
      this.sharedToday ||
      this.meals.today?.my_membership_id,
    );
  }

  /**
   * Members' open change and away requests (B89, B16) and entries to
   * confirm (B3) wait for the owner or a manager; money put in waits for
   * the holder who got it (B18).
   */
  get needsYou(): boolean {
    const { requests, awayRequests } = this.meals;
    const forStaff = this.args.model.runsHome
      ? requests.length + awayRequests.length
      : 0;
    return forStaff + this.entries.waiting.length > 0;
  }

  /** Today's meals, once someone else lives here too (B9). */
  get sharedToday(): Today | null {
    const { today } = this.meals;
    return today && today.members.length > 1 ? today : null;
  }

  <template>
    <Welcome @me={{@model.me}} @month={{@model.month}} />
    <YouHoldCard @members={{@model.members}} />
    <HomeFundCard />
    <div class="flex flex-wrap gap-3">
      <StatCard
        @label="Home fund"
        @value="৳0"
        @note="No payments yet"
        @empty={{true}}
      />
      <StatCard
        @label="Cost per meal"
        @value="—"
        @note="Shows after the first groceries"
        @empty={{true}}
      />
      <StatCard
        @label="Groceries"
        @value="৳0"
        @note={{@model.month}}
        @empty={{true}}
      />
      <StatCard
        @label="Bills to pay"
        @value="৳0"
        @note="Add bills in settings"
        @empty={{true}}
      />
    </div>
    <div class="flex flex-wrap items-start gap-4">
      {{#if this.hasMain}}
        <div class="flex min-w-0 flex-[999_1_640px] flex-col gap-4">
          <FundInOut />
          <MyMealsToday />
          {{#if this.sharedToday}}
            <TodaysMeals
              @today={{this.sharedToday}}
              @canManage={{@model.runsHome}}
            />
          {{/if}}
          {{#if @model.setup}}
            <SetupChecklist @steps={{@model.setup.steps}} />
          {{/if}}
        </div>
      {{/if}}
      <div class="flex min-w-0 flex-[1_1_320px] flex-col gap-4">
        <MoneyGivenCard />
        {{#unless this.sharedToday}}
          <EmptyState
            @title="Today's meals"
            @reason="Only you so far. Add members and everyone's meals show here, with how many to cook for."
            data-test-empty-state="meals"
          >
            <:action>
              {{#if @model.runsHome}}
                <LinkTo
                  @route="authenticated.members"
                  class={{(buttonClasses)}}
                  data-test-add-members
                >Add members</LinkTo>
              {{/if}}
            </:action>
          </EmptyState>
        {{/unless}}
        {{#if this.needsYou}}
          <NeedsYou />
        {{else}}
          <EmptyState
            @title="All caught up"
            @reason="Payments to confirm and notices show here once members join."
            data-test-empty-state="inbox"
          />
        {{/if}}
      </div>
    </div>
  </template>
}
