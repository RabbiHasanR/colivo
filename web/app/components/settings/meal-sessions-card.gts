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
import { OWN_MOST, mealCount, stepped, weightText } from '../../utils/meals';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import Button from '../ui/button';
import Card from '../ui/card';
import ConfirmDialog from '../ui/confirm-dialog';
import FormError from '../ui/form-error';
import TextInput from '../ui/text-input';
import MealStepper from '../meals/meal-stepper';
import NewSessionDialog from './new-session-dialog';
import { choiceClasses } from '../ui/choice-classes';

/** A group of choices, as on the rules form below the card. */
const FIELDSET =
  'flex min-w-0 flex-col gap-3 rounded-xl border border-line px-4 pt-1 pb-4';
const LEGEND = 'px-1 text-[15px] font-semibold';

/** The home's default for everyone by session id: `{ [id]: '1' }` (B45). */
type HomeDefaults = Record<string, string>;

/**
 * A session as those who can't change it read it (B32, B45): "Lunch · on ·
 * counts as 1 meal · closes 12:00 pm · default 1". No default, no "default".
 */
function sessionLine(
  session: MealSessionFields,
  defaults: HomeDefaults,
): string {
  const home = defaults[session.id] ?? '0';
  return [
    session.name,
    session.is_on ? 'on' : 'off',
    `counts as ${weightText(session.weight)}`,
    `closes ${timeOfDay(session.closes_at)}`,
    ...(home === '0' ? [] : [`default ${home}`]),
  ].join(' · ');
}

