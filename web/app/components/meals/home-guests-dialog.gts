import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import { dayMonth } from '../../utils/dates';
import { steppedGuests } from '../../utils/meals';
import { refusalFrom } from '../../utils/refusal';
import Button from '../ui/button';
import FormDialog from '../ui/form-dialog';
import FormError from '../ui/form-error';
import MealStepper from './meal-stepper';

interface HomeGuestsDialogSignature {
  Args: {
    /** The sessions of the day, in order. */
    sessions: { id: string; name: string }[];
    /** The date: `2026-11-21`. */
    day: string;
    /** The day's home guests now, by session id; none is 0. */
    saved: Record<string, number>;
    onClose: () => void;
  };
}

/**
 * A day's home guests, opened from the grid (B17): a stepper per session;
 * Save sends the sessions that changed in one save (B72).
 */
export default class HomeGuestsDialog extends Component<HomeGuestsDialogSignature> {
  @service declare meals: MealsService;

  /** Counts pressed so far, by session id; until then, the day's. */
  @tracked pressed: Record<string, number> = {};

  /** Why the save was refused; the popup stays open to show it. */
  @tracked refusal: string | null = null;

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
    const changed = this.args.sessions
      .filter((session) => this.count(session.id) !== this.saved(session.id))
      .map((session) => ({
        meal_session_id: session.id,
        home_guests: this.count(session.id),
      }));
    this.refusal = null;
    try {
      if (changed.length > 0) {
        await this.meals.saveHomeGuests({
          served_on: this.args.day,
          sessions: changed,
        });
      }
    } catch (error) {
      const refusal = refusalFrom(error);
      if (!refusal) throw error;
      this.refusal = refusal.message;
      return;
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
            <span class="text-[15px] font-medium">{{session.name}}</span>
            <MealStepper
              @name={{session.name}}
              @key={{session.id}}
              @value="{{this.count session.id}}"
              @onLess={{fn this.step session.id -1}}
              @onMore={{fn this.step session.id 1}}
            />
          </div>
        {{/each}}
        {{#if this.refusal}}
          <FormError data-test-home-guests-refusal>{{this.refusal}}</FormError>
        {{/if}}
        <Button
          type="submit"
          class="mt-2 w-full"
          data-test-home-guests-save
        >Save</Button>
      </form>
    </FormDialog>
  </template>
}
