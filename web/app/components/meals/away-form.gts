import Component from '@glimmer/component';
import type Owner from '@ember/owner';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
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
    /** The sessions that are on, each with a guest meals field (B18). */
    sessions: { id: string; name: string }[];
    /**
     * Today, when days added before it are a request, which takes no guest
     * meals (a member's, B15); none when any day takes them.
     */
    requestBefore?: string;
    onSaved: (answer: AwayChanged) => void;
  };
  /** Shown between the refusal and Save. */
  Blocks: { default: [] };
}

/**
 * Away days' From, To, note and guest meals per session (B1, B5, B11,
 * B18): an add, or a change of only what differs. A refusal shows here,
 * with what was typed.
 */
export default class AwayForm extends Component<AwayFormSignature> {
  @service declare meals: MealsService;

  @tracked from: string;
  @tracked to: string;
  @tracked note: string;
  /** Guest meals typed, by session; a session left empty keeps its own. */
  @tracked guests: Record<string, string> = {};
  /** Why the save was refused. */
  @tracked refusal: string | null = null;

  constructor(owner: Owner, args: AwayFormSignature['Args']) {
    super(owner, args);
    this.from = args.away?.first_day ?? args.from;
    this.to = args.away?.last_day ?? '';
    this.note = args.away?.note ?? '';
  }

  /** Whether the days take guest meals: not a request's (B15, B18). */
  get takesGuests(): boolean {
    const { away, requestBefore } = this.args;
    return Boolean(away) || !requestBefore || this.from >= requestBefore;
  }

  /** The guest meals typed, in the sessions' order; none when not taken. */
  get guestMeals(): NonNullable<AwayFields['guests']> {
    if (!this.takesGuests) return [];
    return this.args.sessions
      .map(({ id }) => ({
        meal_session_id: id,
        guests: this.guests[id]?.trim() ?? '',
      }))
      .filter(({ guests }) => guests !== '');
  }

  /**
   * What Save sends: whose only when named, the note and guest meals only
   * when typed.
   */
  get fields(): AwayFields {
    const note = this.note.trim();
    const guests = this.guestMeals;
    const { membershipId } = this.args;
    return {
      ...(membershipId ? { membership_id: membershipId } : {}),
      first_day: this.from,
      last_day: this.to,
      ...(note ? { note } : {}),
      ...(guests.length ? { guests } : {}),
    };
  }

  /**
   * What a change sends: only the fields that differ from the away days,
   * and the guest meals typed.
   */
  changedFields(away: AwayDay): AwayChangeFields {
    const { first_day, last_day, note, guests } = this.fields;
    return {
      ...(first_day !== away.first_day ? { first_day } : {}),
      ...(last_day !== away.last_day ? { last_day } : {}),
      ...((note ?? null) !== away.note ? { note: note ?? null } : {}),
      ...(guests ? { guests } : {}),
    };
  }

  /** The guest meals typed for a session; empty when none. */
  guestsOf = (sessionId: string): string => this.guests[sessionId] ?? '';

  @action setGuests(sessionId: string, value: string): void {
    this.guests = { ...this.guests, [sessionId]: value };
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
      {{#if this.takesGuests}}
        <div class="grid grid-cols-2 gap-3">
          {{#each @sessions as |meal|}}
            <Field
              @label="Guest meals · {{meal.name}}"
              data-test-away-guests-label={{meal.id}}
              as |id|
            >
              <TextInput
                id={{id}}
                inputmode="decimal"
                @value={{this.guestsOf meal.id}}
                @onInput={{fn this.setGuests meal.id}}
                data-test-away-guests={{meal.id}}
              />
            </Field>
          {{/each}}
        </div>
      {{/if}}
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
