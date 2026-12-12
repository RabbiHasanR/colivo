import Component from '@glimmer/component';
import type Owner from '@ember/owner';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import type {
  AwayChangeFields,
  AwayChanged,
  AwayDay,
  AwayFields,
} from '../../services/meals';
import { refusalFrom } from '../../utils/refusal';
import Button from '../ui/button';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import TextInput from '../ui/text-input';

interface AwayFormSignature {
  Args: {
    /** From, when adding: `2026-11-21`. */
    from: string;
    /** Said under From: when a member's days before today wait (B15). */
    fromHint?: string;
    /** Whose away days; none for mine. */
    membershipId?: string;
    /** The away days to change; none while adding. */
    away?: AwayDay | null;
    onSaved: (answer: AwayChanged) => void;
  };
  /** Shown between the refusal and Save. */
  Blocks: { default: [] };
}

/**
 * Away days' From, To and note (B1, B5, B11): an add, or a change of only
 * what differs. A refusal shows here, with what was typed.
 */
export default class AwayForm extends Component<AwayFormSignature> {
  @service declare meals: MealsService;

  @tracked from: string;
  @tracked to: string;
  @tracked note: string;
  /** Why the save was refused. */
  @tracked refusal: string | null = null;

  constructor(owner: Owner, args: AwayFormSignature['Args']) {
    super(owner, args);
    this.from = args.away?.first_day ?? args.from;
    this.to = args.away?.last_day ?? '';
    this.note = args.away?.note ?? '';
  }

  /** What Save sends: whose only when named, the note only when typed. */
  get fields(): AwayFields {
    const note = this.note.trim();
    const { membershipId } = this.args;
    return {
      ...(membershipId ? { membership_id: membershipId } : {}),
      first_day: this.from,
      last_day: this.to,
      ...(note ? { note } : {}),
    };
  }

  /** What a change sends: only the fields that differ from the away days. */
  changedFields(away: AwayDay): AwayChangeFields {
    const { first_day, last_day, note } = this.fields;
    return {
      ...(first_day !== away.first_day ? { first_day } : {}),
      ...(last_day !== away.last_day ? { last_day } : {}),
      ...((note ?? null) !== away.note ? { note: note ?? null } : {}),
    };
  }

  @action pickFrom(value: string): void {
    this.from = value;
  }

  @action setTo(value: string): void {
    this.to = value;
  }

  @action setNote(value: string): void {
    this.note = value;
  }

  @action async save(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const { away } = this.args;
    this.refusal = null;
    let answer: AwayChanged;
    try {
      answer = away
        ? await this.meals.changeAway(away, this.changedFields(away))
        : await this.meals.addAway(this.fields);
    } catch (error) {
      const refusal = refusalFrom(error);
      if (!refusal) throw error;
      this.refusal = refusal.message;
      return;
    }
    this.args.onSaved(answer);
  }

  <template>
    <form class="flex flex-col gap-3" {{on "submit" this.save}}>
      <Field @label="From" @hint={{@fromHint}} as |id|>
        <DateInput
          id={{id}}
          @value={{this.from}}
          @onInput={{this.pickFrom}}
          data-test-away-from
        />
      </Field>
      <Field @label="To" as |id|>
        <DateInput
          id={{id}}
          min={{this.from}}
          @value={{this.to}}
          @onInput={{this.setTo}}
          data-test-away-to
        />
      </Field>
      <Field @label="Note (optional)" as |id|>
        <TextInput
          id={{id}}
          maxlength="200"
          @value={{this.note}}
          @onInput={{this.setNote}}
          data-test-away-note
        />
      </Field>
      {{#if this.refusal}}
        <FormError data-test-away-refusal>{{this.refusal}}</FormError>
      {{/if}}
      {{yield}}
      <Button
        type="submit"
        class="mt-2 w-full"
        data-test-away-save
      >Save</Button>
    </form>
  </template>
}
