import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import type {
  MealDefaults,
  MealSession,
  MealSessionFields,
} from '../../services/meals';
import { timeOfDay } from '../../utils/dates';
import {
  OWN_MOST,
  mealCount,
  sessionName,
  stepped,
  weightText,
} from '../../utils/meals';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import Button from '../ui/button';
import Card from '../ui/card';
import FormError from '../ui/form-error';
import TextInput from '../ui/text-input';
import MealStepper from '../meals/meal-stepper';
import { choiceClasses } from '../ui/choice-classes';

/** A group of choices, as on the rules form below the card. */
const FIELDSET =
  'flex min-w-0 flex-col gap-3 rounded-xl border border-line px-4 pt-1 pb-4';
const LEGEND = 'px-1 text-[15px] font-semibold';

/** The home's default for everyone by session: `{ lunch: '1' }` (B45). */
type HomeDefaults = Record<string, string>;

/**
 * A session as those who can't change it read it (B32, B45): "Lunch · on ·
 * counts as 1 meal · closes 12:00 pm · default 1". No default, no "default".
 */
function sessionLine(
  session: MealSessionFields,
  defaults: HomeDefaults,
): string {
  const home = defaults[session.kind] ?? '0';
  return [
    sessionName(session.kind),
    session.is_on ? 'on' : 'off',
    `counts as ${weightText(session.weight)}`,
    `closes ${timeOfDay(session.closes_at)}`,
    ...(home === '0' ? [] : [`default ${home}`]),
  ].join(' · ');
}

/** The home's defaults as the card shows them: "1.0" is "1". */
function homeDefaultsOf(defaults: MealDefaults): HomeDefaults {
  return Object.fromEntries(
    defaults.sessions.map(({ kind, home }) => [kind, mealCount(home)]),
  );
}

/** A weight as a number box shows it: `1.00` is `1`, `0.50` is `0.5`. */
function plainNumber(weight: string | number): string {
  return String(Number(weight));
}

/** A closing time as a time box shows it: `12:00:00` is `12:00`. */
function hoursMinutes(time: string): string {
  return time.slice(0, 5);
}

/** Sessions as the card changes and saves them. */
function fieldsOf(sessions: MealSession[]): MealSessionFields[] {
  return sessions.map(({ kind, is_on, weight, closes_at }) => ({
    kind,
    is_on,
    weight,
    closes_at,
  }));
}

interface MealSessionsCardSignature {
  Args: {
    sessions: MealSession[];
    /** Each session's default for everyone (B45). */
    defaults: MealDefaults;
    /** The owner and managers change them; members read them (B32). */
    canChange: boolean;
  };
}

/** Meal sessions on Home rules (colivo-design/web/WebSettings.html). */
export default class MealSessionsCard extends Component<MealSessionsCardSignature> {
  @service declare meals: MealsService;

  /** The sessions as last saved, and as the owner is changing them. */
  @tracked saved: MealSessionFields[] = fieldsOf(this.args.sessions);
  @tracked draft: MealSessionFields[] = this.saved;
  /** The defaults for everyone as last saved, and as being changed. */
  @tracked savedDefaults: HomeDefaults = homeDefaultsOf(this.args.defaults);
  @tracked draftDefaults: HomeDefaults = this.savedDefaults;
  /** Why the API refused the last save: at least one stays on (B27). */
  @tracked refusal: Refusal | null = null;

  get sessionsChanged(): boolean {
    return JSON.stringify(this.draft) !== JSON.stringify(this.saved);
  }

  /** The defaults changed, as the API takes them: only those, by id. */
  get changedDefaults(): { meal_session_id: string; own: string }[] {
    return this.args.defaults.sessions.flatMap(({ meal_session_id, kind }) => {
      const own = this.draftDefaults[kind] ?? '0';
      return own === (this.savedDefaults[kind] ?? '0')
        ? []
        : [{ meal_session_id, own }];
    });
  }

  /** Save sessions is on once something differs from what is saved. */
  get changed(): boolean {
    return this.sessionsChanged || this.changedDefaults.length > 0;
  }

  defaultOf = (kind: string): string => this.draftDefaults[kind] ?? '0';

  @action
  stepDefault(kind: string, by: 1 | -1): void {
    this.draftDefaults = {
      ...this.draftDefaults,
      [kind]: stepped(this.defaultOf(kind), by, OWN_MOST),
    };
  }

