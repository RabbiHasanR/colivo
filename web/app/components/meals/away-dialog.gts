import Component from '@glimmer/component';
import type Owner from '@ember/owner';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import { waitForPromise } from '@ember/test-waiters';
import type MealsService from '../../services/meals';
import type { AwayDay, AwayFields, TodaySession } from '../../services/meals';
import { awaySkippedText } from '../../utils/away';
import { daysText } from '../../utils/meals';
import Button from '../ui/button';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormDialog from '../ui/form-dialog';
import TextInput from '../ui/text-input';

interface AwayDialogSignature {
  Args: {
    /** Today in the home: `2026-11-21`. */
    today: string;
    /** The sessions that are on today, to name the meals left as they were. */
    sessions: TodaySession[];
    onClose: () => void;
  };
}

/** Away days as their line reads: "21–23 Nov · Visiting family". */
function awayText(away: AwayDay): string {
  const days = daysText(away.first_day, away.last_day);
  return away.note ? `${days} · ${away.note}` : days;
}

/**
 * I'm away (B1, B2): my away days, and adding them from today to a day,
 * with an optional note.
 */
export default class AwayDialog extends Component<AwayDialogSignature> {
  @service declare meals: MealsService;

  /** My away days; none until read. */
  @tracked list: AwayDay[] = [];
  /** The From date picked; until then, today. */
  @tracked pickedFrom: string | null = null;
  @tracked to = '';
  @tracked note = '';
  /** The meals the save left as they were; the popup stays open to say so. */
  @tracked skipped: string | null = null;

  constructor(owner: Owner, args: AwayDialogSignature['Args']) {
    super(owner, args);
    void this.readList();
  }

  /** Read my away days: from the cache while fresh. */
  async readList(): Promise<void> {
    // Tests wait for the read, as they wait for a request.
    this.list = await waitForPromise(this.meals.readAway());
  }

  get from(): string {
    return this.pickedFrom ?? this.args.today;
  }

  /** What Save sends: the note only when one is typed. */
  get fields(): AwayFields {
    const note = this.note.trim();
    return {
      first_day: this.from,
      last_day: this.to,
      ...(note ? { note } : {}),
    };
  }

  @action pickFrom(value: string): void {
    this.pickedFrom = value;
  }

  @action setTo(value: string): void {
    this.to = value;
  }

  @action setNote(value: string): void {
    this.note = value;
  }

  @action async save(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const answer = await this.meals.addAway(this.fields);
    this.skipped = awaySkippedText(answer.skipped, this.args.sessions);
    if (!this.skipped) this.args.onClose();
  }

  <template>
    <FormDialog @title="I'm away" @onClose={{@onClose}} data-test-away-dialog>
      {{#each this.list as |away|}}
        <div
          class="flex flex-wrap items-center justify-between gap-x-3 text-sm"
          data-test-away-row={{away.id}}
        >
          <span>{{awayText away}}</span>
          <span class="flex gap-3">
            <Button
              @variant="link"
              data-test-away-change={{away.id}}
            >Change</Button>
            <Button
              @variant="link"
              data-test-away-cancel={{away.id}}
            >Cancel</Button>
          </span>
        </div>
      {{/each}}
      <form class="flex flex-col gap-3" {{on "submit" this.save}}>
        <Field @label="From" as |id|>
          <DateInput
            id={{id}}
            min={{@today}}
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
        {{#if this.skipped}}
          <p class="text-sm leading-normal" data-test-away-skipped>
            {{this.skipped}}
          </p>
        {{/if}}
        <Button
          type="submit"
          class="mt-2 w-full"
          data-test-away-save
        >Save</Button>
      </form>
    </FormDialog>
  </template>
}
