import type { TOC } from '@ember/component/template-only';
import type {
  MealCount,
  TodayMember,
  TodaySession,
  TodaysMeals as Today,
} from '../../services/meals';
import { formatDate } from '../../utils/dates';
import { mealCount, mealText, sessionName } from '../../utils/meals';
import Card from '../ui/card';
import ScrollBox from '../ui/scroll-box';

const HEAD =
  'px-3.5 py-2.5 text-right text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-[11px] text-right whitespace-nowrap';

/** "21 Nov": today, without the year, as the design writes it. */
function dayMonth(isoDate: string): string {
  return formatDate(isoDate).slice(0, -5);
}

/** A member's meals in one session; the API sends one per session. */
function mealIn(member: TodayMember, session: TodaySession): MealCount {
  return (
    member.meals.find((each) => each.meal_session_id === session.id) ?? {
      meal_session_id: session.id,
      own: '0',
      guests: '0',
    }
  );
}

/**
 * Today's meals on Home (colivo-design/web/WebDashboard.html): everyone
 * living in the home today, their meals per session and in total, and how
 * many plates to cook for, all as the API counted them (B9).
 */
const TodaysMeals: TOC<{ Args: { today: Today } }> = <template>
  <Card class="flex min-w-0 flex-col" data-test-todays-meals>
    <div class="flex items-center justify-between gap-2.5 px-4 pt-3.5 pb-1.5">
      <h2 class="text-base font-semibold" data-test-todays-meals-title>Today's
        meals ·
        {{dayMonth @today.date}}</h2>
    </div>
    <ScrollBox>
      <table class="w-full border-collapse text-sm tabular-nums">
        <thead>
          <tr>
            <th scope="col" class="{{HEAD}} text-left">Who</th>
            {{#each @today.sessions as |session|}}
              <th
                scope="col"
                class={{HEAD}}
                data-test-session-head={{session.kind}}
              >{{sessionName session.kind}}</th>
            {{/each}}
            <th scope="col" class={{HEAD}}>Total</th>
          </tr>
        </thead>
        <tbody>
          {{#each @today.members as |member|}}
            <tr class="border-t border-divider">
              <th
                scope="row"
                class="{{CELL}} text-left font-medium"
                data-test-member-name={{member.membership_id}}
              >{{member.name}}</th>
              {{#each @today.sessions as |session|}}
                {{#let (mealIn member session) as |meal|}}
                  <td
                    class={{CELL}}
                    data-test-meal="{{member.membership_id}}:{{session.kind}}"
                  >{{mealText meal.own meal.guests}}</td>
                {{/let}}
              {{/each}}
              <td
                class={{CELL}}
                data-test-member-total={{member.membership_id}}
              >{{mealCount member.total}}</td>
            </tr>
          {{/each}}
        </tbody>
        <tfoot>
          <tr class="border-t-2 border-line font-semibold">
            <td class="{{CELL}} text-left">Cook for</td>
            {{#each @today.sessions as |session|}}
              <td class={{CELL}} data-test-cook-for={{session.kind}}>{{mealCount
                  session.cook_for
                }}</td>
            {{/each}}
            <td class={{CELL}} data-test-cook-for-total>{{mealCount
                @today.cook_for_total
              }}</td>
          </tr>
        </tfoot>
      </table>
    </ScrollBox>
  </Card>
</template>;

export default TodaysMeals;
