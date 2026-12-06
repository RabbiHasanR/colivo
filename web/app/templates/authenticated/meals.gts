import Component from '@glimmer/component';
import { service } from '@ember/service';
import MealGrid from '../../components/meals/meal-grid';
import type MealsService from '../../services/meals';

/** The meal grid page (colivo-design/web/WebMeals.html). */
export default class MealsTemplate extends Component {
  @service declare meals: MealsService;

  <template>
    <header class="flex flex-col gap-1">
      <p class="text-[13px] text-muted">Click any cell to change it · own meals
        in steps of 0.5 · guests counted separately (1+1 = own + guest)</p>
      <h1 class="text-3xl font-semibold">Meals</h1>
    </header>
    {{#if this.meals.month}}
      <MealGrid @grid={{this.meals.month}} />
    {{/if}}
  </template>
}
