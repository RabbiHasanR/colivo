import type { TOC } from '@ember/component/template-only';
import { fn } from '@ember/helper';
import type { MealSession } from '../../services/meals';
import { formatDate } from '../../utils/dates';
import { mealKey, type TypedMeals } from '../../utils/stays';
import TextInput from '../ui/text-input';

interface StayMealsSignature {
  Args: {
    days: string[];
    /** The sessions that are on. */
    sessions: MealSession[];
    typed: TypedMeals;
    onInput: (key: string, value: string) => void;
  };
}

function typedAt(
  typed: TypedMeals,
  day: string,
  sessionId: string,
  field: 'own' | 'guests',
): string {
  return typed[mealKey(day, sessionId, field)] ?? '';
}

/**
 * The own and guest meals of each day a stay correction adds (B10), every
 * session that is on; what is left empty is 0. It scrolls for a long time
 * away.
 */
const StayMeals: TOC<StayMealsSignature> = <template>
  <div class="flex flex-col gap-1.5">
    <p class="text-xs text-muted">Meals on the days that come back. Empty counts
      as 0.</p>
    <div
      class="max-h-72 overflow-auto rounded-card border border-line"
      data-test-stay-meals
    >
      <table class="w-full text-sm">
        <thead class="sticky top-0 bg-surface text-xs text-muted">
          <tr>
            <th class="px-2 py-1 text-left font-normal">Day</th>
            {{#each @sessions as |session|}}
              <th class="px-2 py-1 text-left font-normal" colspan="2">
                {{session.name}}
                <span class="block">Own · Guests</span>
              </th>
            {{/each}}
          </tr>
        </thead>
        <tbody class="divide-y divide-line">
          {{#each @days as |day|}}
            <tr>
              <th
                class="px-2 py-1 text-left font-normal whitespace-nowrap"
                scope="row"
                data-test-stay-meals-day
              >{{formatDate day}}</th>
              {{#each @sessions as |session|}}
                <td class="px-1 py-1">
                  <TextInput
                    type="number"
                    min="0"
                    step="0.5"
                    inputmode="decimal"
                    class="w-16"
                    aria-label="{{session.name}} own meals, {{formatDate day}}"
                    @value={{typedAt @typed day session.id "own"}}
                    @onInput={{fn @onInput (mealKey day session.id "own")}}
                    data-test-stay-meal-own="{{day}} {{session.name}}"
                  />
                </td>
                <td class="px-1 py-1">
                  <TextInput
                    type="number"
                    min="0"
                    step="0.5"
                    inputmode="decimal"
                    class="w-16"
                    aria-label="{{session.name}} guest meals, {{formatDate
                      day
                    }}"
                    @value={{typedAt @typed day session.id "guests"}}
                    @onInput={{fn @onInput (mealKey day session.id "guests")}}
                    data-test-stay-meal-guests="{{day}} {{session.name}}"
                  />
                </td>
              {{/each}}
            </tr>
          {{/each}}
        </tbody>
      </table>
    </div>
  </div>
</template>;

export default StayMeals;
