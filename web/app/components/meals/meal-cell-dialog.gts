import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import type { GridMember, GridSession } from '../../services/meals';
import { dayMonth } from '../../utils/dates';
import { OWN_MOST, mealCount, stepped } from '../../utils/meals';
import { refusalFrom } from '../../utils/refusal';
import Button from '../ui/button';
import FormDialog from '../ui/form-dialog';
import FormError from '../ui/form-error';
import MealStepper from './meal-stepper';

interface MealCellDialogSignature {
  Args: {
    /** A member of the grid or of today's meals on Home (B69). */
    member: Pick<GridMember, 'membership_id' | 'name'>;
    session: Pick<GridSession, 'id' | 'name'>;
    /** The cell's date: `2026-11-20`. */
    day: string;
    /** The cell's meals now, as the API sends them. */
    own: string;
    guests: string;
    onClose: () => void;
  };
}

/**
 * One cell of the meal grid, or of today's meals on Home for the owner and
 * managers (B69), opened to change its meals (B15): own meals
 * in half steps up to 10 (B35), guests in half steps, saved together.
 */
export default class MealCellDialog extends Component<MealCellDialogSignature> {
  @service declare meals: MealsService;

  /** Counts pressed so far; until then, the cell's. */
  @tracked pressedOwn: string | null = null;
  @tracked pressedGuests: string | null = null;

  get own(): string {
    return this.pressedOwn ?? this.args.own;
  }

  get guests(): string {
    return this.pressedGuests ?? this.args.guests;
  }
  /** Why the save was refused; the popup stays open to show it. */
  @tracked refusal: string | null = null;

  /** Save is on once a count differs from the cell's ("1.0" is 1). */
  get changed(): boolean {
    return (
      mealCount(this.own) !== mealCount(this.args.own) ||
      mealCount(this.guests) !== mealCount(this.args.guests)
    );
  }

  @action stepOwn(by: 1 | -1): void {
    this.pressedOwn = stepped(this.own, by, OWN_MOST);
  }

  @action stepGuests(by: 1 | -1): void {
    this.pressedGuests = stepped(this.guests, by, Infinity);
  }

  @action async save(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    try {
      await this.meals.saveMeals({
        membership_id: this.args.member.membership_id,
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
      @title="{{@member.name}} · {{@session.name}} · {{dayMonth @day}}"
      @onClose={{@onClose}}
      data-test-meal-dialog
    >
      <form class="flex flex-col gap-3" {{on "submit" this.save}}>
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
          <FormError data-test-meal-refusal>{{this.refusal}}</FormError>
        {{/if}}
        <Button
          type="submit"
          disabled={{unless this.changed true}}
          class="mt-2 w-full"
          data-test-meal-save
        >Save</Button>
      </form>
    </FormDialog>
  </template>
}
