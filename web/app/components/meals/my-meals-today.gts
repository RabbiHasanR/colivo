import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { fn } from '@ember/helper';
import { action } from '@ember/object';
import { service } from '@ember/service';
import { waitForPromise } from '@ember/test-waiters';
import type MealsService from '../../services/meals';
import type { TodayMember, TodaySession } from '../../services/meals';
import { dayMonth } from '../../utils/dates';
import { mealIn, sessionName, stepped } from '../../utils/meals';
import { refusalFrom } from '../../utils/refusal';
import Card from '../ui/card';
import FormError from '../ui/form-error';
import MealStepper from './meal-stepper';

/** How long after the last press the counts are saved: taps add up first. */
const SAVE_PAUSE_MS = 400;

function pause(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/**
 * My meals today on Home, from `meals.today` (colivo-design/web/WebMemberHome.html): − / +
 * for your own meals in each session, saved after a short pause (B2).
 */
export default class MyMealsToday extends Component {
  @service declare meals: MealsService;

  /** Presses so far: only the last one's pause ends in a save. */
  presses = 0;
  /** Counts pressed but not saved yet, by session id. */
  @tracked pressed: Record<string, string> = {};
  /** Why the last save was refused. */
  @tracked refusal: string | null = null;

  /** My row in today's meals; none when I don't live here today (B7). */
  get me(): TodayMember | undefined {
    const today = this.meals.today;
    return today?.members.find(
      (each) => each.membership_id === today.my_membership_id,
    );
  }

  get date(): string {
    return this.meals.today?.date ?? '';
  }

  get sessions(): TodaySession[] {
    return this.meals.today?.sessions ?? [];
  }

  own = (me: TodayMember, session: TodaySession): string =>
    this.pressed[session.id] ?? mealIn(me, session).own;

  @action async step(
    me: TodayMember,
    session: TodaySession,
    by: 1 | -1,
  ): Promise<void> {
    const own = stepped(this.own(me, session), by, 1);
    this.pressed = { ...this.pressed, [session.id]: own };
    this.refusal = null;
    this.presses += 1;
    const press = this.presses;
    // Tests wait for the pause, as they wait for a request.
    await waitForPromise(pause(SAVE_PAUSE_MS));
    if (press === this.presses) await this.saveAll(me);
  }

  /** Save each session pressed, once, with its last count. */
  async saveAll(me: TodayMember): Promise<void> {
    for (const session of this.sessions) {
      const own = this.pressed[session.id];
      if (own === undefined) continue;
      try {
        await this.meals.saveMeals({
          membership_id: me.membership_id,
          meal_session_id: session.id,
          served_on: this.date,
          own,
          guests: mealIn(me, session).guests,
        });
      } catch (error) {
        const refusal = refusalFrom(error);
        if (!refusal) throw error;
        this.refusal = refusal.message;
      }
      // Saved, or put back: a press made meanwhile stays to be saved.
      if (this.pressed[session.id] === own) {
        this.pressed = Object.fromEntries(
          Object.entries(this.pressed).filter(([id]) => id !== session.id),
        );
      }
    }
  }

  <template>
    {{#if this.me}}
      {{#let this.me as |me|}}
        <Card
          class="flex flex-wrap items-center justify-between gap-3 px-4 py-3.5"
          data-test-my-meals
        >
          <span class="text-[15px] font-semibold">My meals today ·
            {{dayMonth this.date}}</span>
          <div class="flex flex-wrap items-center gap-2">
            {{#each this.sessions as |session|}}
              <span class="text-xs text-muted">{{sessionName
                  session.kind
                }}</span>
              <MealStepper
                @name={{session.kind}}
                @value={{this.own me session}}
                @onLess={{fn this.step me session -1}}
                @onMore={{fn this.step me session 1}}
              />
            {{/each}}
          </div>
          {{#if this.refusal}}
            <FormError
              class="basis-full"
              data-test-meals-refusal
            >{{this.refusal}}</FormError>
          {{/if}}
        </Card>
      {{/let}}
    {{/if}}
  </template>
}
