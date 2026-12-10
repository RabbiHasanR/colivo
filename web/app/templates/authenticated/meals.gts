import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type RouterService from '@ember/routing/router-service';
import ByMember from '../../components/meals/by-member';
import ChangeRequests from '../../components/meals/change-requests';
import ConfirmToday from '../../components/meals/confirm-today';
import CostCard from '../../components/meals/cost-card';
import MealGrid from '../../components/meals/meal-grid';
import MealsNote from '../../components/meals/meals-note';
import PlanDaysDialog from '../../components/meals/plan-days-dialog';
import TodayCard from '../../components/meals/today-card';
import Button from '../../components/ui/button';
import Select, { type SelectOption } from '../../components/ui/select';
import type MealsService from '../../services/meals';
import type SessionService from '../../services/session';
import { formatMonth } from '../../utils/months';

/** The meal grid page (colivo-design/web/WebMeals.html). */
export default class MealsTemplate extends Component {
  @service declare meals: MealsService;
  @service declare router: RouterService;
  @service declare session: SessionService;

  /** Plan days is open (B77). */
  @tracked planning = false;

  /** The home's first month to this month (B14, B73), as people read them. */
  get monthOptions(): SelectOption[] {
    return (this.meals.month?.months ?? []).map((value) => ({
      value,
      label: formatMonth(value),
    }));
  }

  /** A member's own locked cells ask to change; staff change them (B86). */
  get askerId(): string | undefined {
    if (this.session.isOwnerOrManager) return undefined;
    return this.meals.today?.my_membership_id ?? undefined;
  }

  @action plan(open: boolean): void {
    this.planning = open;
  }

  @action
  chooseMonth(month: string): void {
    void this.router.transitionTo('authenticated.meals', {
      queryParams: { month },
    });
  }

  <template>
    <header class="flex flex-wrap items-end justify-between gap-3">
      <div class="flex flex-col gap-1">
        <p class="text-[13px] text-muted">Click any cell to change it · own
          meals in steps of 0.5 · guests counted separately (1+1 = own + guest)</p>
        <h1 class="text-3xl font-semibold">Meals</h1>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        {{#if this.meals.month}}
          <Select
            aria-label="Month"
            class="h-10! w-auto! text-sm! font-medium"
            @options={{this.monthOptions}}
            @value={{this.meals.month.month}}
            @onChange={{this.chooseMonth}}
            data-test-meal-month
          />
        {{/if}}
        {{#if this.meals.today}}
          <Button
            @variant="outline"
            data-test-plan-days
            {{on "click" (fn this.plan true)}}
          >Plan days</Button>
          {{#if this.session.isOwnerOrManager}}
            <ConfirmToday @today={{this.meals.today}} />
          {{/if}}
        {{/if}}
      </div>
    </header>
    {{#if this.planning}}
      {{#if this.meals.today}}
        <PlanDaysDialog
          @sessions={{this.meals.today.sessions}}
          @today={{this.meals.today.date}}
          @lastDay={{this.meals.today.last_day}}
          @canManage={{this.session.isOwnerOrManager}}
          @members={{this.meals.today.members}}
          @onClose={{fn this.plan false}}
        />
      {{/if}}
    {{/if}}
    <div class="flex flex-wrap items-start gap-4">
      {{#if this.meals.month}}
        {{! The grid asks for its table's width: the side cards go under it when it doesn't fit beside them (B90). }}
        <div class="flex min-w-0 flex-[999_1_auto] flex-col gap-4">
          <MealGrid
            @grid={{this.meals.month}}
            @canManage={{this.session.isOwnerOrManager}}
            @askerId={{this.askerId}}
            @requests={{this.meals.requests}}
          />
        </div>
      {{/if}}
      <aside
        class="flex min-w-0 flex-[1_1_300px] flex-col gap-4"
        data-test-meals-side
      >
        {{#if this.meals.month}}
          <CostCard @grid={{this.meals.month}} />
        {{/if}}
        {{#if this.meals.today}}
          <TodayCard
            @today={{this.meals.today}}
            @canManage={{this.session.isOwnerOrManager}}
          />
        {{/if}}
        {{#if this.session.isOwnerOrManager}}
          <ChangeRequests />
        {{/if}}
        {{#if this.meals.month}}
          <ByMember @grid={{this.meals.month}} />
          <MealsNote @sessions={{this.meals.month.sessions}} />
        {{/if}}
      </aside>
    </div>
  </template>
}
