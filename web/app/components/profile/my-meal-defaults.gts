import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import type { MealDefaults } from '../../services/meals';
import { OWN_MOST, myDefaultsIn, stepped } from '../../utils/meals';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import Button from '../ui/button';
import Card from '../ui/card';
import FormError from '../ui/form-error';
import MealStepper from '../meals/meal-stepper';

type SessionDefault = MealDefaults['sessions'][number];

interface MyMealDefaultsSignature {
  Args: { defaults: MealDefaults };
}

/**
 * My default meals on My profile (B44, B46): a stepper per session that is
 * on, "Use the home's default", and one save.
 */
export default class MyMealDefaults extends Component<MyMealDefaultsSignature> {
  @service declare meals: MealsService;

  /** The last save's answer, once there is one. */
  @tracked answer: MealDefaults | null = null;

  /** The defaults as last saved: the answer, else as the page read them. */
  get saved(): MealDefaults {
    return this.answer ?? this.args.defaults;
  }
  /** Counts pressed but not saved yet, by session id. */
  @tracked pressed: Record<string, string> = {};
  /** "Use the home's default" as switched but not saved yet. */
  @tracked switched: boolean | null = null;
  /** Why the API refused the last save. */
  @tracked refusal: Refusal | null = null;

  /** Whether the home's default counts for me, as the switch shows it. */
  get usesHome(): boolean {
    return this.switched ?? this.saved.uses_home_default;
  }

  get sessions(): SessionDefault[] {
    return this.saved.sessions.filter((each) => each.is_on);
  }

  /** A session's count: pressed, else my own, else the home's if I use it. */
  count = (session: SessionDefault): string =>
    this.pressed[session.meal_session_id] ??
    session.mine ??
    (this.usesHome ? session.home : '0');

  @action step(session: SessionDefault, by: 1 | -1): void {
    this.pressed = {
      ...this.pressed,
      [session.meal_session_id]: stepped(this.count(session), by, OWN_MOST),
    };
  }

  @action switchHome(event: Event): void {
    this.switched = (event.target as HTMLInputElement).checked;
  }

  @action async save(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const counts = Object.fromEntries(
      this.sessions.map((each) => [each.meal_session_id, this.count(each)]),
    );
    this.refusal = null;
    try {
      this.answer = await this.meals.saveMyDefaults(
        myDefaultsIn(this.saved.sessions, counts, this.usesHome),
      );
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.pressed = {};
    this.switched = null;
  }

  <template>
    <Card
      class="flex max-w-[720px] min-w-0 flex-col gap-4 p-4"
      aria-labelledby="my-defaults-title"
      data-test-my-defaults
    >
      <h2 id="my-defaults-title" class="text-base font-semibold">My default
        meals</h2>
      <form class="flex flex-col gap-4" {{on "submit" this.save}}>
        <ul class="flex flex-col gap-2">
          {{#each this.sessions as |session|}}
            <li class="flex items-center justify-between gap-3">
              <span class="text-sm">{{session.name}}</span>
              <MealStepper
                @name={{session.name}}
                @key={{session.meal_session_id}}
                @value={{this.count session}}
                @onLess={{fn this.step session -1}}
                @onMore={{fn this.step session 1}}
              />
            </li>
          {{/each}}
        </ul>
        <label
          class="flex min-h-12 items-center justify-between gap-3 border-t border-line text-sm"
        >
          <span>Use the home's default</span>
          <input
            type="checkbox"
            class="size-5 accent-primary"
            checked={{this.usesHome}}
            data-test-use-home-default
            {{on "change" this.switchHome}}
          />
        </label>
        {{#if this.refusal.message}}
          <FormError
            data-test-defaults-error
          >{{this.refusal.message}}</FormError>
        {{/if}}
        <div>
          <Button type="submit" data-test-save-my-defaults>Save my defaults</Button>
        </div>
      </form>
    </Card>
  </template>
}
