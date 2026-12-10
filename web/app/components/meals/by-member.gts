import type { TOC } from '@ember/component/template-only';
import type { MealMonth } from '../../services/meals';
import { mealCount } from '../../utils/meals';
import Card from '../ui/card';

const HEAD = 'px-3.5 py-2.5 text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-[11px] whitespace-nowrap';

/**
 * By member on the Meals page (colivo-design/web/WebMeals.html): each
 * member's billable meals in the month and the home's, as the API counted
 * them (B23). The Cost column waits for groceries (Phase 4).
 */
const ByMember: TOC<{ Args: { grid: MealMonth } }> = <template>
  <Card class="flex min-w-0 flex-col" data-test-by-member>
    <h2 class="px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold">By member</h2>
    <table class="w-full border-collapse text-sm tabular-nums">
      <thead>
        <tr>
          <th scope="col" class="{{HEAD}} text-left">Member</th>
          <th scope="col" class="{{HEAD}} text-right">Meals</th>
        </tr>
      </thead>
      <tbody>
        {{#each @grid.members as |member|}}
          <tr class="border-t border-divider">
            <th
              scope="row"
              class="{{CELL}} text-left font-medium"
              data-test-billable-name={{member.membership_id}}
            >{{member.name}}</th>
            <td
              class="{{CELL}} text-right"
              data-test-billable={{member.membership_id}}
            >{{mealCount member.billable}}</td>
          </tr>
        {{/each}}
      </tbody>
      <tfoot>
        <tr class="border-t-2 border-line font-semibold">
          <th scope="row" class="{{CELL}} text-left">All</th>
          <td class="{{CELL}} text-right" data-test-billable-all>{{mealCount
              @grid.billable_meals
            }}</td>
        </tr>
      </tfoot>
    </table>
  </Card>
</template>;

export default ByMember;
