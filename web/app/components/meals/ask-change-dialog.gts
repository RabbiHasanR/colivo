import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import type { TodaySession } from '../../services/meals';
import { OWN_MOST, inSentence, stepped } from '../../utils/meals';
import { refusalFrom } from '../../utils/refusal';
import Button from '../ui/button';
import FormDialog from '../ui/form-dialog';
import FormError from '../ui/form-error';
import MealStepper from './meal-stepper';

interface AskChangeDialogSignature {
  Args: {
    /** The session: from Home's today, or a grid column (B86). */
    session: Pick<TodaySession, 'id' | 'name'>;
    /** The date: `2026-11-21`. */
    day: string;
    /** My meals in the session now, as the API sends them. */
    own: string;
    guests: string;
    onClose: () => void;
  };
}

/**
 * Ask the owner or a manager to change my meals in a locked session (B40):
 * Own and Guests in half steps; Send sends one request.
 */
export default class AskChangeDialog extends Component<AskChangeDialogSignature> {
  @service declare meals: MealsService;

  /** Counts pressed so far; until then, my meals now. */
  @tracked pressedOwn: string | null = null;
  @tracked pressedGuests: string | null = null;
  /** Why the request was refused; the popup stays open to show it. */
  @tracked refusal: string | null = null;

  get own(): string {
    return this.pressedOwn ?? this.args.own;
  }

  get guests(): string {
    return this.pressedGuests ?? this.args.guests;
  }

  @action stepOwn(by: 1 | -1): void {
    this.pressedOwn = stepped(this.own, by, OWN_MOST);
  }

  @action stepGuests(by: 1 | -1): void {
    this.pressedGuests = stepped(this.guests, by, Infinity);
  }

  @action async send(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    try {
      await this.meals.askChange({
        meal_session_id: this.args.session.id,
        served_on: this.args.day,
        own: this.own,
        guests: this.guests,
      });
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
      @title="Ask to change {{inSentence @session.name}}"
      @onClose={{@onClose}}
      data-test-ask-dialog
    >
      <form class="flex flex-col gap-3" {{on "submit" this.send}}>
        <div class="flex items-center justify-between gap-3">
          <span class="text-[15px] font-medium">Own</span>
          <MealStepper
            @name="own"
            @key="own"
            @value={{this.own}}
            @onLess={{fn this.stepOwn -1}}
            @onMore={{fn this.stepOwn 1}}
          />
        </div>
        <div class="flex items-center justify-between gap-3">
          <span class="text-[15px] font-medium">Guests</span>
          <MealStepper
            @name="guests"
            @key="guests"
            @value={{this.guests}}
            @onLess={{fn this.stepGuests -1}}
            @onMore={{fn this.stepGuests 1}}
          />
        </div>
        {{#if this.refusal}}
          <FormError data-test-ask-refusal>{{this.refusal}}</FormError>
        {{/if}}
        <Button
          type="submit"
          class="mt-2 w-full"
          data-test-ask-send
        >Send</Button>
      </form>
    </FormDialog>
  </template>
}
