import type { TOC } from '@ember/component/template-only';
import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { concat, fn } from '@ember/helper';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import type {
  ChangeRequest,
  GridMember,
  GridSession,
  MealMonth,
} from '../../services/meals';
import { dayMonth } from '../../utils/dates';
import { formatMonth } from '../../utils/months';
import {
  columnName,
  homeGuestsIn,
  mealCount,
  mealText,
  inSentence,
} from '../../utils/meals';
import Card from '../ui/card';
import ScrollBox from '../ui/scroll-box';
import AnswerMark from './answer-mark';
import AskChangeDialog from './ask-change-dialog';
import HomeGuestsDialog from './home-guests-dialog';
import MealCellDialog from './meal-cell-dialog';

const HEAD = 'px-3.5 py-2.5 text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-[11px] whitespace-nowrap';
/** A cell that opens: a small bordered button (WebMeals.html). */
const CELL_BUTTON =
  'h-8 min-w-9 rounded-lg border border-line bg-surface px-1.5 text-sm ' +
  'hover:bg-page focus-visible:outline-2 focus-visible:outline-primary';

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

/** The grid's heading: the month's name, "December". */
function monthName(month: string): string {
  return formatMonth(month).split(' ')[0] ?? '';
}

/** One cell of the grid: a column on a date. */
interface Cell extends Column {
  day: string;
}

/**
 * Whether a cell opens: a day the one looking may change, in a session
 * that is on (B15), hasn't closed today for them (B76) and isn't locked for
 * them by its confirmation (B21).
 */
function opens(grid: MealMonth, column: Column, day: string): boolean {
  const locked = grid.days.some(
    (each) =>
      each.meal_session_id === column.session.id &&
      each.served_on === day &&
      each.locked,
  );
  return (
    column.session.is_on &&
    !column.session.closed_today &&
    column.member.open_days.includes(day) &&
    !locked
  );
}

/**
 * Whether a cell asks the owner or a manager to change it (B86): one of the
 * asker's own that doesn't open for them, on a day up to today that they
 * lived in the home, in a session that is on.
 */
function asks(
  grid: MealMonth,
  column: Column,
  day: string,
  askerId: string | undefined,
  requests: ChangeRequest[] | undefined,
): boolean {
  return (
    column.member.membership_id === askerId &&
    !isAsked(requests, column, day) &&
    column.session.is_on &&
    day <= grid.today &&
    column.member.lived_days.includes(day) &&
    !opens(grid, column, day)
  );
}

/** A cell's member asked to change it, and the request waits (B86). */
function isAsked(
  requests: ChangeRequest[] | undefined,
  column: Column,
  day: string,
): boolean {
  return (requests ?? []).some(
    (each) =>
      each.status === 'pending' &&
      each.membership_id === column.member.membership_id &&
      each.meal_session_id === column.session.id &&
      each.served_on === day,
  );
}

/** A cell's entry as the API sent it; none with nothing logged. */
function entryIn(grid: MealMonth, column: Column, day: string) {
  return grid.entries.find(
    (each) =>
      each.membership_id === column.member.membership_id &&
      each.meal_session_id === column.session.id &&
      each.served_on === day,
  );
}

/** A cell's meals as the API sent them; none logged is 0 and 0. */
function mealsIn(grid: MealMonth, column: Column, day: string) {
  const entry = entryIn(grid, column, day);
  return {
    own: entry?.own ?? '0',
    guests: entry?.guests ?? '0',
    isDefault: entry?.is_default ?? false,
  };
}

/** A cell's count is a default: nothing set for that date (B44). */
function isDefaultIn(grid: MealMonth, column: Column, day: string): boolean {
  return mealsIn(grid, column, day).isDefault;
}

/** Whether a cell's member lived in the home that day (B13). */
function livedOn(column: Column, day: string): boolean {
  return column.member.lived_days.includes(day);
}

/** Whether a cell's member was away that day (Phase 3c, B20). */
function awayOn(column: Column, day: string): boolean {
  return column.member.away.some(
    (away) => away.first_day <= day && day <= away.last_day,
  );
}

