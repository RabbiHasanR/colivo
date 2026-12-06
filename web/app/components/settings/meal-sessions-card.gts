import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import type { MealSession, MealSessionFields } from '../../services/meals';
import { onOffText, sessionName } from '../../utils/meals';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import { eq } from '../../utils/template';
import Button from '../ui/button';
import FormError from '../ui/form-error';
import { choiceClasses } from '../ui/choice-classes';

/** How many meals a breakfast counts as (B28), as the API writes them. */
const WEIGHTS = [
  { value: '0.5', label: 'Half a meal' },
  { value: '1.0', label: '1 meal' },
];

/** Sessions as the card changes and saves them. */
function fieldsOf(sessions: MealSession[]): MealSessionFields[] {
  return sessions.map(({ kind, is_on, weight }) => ({ kind, is_on, weight }));
}

interface MealSessionsCardSignature {
  Args: {
    sessions: MealSession[];
    /** The owner changes them; managers and members read them (B30). */
    canChange: boolean;
  };
}

/** Meal sessions on Home rules (colivo-design/web/WebSettings.html). */
export default class MealSessionsCard extends Component<MealSessionsCardSignature> {
  @service declare meals: MealsService;

  /** The sessions as last saved, and as the owner is changing them. */
  @tracked saved: MealSessionFields[] = fieldsOf(this.args.sessions);
  @tracked draft: MealSessionFields[] = this.saved;
  /** Why the API refused the last save: at least one stays on (B27). */
  @tracked refusal: Refusal | null = null;

  /** Save sessions is on once something differs from what is saved. */
  get changed(): boolean {
    return JSON.stringify(this.draft) !== JSON.stringify(this.saved);
  }

  readonly weights = WEIGHTS;

  /** What a breakfast counts as in the draft. */
  get breakfastWeight(): string {
    return String(this.draft.find((each) => each.kind === 'breakfast')?.weight);
  }

  /** "Breakfast counts as half a meal", for those who can't change it. */
  get breakfastWeightText(): string {
    const chosen = WEIGHTS.find((each) => each.value === this.breakfastWeight);
    return `Breakfast counts as ${chosen?.label.toLowerCase()}`;
  }

  @action
  chooseBreakfastWeight(weight: string): void {
    this.draft = this.draft.map((each) =>
      each.kind === 'breakfast' ? { ...each, weight } : each,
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
    let sessions: MealSession[];
    try {
      sessions = await this.meals.saveSessions(this.draft);
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.saved = fieldsOf(sessions);
    this.draft = this.saved;
  }

  <template>
    {{#if @canChange}}
      <form data-test-meal-sessions {{on "submit" this.save}}>
        <fieldset>
          <legend>Meal sessions</legend>
          <p>Meals the home serves each day. Turning one off keeps its past
            entries.</p>
          <div class="flex flex-wrap gap-2">
            {{#each this.draft as |session|}}
              <button
                type="button"
                class={{choiceClasses session.is_on}}
                aria-pressed={{if session.is_on "true" "false"}}
                data-test-session={{session.kind}}
                {{on "click" (fn this.toggle session.kind)}}
              >{{if session.is_on "✓ "}}{{sessionName session.kind}}</button>
            {{/each}}
          </div>
        </fieldset>
        <fieldset>
          <legend>Breakfast counts as</legend>
          <p>Lunch and dinner count as 1 meal each. A change applies to this
            whole month; closed months keep theirs.</p>
          <div class="flex flex-wrap gap-2">
            {{#each this.weights as |weight|}}
              <label
                class={{choiceClasses (eq weight.value this.breakfastWeight)}}
              >
                <input
                  type="radio"
                  class="sr-only"
                  name="breakfast_weight"
                  value={{weight.value}}
                  checked={{eq weight.value this.breakfastWeight}}
                  data-test-breakfast-weight={{weight.value}}
                  {{on "change" (fn this.chooseBreakfastWeight weight.value)}}
                />
                {{weight.label}}
              </label>
            {{/each}}
          </div>
        </fieldset>
        {{#if this.refusal.message}}
          <FormError
            data-test-sessions-error
          >{{this.refusal.message}}</FormError>
        {{/if}}
        <Button
          type="submit"
          disabled={{unless this.changed true}}
          data-test-save-sessions
        >Save sessions</Button>
      </form>
    {{else}}
      <p data-test-sessions-text>{{onOffText this.saved}}</p>
      <p data-test-breakfast-weight-text>{{this.breakfastWeightText}}</p>
    {{/if}}
  </template>
}