  @action
  setWeight(kind: MealSessionFields['kind'], weight: string): void {
    this.draft = this.draft.map((each) =>
      each.kind === kind ? { ...each, weight } : each,
    );
  }

  @action
  setClosesAt(kind: MealSessionFields['kind'], closes_at: string): void {
    this.draft = this.draft.map((each) =>
      each.kind === kind ? { ...each, closes_at } : each,
    );
  }

  @action
  toggle(kind: MealSessionFields['kind']): void {
    this.draft = this.draft.map((each) =>
      each.kind === kind ? { ...each, is_on: !each.is_on } : each,
    );
  }

  @action
  async save(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    try {
      if (this.sessionsChanged) {
        this.saved = fieldsOf(await this.meals.saveSessions(this.draft));
        this.draft = this.saved;
      }
      if (this.changedDefaults.length > 0) {
        this.savedDefaults = homeDefaultsOf(
          await this.meals.saveHomeDefaults(this.changedDefaults),
        );
        this.draftDefaults = this.savedDefaults;
      }
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
    }
  }

  <template>
    <Card
      class="flex min-w-0 flex-col gap-3 p-4"
      aria-label="Meal sessions"
      data-test-meal-sessions
    >
      {{#if @canChange}}
        <form class="flex flex-col gap-4" {{on "submit" this.save}}>
          <div>
            <fieldset class={{FIELDSET}}>
              <legend class={{LEGEND}}>Meal sessions</legend>
              <p class="text-[13px] text-muted">Meals the home serves each day.
                Turning one off keeps its past entries. "Counts as": a change
                applies to this whole month; closed months keep theirs.</p>
              <ul
                class="flex flex-col gap-4 md:grid md:grid-cols-[repeat(4,max-content)] md:items-center md:gap-x-6 md:gap-y-2"
              >
                {{#each this.draft as |session|}}
                  <li class="flex flex-wrap items-center gap-3 md:contents">
                    <button
                      type="button"
                      class="{{choiceClasses session.is_on}}
                        min-w-28 justify-center focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
                      aria-pressed={{if session.is_on "true" "false"}}
                      data-test-session={{session.kind}}
                      {{on "click" (fn this.toggle session.kind)}}
                    >{{if session.is_on "✓ "}}{{sessionName
                        session.kind
                      }}</button>
                    <label
                      class="flex items-center gap-2 text-[13px] text-muted"
                    >
                      counts as
                      <TextInput
                        type="number"
                        min="0.01"
                        max="10"
                        step="0.01"
                        class="w-20!"
                        @value={{plainNumber session.weight}}
                        @onInput={{fn this.setWeight session.kind}}
                        data-test-weight={{session.kind}}
                      />
                    </label>
                    <label
                      class="flex items-center gap-2 text-[13px] text-muted"
                    >
                      closes at
                      <TextInput
                        type="time"
                        class="w-32!"
                        @value={{hoursMinutes session.closes_at}}
                        @onInput={{fn this.setClosesAt session.kind}}
                        data-test-closes-at={{session.kind}}
                      />
                    </label>
                    <span
                      class="flex items-center gap-2 text-[13px] text-muted"
                    >
                      Default for everyone
                      <MealStepper
                        @name={{session.kind}}
                        @value={{this.defaultOf session.kind}}
                        @onLess={{fn this.stepDefault session.kind -1}}
                        @onMore={{fn this.stepDefault session.kind 1}}
                      />
                    </span>
                  </li>
                {{/each}}
              </ul>
            </fieldset>
          </div>
          {{#if this.refusal.message}}
            <FormError
              data-test-sessions-error
            >{{this.refusal.message}}</FormError>
          {{/if}}
          <div>
            <Button
              type="submit"
              disabled={{unless this.changed true}}
              data-test-save-sessions
            >Save sessions</Button>
          </div>
        </form>
      {{else}}
        <h2 class="text-[15px] font-semibold">Meal sessions</h2>
        <ul class="flex flex-col gap-1 text-sm">
          {{#each this.saved as |session|}}
            <li data-test-session-line={{session.kind}}>{{sessionLine
                session
                this.savedDefaults
              }}</li>
          {{/each}}
        </ul>
      {{/if}}
    </Card>
  </template>
}