/** Why a "—" cell can't change (B91): "Maruf didn't live here on 9 Nov". */
function notLivingText(column: Column, day: string): string {
  return `${column.member.name} didn't live here on ${dayMonth(day)}`;
}

/** The id of a "—" cell's note, which its button opens (B91). */
function noteId(column: Column, day: string): string {
  return `not-living-${column.member.membership_id}-${column.session.id}-${day}`;
}

/**
 * A cell's meals: "1+1", "0.5", "0" with nothing logged, or "—" on a day
 * the member didn't live in the home (B13).
 */
function cellText(grid: MealMonth, column: Column, day: string): string {
  if (!livedOn(column, day)) return '—';
  const { own, guests } = mealsIn(grid, column, day);
  return mealText(own, guests);
}

/**
 * A day's home guests, one count per session ("0 · 1" is none at lunch
 * and 1 at dinner), or "0" with none at all, as the design writes it.
 */
function homeGuestsText(grid: MealMonth, day: string): string {
  const counts = grid.sessions.map((session) =>
    homeGuestsIn(grid.days, session.id, day),
  );
  return counts.some(Boolean) ? counts.join(' · ') : '0';
}

/** A session of a day in the Confirmed column. */
interface Confirmation {
  session: GridSession;
  confirmed: boolean;
}

/**
 * A day's sessions for the Confirmed column: each session that is on, and
 * any confirmed, up to today; none on later days (B19).
 */
function confirmationsOn(grid: MealMonth, day: string): Confirmation[] {
  if (day > grid.today) return [];
  return grid.sessions
    .map((session) => ({
      session,
      confirmed: grid.days.some(
        (each) =>
          each.meal_session_id === session.id &&
          each.served_on === day &&
          each.confirmed_by,
      ),
    }))
    .filter((each) => each.confirmed || each.session.is_on);
}

