import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import type { ConfirmFields, MealMonth } from '../../services/meals';
import { monthEnd } from '../../utils/months';
import { eq } from '../../utils/template';
import Button from '../ui/button';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormDialog from '../ui/form-dialog';
import { SEGMENT_TRACK, segmentClasses } from '../ui/segment-classes';

type Choice = 'date' | 'range' | 'month';
type DateField = 'date' | 'from' | 'to';

const CHOICES: { value: Choice; label: string }[] = [
  { value: 'date', label: 'One date' },
  { value: 'range', label: 'From – to' },
  { value: 'month', label: 'The whole month' },
];

/**
 * Confirm… on the Meals page (B37): a popup to confirm every session that
 * is on, on one date, from one date to another, or in the grid's whole
 * month up to today, in one request. For the owner and managers only: the
 * page decides.
 */
export default class ConfirmRange extends Component<{
  Args: { grid: MealMonth };
}> {
  @service declare meals: MealsService;

  @tracked isOpen = false;
  @tracked choice: Choice = 'date';
  /** Dates typed so far; until then, today, and the month's 1st to today. */
  @tracked typed: Partial<Record<DateField, string>> = {};

  get date(): string {
    return this.typed.date ?? this.args.grid.today;
  }

  get from(): string {
    return this.typed.from ?? this.args.grid.month;
  }

  get to(): string {
    return this.typed.to ?? this.args.grid.today;
  }

  /** What Confirm sends for the choice. */
  get fields(): ConfirmFields {
    if (this.choice === 'range')
      return { served_on: this.from, until: this.to };
    if (this.choice === 'date') return { served_on: this.date };
    const { month, today } = this.args.grid;
    const end = monthEnd(month);
    return { served_on: month, until: today < end ? today : end };
  }

  @action open(): void {
    this.isOpen = true;
  }

  @action close(): void {
    this.isOpen = false;
  }

  @action choose(choice: Choice): void {
    this.choice = choice;
  }

  @action type(field: DateField, value: string): void {
    this.typed = { ...this.typed, [field]: value };
  }

  @action async confirm(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    await this.meals.confirmMeals(this.fields);
    this.close();
  }

  <template>
    <Button
      @variant="outline"
      data-test-confirm-range
      {{on "click" this.open}}
    >Confirm…</Button>
    {{#if this.isOpen}}
      <FormDialog
        @title="Confirm meals"
        @onClose={{this.close}}
        data-test-confirm-range-dialog
      >
        <form class="flex flex-col gap-3" {{on "submit" this.confirm}}>
          <div
            role="group"
            aria-label="Which dates"
            class="{{SEGMENT_TRACK}} grid grid-cols-3"
          >
            {{#each CHOICES as |option|}}
              <button
                type="button"
                class={{segmentClasses (eq this.choice option.value)}}
                aria-pressed={{if (eq this.choice option.value) "true" "false"}}
                data-test-confirm-choice={{option.value}}
                {{on "click" (fn this.choose option.value)}}
              >{{option.label}}</button>
            {{/each}}
          </div>
          {{#if (eq this.choice "range")}}
            <div class="grid grid-cols-2 gap-3">
              <Field @label="From" as |id|>
                <DateInput
                  id={{id}}
                  @value={{this.from}}
                  @onInput={{fn this.type "from"}}
                  data-test-confirm-from
                />
              </Field>
              <Field @label="To" as |id|>
                <DateInput
                  id={{id}}
                  @value={{this.to}}
                  @onInput={{fn this.type "to"}}
                  data-test-confirm-to
                />
              </Field>
            </div>
          {{else if (eq this.choice "date")}}
            <Field @label="Date" as |id|>
              <DateInput
                id={{id}}
                @value={{this.date}}
                @onInput={{fn this.type "date"}}
                data-test-confirm-date
              />
            </Field>
          {{/if}}
          <Button
            type="submit"
            class="mt-2 w-full"
            data-test-confirm-range-submit
          >Confirm</Button>
        </form>
      </FormDialog>
    {{/if}}
  </template>
}
