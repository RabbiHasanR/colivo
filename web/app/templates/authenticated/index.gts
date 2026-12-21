import Component from '@glimmer/component';
import { array } from '@ember/helper';
import { service } from '@ember/service';
import { LinkTo } from '@ember/routing';
import FundInOut from '../../components/funds/fund-in-out';
import HomeFundCard from '../../components/funds/home-fund-card';
import MoneyGivenCard from '../../components/funds/money-given-card';
import YouHoldCard from '../../components/funds/you-hold-card';
import EmptyState from '../../components/home/empty-state';
import HomeStats from '../../components/home/home-stats';
import NeedsYou from '../../components/home/needs-you';
import QuickActions from '../../components/home/quick-actions';
import YourEntries from '../../components/home/your-entries';
import SetupChecklist from '../../components/home/setup-checklist';
import Welcome from '../../components/home/welcome';
import MyMealsToday from '../../components/meals/my-meals-today';
import TodaysMeals from '../../components/meals/todays-meals';
import { buttonClasses } from '../../components/ui/button';
import LoadingCard from '../../components/ui/loading-card';
import type { HomeModel } from '../../routes/authenticated/index';
import type CurrentHomeService from '../../services/current-home';
import type EntriesService from '../../services/entries';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import type HomeSummaryService from '../../services/home-summary';
import type { HomeSummary } from '../../services/home-summary';
import type MealsService from '../../services/meals';
import type { TodaysMeals as Today } from '../../services/meals';

/**
 * A home page (colivo-design/web/WebHomeEmpty.html). The page shows at once
 * and each card reads what it shows (B63), only what this person sees (B64).
 */
export default class HomeTemplate extends Component<{
  Args: { model: HomeModel };
}> {
  @service declare currentHome: CurrentHomeService;
  @service declare entries: EntriesService;
  @service declare funds: FundsService;
  @service declare homeSummary: HomeSummaryService;
  @service declare meals: MealsService;

  readSummary = () => this.homeSummary.read();
  showSummary = (summary: HomeSummary) => this.homeSummary.show(summary);
  readFunds = () => this.funds.list();
  showFunds = (funds: Fund[]) => this.funds.show(funds);
  readToday = () => this.meals.readToday();
  readSetup = () => this.currentHome.loadSetup();
  readUpdates = () => this.entries.readUpdates();

  /**
   * What waits for me: entries to confirm (B3, B18), and members' change and
   * away requests for the owner and managers (B89, B16).
   */
  readWaiting = () =>
    Promise.all([
      this.entries.readWaiting(),
      ...(this.args.model.runsHome
        ? [this.meals.readRequests(), this.meals.readAwayRequests()]
        : []),
    ]);

  /** The checklist is for the owner and managers, until setup is done (B65). */
  get needsSetup(): boolean {
    const { me, runsHome } = this.args.model;
    return runsHome && !me.home.setup_done;
  }

  /** The wide column: my meals, today's meals (or reading them), or the checklist. */
  get hasMain(): boolean {
    const { today } = this.meals;
    return Boolean(
      this.needsSetup || !today || this.sharedToday || today.my_membership_id,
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

  /** Today's meals are read, and only I live here. */
  get onlyMe(): boolean {
    return Boolean(this.meals.today && !this.sharedToday);
  }

  <template>
    {{! Home opened again (another home, another role) reads its cards again. }}
    {{#each (array @model) key="@identity" as |model|}}
      <Welcome @me={{model.me}} @month={{model.month}} />
      {{! The owner's and managers' Home designs have no fund cards. }}
      {{#unless model.runsHome}}
        <LoadingCard
          @title="Funds you hold"
          @load={{this.readFunds}}
          @show={{this.showFunds}}
        >
          <:loading></:loading>
          <:default>
            <YouHoldCard />
            <HomeFundCard />
          </:default>
        </LoadingCard>
      {{/unless}}
      <LoadingCard
        @title="This month"
        @load={{this.readSummary}}
        @show={{this.showSummary}}
      >
        <:loading>
          <HomeStats @month={{model.month}} @loading={{true}} />
        </:loading>
        <:default><HomeStats @month={{model.month}} /></:default>
      </LoadingCard>
      <div class="flex flex-wrap items-start gap-4">
        {{#if this.hasMain}}
          <div class="flex min-w-0 flex-[999_1_640px] flex-col gap-4">
            {{#unless model.runsHome}}
              <FundInOut />
            {{/unless}}
            <LoadingCard @title="Today's meals" @load={{this.readToday}}>
              <MyMealsToday />
              {{#if this.sharedToday}}
                <TodaysMeals
                  @today={{this.sharedToday}}
                  @canManage={{model.runsHome}}
                />
              {{/if}}
            </LoadingCard>
            {{#if this.needsSetup}}
              <LoadingCard
                @title="Set up your home"
                @load={{this.readSetup}}
                as |setup|
              >
                <SetupChecklist @steps={{setup.steps}} />
              </LoadingCard>
            {{/if}}
          </div>
        {{/if}}
        <div class="flex min-w-0 flex-[1_1_320px] flex-col gap-4">
          {{#unless model.runsHome}}
            <MoneyGivenCard />
          {{/unless}}
          {{#if this.onlyMe}}
            <EmptyState
              @title="Today's meals"
              @reason="Only you so far. Add members and everyone's meals show here, with how many to cook for."
              data-test-empty-state="meals"
            >
              <:action>
                {{#if model.runsHome}}
                  <LinkTo
                    @route="authenticated.members"
                    class={{(buttonClasses)}}
                    data-test-add-members
                  >Add members</LinkTo>
                {{/if}}
              </:action>
            </EmptyState>
          {{/if}}
          <LoadingCard @title="Needs you" @load={{this.readWaiting}}>
            {{#if this.needsYou}}
              <NeedsYou @runsHome={{model.runsHome}} />
            {{else}}
              <EmptyState
                @title="All caught up"
                @reason="Payments to confirm and notices show here once members join."
                data-test-empty-state="inbox"
              />
            {{/if}}
          </LoadingCard>
          <LoadingCard @title="Your entries" @load={{this.readUpdates}}>
            <:loading></:loading>
            <:default><YourEntries /></:default>
          </LoadingCard>
          <QuickActions />
        </div>
      </div>
    {{/each}}
  </template>
}
