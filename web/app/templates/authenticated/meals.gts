import Component from '@glimmer/component';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type RouterService from '@ember/routing/router-service';
import MealGrid from '../../components/meals/meal-grid';
import Select, { type SelectOption } from '../../components/ui/select';
import type MealsService from '../../services/meals';
import type SessionService from '../../services/session';
import { formatMonth } from '../../utils/months';

/** The meal grid page (colivo-design/web/WebMeals.html). */
export default class MealsTemplate extends Component {
  @service declare meals: MealsService;
  @service declare router: RouterService;
  @service declare session: SessionService;

  /** The home's first month to next month (B14), as people read them. */
  get monthOptions(): SelectOption[] {
    return (this.meals.month?.months ?? []).map((value) => ({
      value,
      label: formatMonth(value),
    }));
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
    </header>
    {{#if this.meals.month}}
      <MealGrid
        @grid={{this.meals.month}}
        @canManage={{this.session.isOwnerOrManager}}
      />
    {{/if}}
  </template>
}
