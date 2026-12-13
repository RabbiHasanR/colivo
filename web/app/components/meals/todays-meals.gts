import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { LinkTo } from '@ember/routing';
import type {
  TodayMember,
  TodaySession,
  TodaysMeals as Today,
} from '../../services/meals';
import { awayText } from '../../utils/away';
import { dayMonth, timeOfDay } from '../../utils/dates';
import {
  firstName,
  inSentence,
  mealCount,
  mealIn,
  mealText,
} from '../../utils/meals';
import Card from '../ui/card';
import AnswerMark from './answer-mark';
import ConfirmToday from './confirm-today';
import HomeGuestsDialog from './home-guests-dialog';
import MealCellDialog from './meal-cell-dialog';
import ScrollBox from '../ui/scroll-box';

const HEAD = 'px-3.5 py-2.5 text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-[11px] whitespace-nowrap';
// A cell the owner or a manager opens (B69): its text as it was, with a
// 44px target that doesn't make the row taller.
const CELL_BUTTON =
  'inline-flex min-h-touch -my-3 -mr-2 items-center justify-end gap-1 ' +
  'rounded-lg px-2 hover:bg-page focus-visible:outline-2 ' +
  'focus-visible:outline-primary';

/**
 * Each session's confirmation, as the design writes it: "Lunch confirmed
 * by Rabbi · Dinner waiting" (B19).
 */
function statusLine(today: Today): string {
  return today.sessions
    .map((session) =>
      session.confirmed_by
        ? `${session.name} confirmed by ${firstName(session.confirmed_by)}`
        : `${session.name} waiting`,
    )
    .join(' · ');
}

/** Today's home guests by session id, as the home guests popup takes them. */
function homeGuestsOf(today: Today): Record<string, number> {
  return Object.fromEntries(
    today.sessions.map((session) => [session.id, session.home_guests]),
  );
}

/**
 * Today's meals on Home (colivo-design/web/WebDashboard.html): everyone
 * living in the home today, their meals per session and in total, and how
 * many plates to cook for, home guests included, all as the API counted
 * them (B9, B17).
 */
export default class TodaysMeals extends Component<{
  Args: {
    today: Today;
    /**
     * The owner or a manager: confirms today (B68) and changes today's
     * meals here (B69).
     */
    canManage?: boolean;
  };
}> {
  /** The member's session whose meals popup is open. */
  @tracked opened: { member: TodayMember; session: TodaySession } | null = null;

  @action open(member: TodayMember, session: TodaySession): void {
    this.opened = { member, session };
  }

  @action close(): void {
    this.opened = null;
  }

  /** Whether today's home guests popup is open (B70). */
  @tracked guestsOpen = false;

  @action openGuests(): void {
    this.guestsOpen = true;
  }

  @action closeGuests(): void {
    this.guestsOpen = false;
  }

  <template>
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
      {{#let (awayText @today.away @today.members) as |away|}}
        {{#if away}}
          <p class="px-4 pb-1.5 text-xs text-muted" data-test-away-today>
            {{away}}
          </p>
        {{/if}}
      {{/let}}
      <ScrollBox>
        <table class="w-full border-collapse text-sm tabular-nums">
          <thead>
            <tr>
              <th scope="col" class="{{HEAD}} text-left">Who</th>
              {{#each @today.sessions as |session|}}
                <th scope="col" class="{{HEAD}} text-right">
                  <span
                    data-test-session-head={{session.id}}
                  >{{session.name}}</span>
                  <span
                    class="block text-[11px] font-normal whitespace-normal"
                    data-test-session-closes={{session.id}}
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
                      data-test-meal="{{member.membership_id}}:{{session.id}}"
                    >{{#if @canManage}}<button
                          type="button"
                          aria-label="Change {{member.name}}'s {{inSentence
                            session.name
                          }} today"
                          class={{CELL_BUTTON}}
                          data-test-meal-open="{{member.membership_id}}:{{session.id}}"
                          {{on "click" (fn this.open member session)}}
                        >{{mealText meal.own meal.guests}}{{#if
                            meal.is_default
                          }}<span class="sr-only">, default</span>{{/if}}
                          <AnswerMark
                            @meal={{meal}}
                          /></button>{{else}}{{mealText
                          meal.own
                          meal.guests
                        }}{{#if meal.is_default}}<span class="sr-only">, default</span>{{/if}}
                        <AnswerMark @meal={{meal}} />{{/if}}</td>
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
                  data-test-home-guests={{session.id}}
                >{{#if @canManage}}<button
                      type="button"
                      aria-label="Change today's home guests"
                      class={{CELL_BUTTON}}
                      data-test-home-guests-open={{session.id}}
                      {{on "click" this.openGuests}}
                    >{{session.home_guests}}</button>{{else}}{{session.home_guests}}{{/if}}</td>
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
                  data-test-cook-for={{session.id}}
                >{{mealCount session.cook_for}}</td>
              {{/each}}
              <td
                class="{{CELL}} text-right"
                data-test-cook-for-total
              >{{mealCount @today.cook_for_total}}</td>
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
          <ConfirmToday @today={{@today}} />
        {{/if}}
      </div>
    </Card>
    {{#if this.guestsOpen}}
      <HomeGuestsDialog
        @sessions={{@today.sessions}}
        @day={{@today.date}}
        @saved={{homeGuestsOf @today}}
        @onClose={{this.closeGuests}}
      />
    {{/if}}
    {{#if this.opened}}
      {{#let (mealIn this.opened.member this.opened.session) as |meal|}}
        <MealCellDialog
          @member={{this.opened.member}}
          @session={{this.opened.session}}
          @day={{@today.date}}
          @own={{meal.own}}
          @guests={{meal.guests}}
          @onClose={{this.close}}
        />
      {{/let}}
    {{/if}}
  </template>
}
