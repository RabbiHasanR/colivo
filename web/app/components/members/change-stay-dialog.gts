import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MembersService from '../../services/members';
import type { Member, Stay, StaysChanged } from '../../services/members';
import { changedFields } from '../../utils/changes';
import { addDays } from '../../utils/dates';
import { daysAdded, mealsEntered, type TypedMeals } from '../../utils/stays';
import type { MealSession } from '../../services/meals';
import StayMeals from './stay-meals';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import Button from '../ui/button';
import DateInput from '../ui/date-input';
import Dialog from '../ui/dialog';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Notice from '../ui/notice';
import Stack from '../ui/stack';

interface ChangeStayDialogSignature {
  Args: {
    member: Member;
    stay: Stay;
    /** The sessions that are on, for the meals of the days added (B10). */
    sessions: MealSession[];
    /** Today where the home is. */
    today: string;
    onDone: (answer: StaysChanged) => void;
    onCancel: () => void;
  };
}

/**
 * Change a stay's start and, once it ended, the day they left (B6). Only
 * what changed is sent.
 */
export default class ChangeStayDialog extends Component<ChangeStayDialogSignature> {
  @service declare members: MembersService;

  /** What was typed, if anything; until then the stay's own dates. */
  @tracked typedStart: string | null = null;
  @tracked typedEnd: string | null = null;
  @tracked refusal: Refusal | null = null;
  /** The meals typed for the days added. */
  @tracked typedMeals: TypedMeals = {};

  get startsOn(): string {
    return this.typedStart ?? this.args.stay.starts_on;
  }

  /** Their last day here, as people count it: the day before they left. */
  get lastDay(): string {
    const { ends_on } = this.args.stay;
    return this.typedEnd ?? (ends_on ? addDays(ends_on, -1) : '');
  }

  /** The day they left, as the API keeps it: the day after the last. */
  get endsOn(): string {
    return this.lastDay ? addDays(this.lastDay, 1) : '';
  }

  /** The days these dates add, whose meals are asked for (B10). */
  get daysAdded(): string[] {
    const { stay, today } = this.args;
    return daysAdded(stay, this.startsOn, this.endsOn || null, today);
  }

  @action typeMeal(key: string, value: string): void {
    this.typedMeals = { ...this.typedMeals, [key]: value };
  }

  @action setStartsOn(value: string): void {
    this.typedStart = value;
  }

  @action setEndsOn(value: string): void {
    this.typedEnd = value;
  }

  @action
  async save(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const { member, stay } = this.args;
    const changes = changedFields(
      { starts_on: stay.starts_on, ends_on: stay.ends_on ?? '' },
      { starts_on: this.startsOn, ends_on: this.endsOn },
    );
    this.refusal = null;
    let answer: StaysChanged;
    try {
      const ids = this.args.sessions.map((each) => each.id);
      answer = await this.members.changeStay(member.id, stay.id, {
        ...changes,
        meals: mealsEntered(this.typedMeals, this.daysAdded, ids),
      });
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onDone(answer);
  }

  <template>
    <Dialog
      @title="{{@member.name}}'s stay"
      @onClose={{@onCancel}}
      data-test-change-stay-dialog
    >
      <form {{on "submit" this.save}}>
        <Stack>
          <Notice @tone="warning" data-test-change-stay-warning>
            Meals on days outside the new dates are removed.
          </Notice>
          <Field @label="Started on" as |id|>
            <DateInput
              id={{id}}
              required
              @value={{this.startsOn}}
              @onInput={{this.setStartsOn}}
              data-test-stay-starts-on
            />
          </Field>
          {{#if @stay.ends_on}}
            <Field @label="Last day here" as |id|>
              <DateInput
                id={{id}}
                required
                @value={{this.lastDay}}
                @onInput={{this.setEndsOn}}
                data-test-stay-ends-on
              />
            </Field>
          {{/if}}
          {{#if this.daysAdded.length}}
            <StayMeals
              @days={{this.daysAdded}}
              @sessions={{@sessions}}
              @typed={{this.typedMeals}}
              @onInput={{this.typeMeal}}
            />
          {{/if}}
          {{#if this.refusal.message}}
            <FormError data-test-change-stay-error>
              {{this.refusal.message}}
            </FormError>
          {{/if}}
          <div class="flex flex-wrap justify-end gap-2">
            <Button
              @variant="secondary"
              data-test-change-stay-cancel
              {{on "click" @onCancel}}
            >Cancel</Button>
            <Button type="submit" data-test-change-stay-save>Save</Button>
          </div>
        </Stack>
      </form>
    </Dialog>
  </template>
}
