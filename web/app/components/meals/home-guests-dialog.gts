import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import { dayMonth } from '../../utils/dates';
import { sessionName, steppedGuests } from '../../utils/meals';
import Button from '../ui/button';
import FormDialog from '../ui/form-dialog';
import MealStepper from './meal-stepper';

interface HomeGuestsDialogSignature {
  Args: {
    /** The sessions of the day, in order. */
    sessions: { id: string; kind: string }[];
    /** The date: `2026-11-21`. */
    day: string;
    /** The day's home guests now, by session id; none is 0. */
    saved: Record<string, number>;
    onClose: () => void;
  };
}

/**
 * A day's home guests, opened from the grid (B17): a stepper per session;
 * Save sends one save per session that changed.
 */
export default class HomeGuestsDialog extends Component<HomeGuestsDialogSignature> {
  @service declare meals: MealsService;

  /** Counts pressed so far, by session id; until then, the day's. */
  @tracked pressed: Record<string, number> = {};

  saved = (sessionId: string): number => this.args.saved[sessionId] ?? 0;

  count = (sessionId: string): number =>
    this.pressed[sessionId] ?? this.saved(sessionId);

  @action step(sessionId: string, by: 1 | -1): void {
    this.pressed = {
      ...this.pressed,
      [sessionId]: steppedGuests(this.count(sessionId), by),
    };
  }

  @action async save(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    for (const session of this.args.sessions) {
      const home_guests = this.count(session.id);
      if (home_guests === this.saved(session.id)) continue;
      await this.meals.saveHomeGuests({
        meal_session_id: session.id,
        served_on: this.args.day,
        home_guests,
      });
    }
    this.args.onClose();
  }

  <template>
    <FormDialog
      @title="Home guests · {{dayMonth @day}}"
      @onClose={{@onClose}}
      data-test-home-guests-dialog
    >
      <form class="flex flex-col gap-3" {{on "submit" this.save}}>
        {{#each @sessions as |session|}}
          <div class="flex items-center justify-between gap-3">
            <span class="text-[15px] font-medium">{{sessionName
                session.kind
              }}</span>
            <MealStepper
              @name={{session.kind}}
              @value="{{this.count session.id}}"
              @onLess={{fn this.step session.id -1}}
              @onMore={{fn this.step session.id 1}}
            />
          </div>
        {{/each}}
        <Button
          type="submit"
          class="mt-2 w-full"
          data-test-home-guests-save
        >Save</Button>
      </form>
    </FormDialog>
  </template>
}
