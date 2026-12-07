import type { TOC } from '@ember/component/template-only';
import { LinkTo } from '@ember/routing';
import type { TodaysMeals as Today } from '../../services/meals';
import { dayMonth, timeOfDay } from '../../utils/dates';
import {
  firstName,
  mealCount,
  mealIn,
  mealText,
  sessionName,
} from '../../utils/meals';
import Card from '../ui/card';
import ScrollBox from '../ui/scroll-box';

const HEAD = 'px-3.5 py-2.5 text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-[11px] whitespace-nowrap';

/**
 * Each session's confirmation, as the design writes it: "Lunch confirmed
 * by Rabbi · Dinner waiting" (B19).
 */
function statusLine(today: Today): string {
  return today.sessions
    .map((session) =>
      session.confirmed_by
        ? `${sessionName(session.kind)} confirmed by ${firstName(session.confirmed_by)}`
        : `${sessionName(session.kind)} waiting`,
    )
    .join(' · ');
}

/** The first session of today still waiting, for "Confirm dinner ›". */
function firstWaiting(today: Today) {
  return today.sessions.find((session) => !session.confirmed_by);
}

/**
 * Today's meals on Home (colivo-design/web/WebDashboard.html): everyone
 * living in the home today, their meals per session and in total, and how
 * many plates to cook for, home guests included, all as the API counted
 * them (B9, B17).
 */
const TodaysMeals: TOC<{
  Args: {
    today: Today;
    /** The owner or a manager: links to Meals to confirm (B19). */
    canManage?: boolean;
  };
}> = <template>
  <Card class="flex min-w-0 flex-col" data-test-todays-meals>
    <div class="flex items-center justify-between gap-2.5 px-4 pt-3.5 pb-1.5">
      <h2
        class="font-sans text-base font-semibold"
        data-test-todays-meals-title
      >Today's meals ·
        {{dayMonth @today.date}}</h2>
      {{#if @canManage}}
        <LinkTo
          @route="authenticated.meals"
          class="text-[13px] font-semibold text-primary"
          data-test-meal-grid-link
        >Meal grid ›</LinkTo>
      {{/if}}
    </div>
    <ScrollBox>
      <table class="w-full border-collapse text-sm tabular-nums">
        <thead>
          <tr>
            <th scope="col" class="{{HEAD}} text-left">Who</th>
            {{#each @today.sessions as |session|}}
              <th scope="col" class="{{HEAD}} text-right">
                <span data-test-session-head={{session.kind}}>{{sessionName
                    session.kind
                  }}</span>
                <span
                  class="block text-[11px] font-normal whitespace-normal"
                  data-test-session-closes={{session.kind}}
                >closes
                  <span class="whitespace-nowrap">{{timeOfDay
                      session.closes_at
                    }}</span></span>
              </th>
            {{/each}}
            <th scope="col" class="{{HEAD}} text-right">Total</th>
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
                    class="{{CELL}}
                      text-right
                      {{if meal.is_default 'text-muted'}}"
                    data-test-meal="{{member.membership_id}}:{{session.kind}}"
                  >{{mealText meal.own meal.guests}}{{#if meal.is_default}}<span
                        class="sr-only"
                      >, default</span>{{/if}}{{#if meal.sure}}
                      <span
                        class="text-primary"
                        aria-label="eating"
                        data-test-sure-mark
                      >✓</span>{{/if}}</td>
                {{/let}}
              {{/each}}
              <td
                class="{{CELL}} text-right"
                data-test-member-total={{member.membership_id}}
              >{{mealCount member.total}}</td>
            </tr>
          {{/each}}
          <tr class="border-t border-divider">
            <th scope="row" class="{{CELL}} text-left font-medium">Home guests</th>
            {{#each @today.sessions as |session|}}
              <td
                class="{{CELL}} text-right"
                data-test-home-guests={{session.kind}}
              >{{session.home_guests}}</td>
            {{/each}}
            <td
              class="{{CELL}} text-right"
              data-test-home-guests-total
            >{{@today.home_guests_total}}</td>
          </tr>
        </tbody>
        <tfoot>
          <tr class="border-t-2 border-line font-semibold">
            <td class="{{CELL}} text-left">Cook for</td>
            {{#each @today.sessions as |session|}}
              <td
                class="{{CELL}} text-right"
                data-test-cook-for={{session.kind}}
              >{{mealCount session.cook_for}}</td>
            {{/each}}
            <td class="{{CELL}} text-right" data-test-cook-for-total>{{mealCount
                @today.cook_for_total
              }}</td>
          </tr>
        </tfoot>
      </table>
    </ScrollBox>
    <div
      class="flex flex-wrap items-center justify-between gap-2 border-t border-divider px-4 py-3 text-[13px]"
    >
      <span class="text-muted" data-test-meals-status>{{statusLine
          @today
        }}</span>
      {{#if @canManage}}
        {{#let (firstWaiting @today) as |waiting|}}
          {{#if waiting}}
            <LinkTo
              @route="authenticated.meals"
              class="font-semibold text-primary"
              data-test-confirm-link
            >Confirm {{waiting.kind}} ›</LinkTo>
          {{/if}}
        {{/let}}
      {{/if}}
    </div>
  </Card>
</template>;

export default TodaysMeals;
