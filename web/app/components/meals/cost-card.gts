import type { TOC } from '@ember/component/template-only';
import type { MealMonth } from '../../services/meals';
import { mealCount } from '../../utils/meals';

/**
 * Live cost per meal on the Meals page (colivo-design/web/WebMeals.html).
 * Until groceries are recorded (Phase 4) it shows "—" with the month's
 * billable meals (B25).
 */
const CostCard: TOC<{ Args: { grid: MealMonth } }> = <template>
  <section
    class="flex flex-col gap-1 rounded-2xl bg-primary p-4 text-white"
    data-test-cost-card
  >
    <span class="text-xs opacity-85">Live cost per meal</span>
    <span
      class="font-display text-[28px] font-semibold"
      data-test-cost-per-meal
    >—</span>
    <span class="text-xs opacity-90" data-test-cost-note>Shows after the first
      groceries</span>
    <span class="text-xs opacity-90" data-test-cost-meals>{{mealCount
        @grid.billable_meals
      }}
      billable meals</span>
    <span class="text-xs opacity-85">Confirmed sessions only · home guests are
      not billable</span>
  </section>
</template>;

export default CostCard;