/** The home's defaults as the card shows them: "1.0" is "1". */
function homeDefaultsOf(defaults: MealDefaults): HomeDefaults {
  return Object.fromEntries(
    defaults.sessions.map(({ meal_session_id, home }) => [
      meal_session_id,
      mealCount(home),
    ]),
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
  return sessions.map(({ id, name, is_on, weight, closes_at }) => ({
    id,
    name,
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
  /** Whether the "Add a session" popup is open (B50). */
  @tracked adding = false;
  /** The session the owner pressed Remove on, until they confirm (B53). */
  @tracked removing: MealSessionFields | null = null;

  @action askToRemove(session: MealSessionFields): void {
    this.removing = session;
  }

  @action keep(): void {
    this.removing = null;
  }

  /** Gone from both: changes not saved yet to the others stay (B53). */
  @action async remove(): Promise<void> {
    const left = new Set(
      (await this.meals.removeSession(this.removing!.id)).map(({ id }) => id),
    );
    this.saved = this.saved.filter(({ id }) => left.has(id));
    this.draft = this.draft.filter(({ id }) => left.has(id));
    this.removing = null;
  }

  @action openAdd(): void {
    this.adding = true;
  }

  @action closeAdd(): void {
    this.adding = false;
  }

  /** The new session goes last; changes not saved yet stay (B50). */
  @action added(sessions: MealSession[]): void {
    const known = new Set(this.saved.map((each) => each.id));
    const fresh = fieldsOf(sessions.filter((each) => !known.has(each.id)));
    this.saved = [...this.saved, ...fresh];
    this.draft = [...this.draft, ...fresh];
    this.adding = false;
  }

  get sessionsChanged(): boolean {
    return JSON.stringify(this.draft) !== JSON.stringify(this.saved);
  }

  /** The defaults changed, as the API takes them: only those, by id. */
  get changedDefaults(): { meal_session_id: string; own: string }[] {
    return this.draft.flatMap(({ id: meal_session_id }) => {
      const own = this.defaultOf(meal_session_id);
      return own === (this.savedDefaults[meal_session_id] ?? '0')
        ? []
        : [{ meal_session_id, own }];
    });
  }

  /** Save sessions is on once something differs from what is saved. */
  get changed(): boolean {
    return this.sessionsChanged || this.changedDefaults.length > 0;
  }

  defaultOf = (id: string): string => this.draftDefaults[id] ?? '0';

  @action
  stepDefault(id: string, by: 1 | -1): void {
    this.draftDefaults = {
      ...this.draftDefaults,
      [id]: stepped(this.defaultOf(id), by, OWN_MOST),
    };
  }

  @action
  setWeight(id: string, weight: string): void {
    this.draft = this.draft.map((each) =>
      each.id === id ? { ...each, weight } : each,
    );
  }

  @action
  setClosesAt(id: string, closes_at: string): void {
    this.draft = this.draft.map((each) =>
      each.id === id ? { ...each, closes_at } : each,
    );
  }

  @action
  setName(id: string, name: string): void {
    this.draft = this.draft.map((each) =>
      each.id === id ? { ...each, name } : each,
    );
  }

  /** Swaps a session with the one above (-1) or below (1) it (B51). */
  @action
  move(index: number, by: 1 | -1): void {
    const draft = [...this.draft];
    const [session] = draft.splice(index, 1);
    draft.splice(index + by, 0, session!);
    this.draft = draft;
  }

  isLast = (index: number): boolean => index === this.draft.length - 1;

  @action
  toggle(id: string): void {
    this.draft = this.draft.map((each) =>
      each.id === id ? { ...each, is_on: !each.is_on } : each,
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
              <ul class="flex flex-col gap-4">
                {{#each this.draft as |session index|}}
                  <li
                    class="flex flex-wrap items-center gap-x-4 gap-y-3 border-t border-line pt-4 first:border-0 first:pt-0"
                  >
                    <TextInput
                      class="w-36!"
                      maxlength="30"
                      required
                      aria-label="Session name"
                      @value={{session.name}}
                      @onInput={{fn this.setName session.id}}
                      data-test-session-name={{session.id}}
                    />
                    <button
                      type="button"
                      class="{{choiceClasses session.is_on}}
                        min-w-20 justify-center focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
                      aria-pressed={{if session.is_on "true" "false"}}
                      aria-label="{{session.name}} on"
                      data-test-session={{session.id}}
                      {{on "click" (fn this.toggle session.id)}}
                    >{{if session.is_on "✓ On" "Off"}}</button>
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
                        @onInput={{fn this.setWeight session.id}}
                        data-test-weight={{session.id}}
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
                        @onInput={{fn this.setClosesAt session.id}}
                        data-test-closes-at={{session.id}}
                      />
                    </label>
                    <span
                      class="flex items-center gap-2 text-[13px] text-muted"
                    >
                      Default for everyone
                      <MealStepper
                        @name={{session.name}}
                        @key={{session.id}}
                        @value={{this.defaultOf session.id}}
                        @onLess={{fn this.stepDefault session.id -1}}
                        @onMore={{fn this.stepDefault session.id 1}}
                      />
                    </span>
                    <span class="flex items-center gap-1">
                      <Button
                        @variant="outline"
                        class="px-3!"
                        disabled={{unless index true}}
                        aria-label="Move {{session.name}} up"
                        data-test-move-up={{session.id}}
                        {{on "click" (fn this.move index -1)}}
                      >↑</Button>
                      <Button
                        @variant="outline"
                        class="px-3!"
                        disabled={{if (this.isLast index) true}}
                        aria-label="Move {{session.name}} down"
                        data-test-move-down={{session.id}}
                        {{on "click" (fn this.move index 1)}}
                      >↓</Button>
                    </span>
                    <Button
                      @variant="danger-link"
                      data-test-remove-session={{session.id}}
                      {{on "click" (fn this.askToRemove session)}}
                    >Remove</Button>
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
          <div class="flex flex-wrap items-center gap-3">
            <Button
              type="submit"
              disabled={{unless this.changed true}}
              data-test-save-sessions
            >Save sessions</Button>
            <Button
              @variant="outline"
              data-test-add-session
              {{on "click" this.openAdd}}
            >+ Add a session</Button>
          </div>
        </form>
        {{#if this.removing}}
          <ConfirmDialog
            @title="Remove {{this.removing.name}}?"
            @confirm="Remove"
            @onConfirm={{this.remove}}
            @onCancel={{this.keep}}
            data-test-remove-session-dialog
          >
            <p class="text-sm leading-normal">From today it takes no meals. Its
              past meals stay in the grid and in billable meals.</p>
          </ConfirmDialog>
        {{/if}}
        {{#if this.adding}}
          <NewSessionDialog
            @onAdded={{this.added}}
            @onClose={{this.closeAdd}}
          />
        {{/if}}
      {{else}}
        <h2 class="text-[15px] font-semibold">Meal sessions</h2>
        <ul class="flex flex-col gap-1 text-sm">
          {{#each this.saved as |session|}}
            <li data-test-session-line={{session.id}}>{{sessionLine
                session
                this.savedDefaults
              }}</li>
          {{/each}}
        </ul>
      {{/if}}
    </Card>
  </template>
}
