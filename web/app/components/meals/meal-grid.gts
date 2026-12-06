import type { TOC } from '@ember/component/template-only';
import type { GridMember, GridSession, MealMonth } from '../../services/meals';
import { dayMonth } from '../../utils/dates';
import { columnName, mealCount, mealText } from '../../utils/meals';
import Card from '../ui/card';
import ScrollBox from '../ui/scroll-box';

const HEAD = 'px-3 py-2.5 text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3 py-2 whitespace-nowrap';

/** One column of the grid: a member's meals in one session. */
interface Column {
  member: GridMember;
  session: GridSession;
}

/** Each member's sessions, in the order of the day: Rabbi L, Rabbi D, … */
function columnsOf(grid: MealMonth): Column[] {
  return grid.members.flatMap((member) =>
    grid.sessions.map((session) => ({ member, session })),
  );
}

/** "20 Nov", or "21 Nov · today". */
function dayLabel(grid: MealMonth, day: string): string {
  return day === grid.today ? `${dayMonth(day)} · today` : dayMonth(day);
}

/**
 * A cell's meals: "1+1", "0.5", "0" with nothing logged, or "—" on a day
 * the member didn't live in the home (B13).
 */
function cellText(grid: MealMonth, column: Column, day: string): string {
  if (!column.member.lived_days.includes(day)) return '—';
  const entry = grid.entries.find(
    (each) =>
      each.membership_id === column.member.membership_id &&
      each.meal_session_id === column.session.id &&
      each.served_on === day,
  );
  return entry ? mealText(entry.own, entry.guests) : '0';
}

/** A column's Month total, as the API counted it. */
function columnTotal(grid: MealMonth, column: Column): string {
  const total = grid.column_totals.find(
    (each) =>
      each.membership_id === column.member.membership_id &&
      each.meal_session_id === column.session.id,
  );
  return mealCount(total?.total ?? '0');
}

/**
 * The meal grid (colivo-design/web/WebMeals.html): a row per date, a
 * column per member and session, the day's total, and the Month row, all
 * as the API counted them (B12).
 */
const MealGrid: TOC<{ Args: { grid: MealMonth } }> = <template>
  <Card class="flex min-w-0 flex-col" data-test-meal-grid>
    <ScrollBox>
      <table class="w-full border-collapse text-sm tabular-nums">
        <thead>
          <tr>
            <th scope="col" class="{{HEAD}} text-left">Date</th>
            {{#each (columnsOf @grid) as |column|}}
              <th
                scope="col"
                class="{{HEAD}} text-right"
                data-test-column="{{column.member.membership_id}}:{{column.session.kind}}"
              >{{columnName column.member.name column.session.kind}}</th>
            {{/each}}
            <th scope="col" class="{{HEAD}} text-right">Day total</th>
          </tr>
        </thead>
        <tbody>
          {{#each @grid.day_totals as |day|}}
            <tr class="border-t border-divider">
              <th
                scope="row"
                class="{{CELL}} text-left font-medium"
                data-test-day={{day.served_on}}
              >{{dayLabel @grid day.served_on}}</th>
              {{#each (columnsOf @grid) as |column|}}
                <td class="{{CELL}} text-right"><span
                    data-test-cell="{{column.member.membership_id}}:{{column.session.kind}}:{{day.served_on}}"
                  >{{cellText @grid column day.served_on}}</span></td>
              {{/each}}
              <td
                class="{{CELL}} text-right font-semibold"
                data-test-day-total={{day.served_on}}
              >{{mealCount day.total}}</td>
            </tr>
          {{/each}}
        </tbody>
        <tfoot>
          <tr class="border-t-2 border-line font-semibold">
            <th scope="row" class="{{CELL}} text-left">Month</th>
            {{#each (columnsOf @grid) as |column|}}
              <td
                class="{{CELL}} text-right"
                data-test-column-total="{{column.member.membership_id}}:{{column.session.kind}}"
              >{{columnTotal @grid column}}</td>
            {{/each}}
            <td class="{{CELL}} text-right" data-test-month-total>{{mealCount
                @grid.total
              }}</td>
          </tr>
        </tfoot>
      </table>
    </ScrollBox>
  </Card>
</template>;

export default MealGrid;