/** A day's home guests by session id, for their popup. */
function homeGuestsOn(grid: MealMonth, day: string): Record<string, number> {
  return Object.fromEntries(
    grid.sessions.map((session) => [
      session.id,
      homeGuestsIn(grid.days, session.id, day),
    ]),
  );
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

/** A cell's meals, "default" for screen readers, and its ✓ or ✗ (B58). */
const CellContent: TOC<{
  Args: { grid: MealMonth; column: Column; day: string };
}> = <template>
  {{cellText @grid @column @day}}{{#if (isDefaultIn @grid @column @day)}}<span
      class="sr-only"
    >, default</span>{{/if}}{{#let
    (entryIn @grid @column @day)
    as |entry|
  }}{{#if entry}}
      <AnswerMark @meal={{entry}} />{{/if}}{{/let}}{{#if
    (awayOn @column @day)
  }}<span class="sr-only" data-test-away> away</span>{{/if}}
</template>;

/**
 * The meal grid (colivo-design/web/WebMeals.html): a row per date, a
 * column per member and session, the day's total, and the Month row, all
 * as the API counted them (B12).
 */
export default class MealGrid extends Component<{
  Args: {
    grid: MealMonth;
    /** The owner or a manager: sets home guests (B17). */
    canManage?: boolean;
    /** A member looking: their own locked cells ask to change (B86). */
    askerId?: string;
    /** The open change requests: a cell asked about reads "Asked" (B86). */
    requests?: ChangeRequest[];
  };
}> {
  @service declare meals: MealsService;

  /** The cell open in the popup. */
  @tracked opened: Cell | null = null;

  /** The cell open in the Ask to change popup (B86). */
  @tracked asking: Cell | null = null;

  /** The date whose home guests are open in their popup. */
  @tracked guestsOn: string | null = null;

  @action openGuests(day: string): void {
    this.guestsOn = day;
  }

  @action closeGuests(): void {
    this.guestsOn = null;
  }

  @action async confirm(session: GridSession, day: string): Promise<void> {
    await this.meals.confirmMeals({
      served_on: day,
      meal_session_ids: [session.id],
    });
  }

  @action open(column: Column, day: string): void {
    this.opened = { ...column, day };
  }

  @action ask(column: Column, day: string): void {
    this.asking = { ...column, day };
  }

  @action closeAsk(): void {
    this.asking = null;
  }

  @action close(): void {
    this.opened = null;
  }

  <template>
    <Card class="flex min-w-0 flex-col" data-test-meal-grid>
      <h2
        class="px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold"
      >{{monthName @grid.month}}</h2>
      <ScrollBox>
        <table
          aria-label="Meal grid"
          class="w-full border-collapse text-sm tabular-nums"
        >
          <thead>
            <tr>
              <th scope="col" class="{{HEAD}} text-left">Date</th>
              {{#each (columnsOf @grid) as |column|}}
                <th
                  scope="col"
                  class="{{HEAD}} text-center"
                  data-test-column="{{column.member.membership_id}}:{{column.session.id}}"
                >{{columnName column.member.name column.session.name}}</th>
              {{/each}}
              <th scope="col" class="{{HEAD}} text-right">Day total</th>
              <th scope="col" class="{{HEAD}} text-right">Home guests</th>
              <th scope="col" class="{{HEAD}} text-left">Confirmed</th>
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
                  <td
                    class="{{CELL}}
                      text-center
                      {{if (awayOn column day.served_on) 'bg-page'}}"
                    data-test-away-cell={{if
                      (awayOn column day.served_on)
                      (concat
                        column.member.membership_id
                        ":"
                        column.session.id
                        ":"
                        day.served_on
                      )
                    }}
                  >
                    {{#if (opens @grid column day.served_on)}}
                      <button
                        type="button"
                        aria-label="Change {{column.member.name}}'s {{inSentence
                          column.session.name
                        }} on {{dayLabel @grid day.served_on}}"
                        class="{{CELL_BUTTON}}
                          {{if
                            (isDefaultIn @grid column day.served_on)
                            'text-muted'
                          }}"
                        data-test-cell="{{column.member.membership_id}}:{{column.session.id}}:{{day.served_on}}"
                        {{on "click" (fn this.open column day.served_on)}}
                      ><CellContent
                          @grid={{@grid}}
                          @column={{column}}
                          @day={{day.served_on}}
                        /></button>
                    {{else if
                      (asks @grid column day.served_on @askerId @requests)
                    }}
                      <button
                        type="button"
                        aria-label="Ask to change {{inSentence
                          column.session.name
                        }} on {{dayLabel @grid day.served_on}}"
                        class="{{CELL_BUTTON}}
                          {{if
                            (isDefaultIn @grid column day.served_on)
                            'text-muted'
                          }}"
                        data-test-cell="{{column.member.membership_id}}:{{column.session.id}}:{{day.served_on}}"
                        {{on "click" (fn this.ask column day.served_on)}}
                      ><CellContent
                          @grid={{@grid}}
                          @column={{column}}
                          @day={{day.served_on}}
                        /></button>
                    {{else}}
                      <span
                        class="inline-flex h-8 min-w-9 items-center justify-center
                          {{if
                            (isDefaultIn @grid column day.served_on)
                            'text-muted'
                          }}"
                        data-test-cell="{{column.member.membership_id}}:{{column.session.id}}:{{day.served_on}}"
                      >{{#if (livedOn column day.served_on)}}<CellContent
                            @grid={{@grid}}
                            @column={{column}}
                            @day={{day.served_on}}
                          />{{#if (isAsked @requests column day.served_on)}}
                            <span
                              class="ml-1.5 text-xs font-semibold text-muted"
                            >
                              Asked</span>{{/if}}{{else}}<button
                            type="button"
                            aria-label={{notLivingText column day.served_on}}
                            class="h-8 min-w-9 rounded-lg hover:bg-page focus-visible:outline-2 focus-visible:outline-primary"
                            popovertarget={{noteId column day.served_on}}
                          >—</button>{{/if}}</span>
                      {{#unless (livedOn column day.served_on)}}
                        <div
                          id={{noteId column day.served_on}}
                          popover
                          class="m-auto rounded-xl border border-line bg-surface px-4 py-3 text-sm text-ink shadow-lg"
                          data-test-not-living="{{column.member.membership_id}}:{{column.session.id}}:{{day.served_on}}"
                        >{{notLivingText column day.served_on}}</div>
                      {{/unless}}
                    {{/if}}
                  </td>
                {{/each}}
                <td
                  class="{{CELL}} text-right"
                  data-test-day-total={{day.served_on}}
                >{{mealCount day.total}}</td>
                <td class="{{CELL}} text-right">
                  {{#if @canManage}}
                    <button
                      type="button"
                      aria-label="Change home guests on {{dayLabel
                        @grid
                        day.served_on
                      }}"
                      class={{CELL_BUTTON}}
                      data-test-home-guests={{day.served_on}}
                      {{on "click" (fn this.openGuests day.served_on)}}
                    >{{homeGuestsText @grid day.served_on}}</button>
                  {{else}}
                    <span
                      data-test-home-guests={{day.served_on}}
                    >{{homeGuestsText @grid day.served_on}}</span>
                  {{/if}}
                </td>
                <td
                  class="{{CELL}} text-left text-xs font-semibold"
                  data-test-confirmed={{day.served_on}}
                >
                  {{#each
                    (confirmationsOn @grid day.served_on)
                    as |each index|
                  }}
                    {{#if index}} · {{/if}}
                    {{#if each.confirmed}}
                      <span class="text-primary">✓
                        {{each.session.name}}</span>
                    {{else if @canManage}}
                      <button
                        type="button"
                        class="text-[13px] font-semibold text-primary underline"
                        data-test-confirm="{{each.session.id}}:{{day.served_on}}"
                        {{on
                          "click"
                          (fn this.confirm each.session day.served_on)
                        }}
                      >Confirm {{inSentence each.session.name}}</button>
                    {{else}}
                      <span class="text-owes">{{each.session.name}}
                        waiting</span>
                    {{/if}}
                  {{/each}}
                </td>
              </tr>
            {{/each}}
          </tbody>
          <tfoot>
            <tr class="border-t-2 border-line font-semibold">
              <th scope="row" class="{{CELL}} text-left">Month (1–{{@grid.day_totals.length}})</th>
              {{#each (columnsOf @grid) as |column|}}
                <td
                  class="{{CELL}} text-center"
                  data-test-column-total="{{column.member.membership_id}}:{{column.session.id}}"
                >{{columnTotal @grid column}}</td>
              {{/each}}
              <td class="{{CELL}} text-right" data-test-month-total>{{mealCount
                  @grid.total
                }}</td>
              <td
                class="{{CELL}} text-right"
                data-test-home-guests-total
              >{{@grid.home_guests_total}}</td>
              <td></td>
            </tr>
          </tfoot>
        </table>
      </ScrollBox>
    </Card>
    {{#if this.opened}}
      {{#let (mealsIn @grid this.opened this.opened.day) as |meals|}}
        <MealCellDialog
          @member={{this.opened.member}}
          @session={{this.opened.session}}
          @day={{this.opened.day}}
          @own={{meals.own}}
          @guests={{meals.guests}}
          @onClose={{this.close}}
        />
      {{/let}}
    {{/if}}
    {{#if this.asking}}
      {{#let (mealsIn @grid this.asking this.asking.day) as |meals|}}
        <AskChangeDialog
          @session={{this.asking.session}}
          @day={{this.asking.day}}
          @own={{meals.own}}
          @guests={{meals.guests}}
          @onClose={{this.closeAsk}}
        />
      {{/let}}
    {{/if}}
    {{#if this.guestsOn}}
      <HomeGuestsDialog
        @sessions={{@grid.sessions}}
        @day={{this.guestsOn}}
        @saved={{homeGuestsOn @grid this.guestsOn}}
        @onClose={{this.closeGuests}}
      />
    {{/if}}
  </template>
}
