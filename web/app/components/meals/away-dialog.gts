import Component from '@glimmer/component';
import type Owner from '@ember/owner';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import { waitForPromise } from '@ember/test-waiters';
import type MealsService from '../../services/meals';
import type {
  AwayChangeFields,
  AwayChanged,
  AwayDay,
  AwayFields,
  TodaySession,
} from '../../services/meals';
import { awaySkippedText } from '../../utils/away';
import { daysText } from '../../utils/meals';
import { refusalFrom } from '../../utils/refusal';
import Button from '../ui/button';
import ConfirmDialog from '../ui/confirm-dialog';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormDialog from '../ui/form-dialog';
import FormError from '../ui/form-error';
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

/** Away days' days: "23–25 Nov". */
function awayDays(away: AwayDay): string {
  return daysText(away.first_day, away.last_day);
}

/** Away days as their line reads: "21–23 Nov · Visiting family". */
function awayText(away: AwayDay): string {
  const days = awayDays(away);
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
  /** The away days being changed; none while adding. */
  @tracked editing: AwayDay | null = null;
  /** The away days asked about before they are cancelled. */
  @tracked cancelling: AwayDay | null = null;
  /** Why the save was refused; the popup stays open, with what was typed. */
  @tracked refusal: string | null = null;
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

  /** What a change sends: only the fields that differ from the away days. */
  changedFields(away: AwayDay): AwayChangeFields {
    const { first_day, last_day, note } = this.fields;
    return {
      ...(first_day !== away.first_day ? { first_day } : {}),
      ...(last_day !== away.last_day ? { last_day } : {}),
      ...((note ?? null) !== away.note ? { note: note ?? null } : {}),
    };
  }

  /** Change: the form shows the away days to change (B5). */
  @action edit(away: AwayDay): void {
    this.editing = away;
    this.pickedFrom = away.first_day;
    this.to = away.last_day;
    this.note = away.note ?? '';
  }

  @action askCancel(away: AwayDay | null): void {
    this.cancelling = away;
  }

  /** Cancel the away days asked about, then read the list again (B5). */
  @action async cancel(): Promise<void> {
    if (!this.cancelling) return;
    await this.meals.cancelAway(this.cancelling.id);
    this.cancelling = null;
    await this.readList();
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
    const editing = this.editing;
    this.refusal = null;
    let answer: AwayChanged;
    try {
      answer = editing
        ? await this.meals.changeAway(editing.id, this.changedFields(editing))
        : await this.meals.addAway(this.fields);
    } catch (error) {
      const refusal = refusalFrom(error);
      if (!refusal) throw error;
      this.refusal = refusal.message;
      return;
    }
    this.skipped = awaySkippedText(answer.skipped, this.args.sessions);
    if (!this.skipped) this.args.onClose();
  }

  <template>
    <FormDialog @title="I'm away" @onClose={{@onClose}} data-test-away-dialog>
      {{#if this.list.length}}
        <section class="flex flex-col gap-1" aria-label="Away days">
          <h3 class="text-xs font-semibold text-muted">Away days</h3>
          {{#each this.list as |away|}}
            <div
              class="flex items-baseline justify-between gap-3 text-sm"
              data-test-away-row={{away.id}}
            >
              <span class="min-w-0 break-words">{{awayText away}}</span>
              <span class="flex shrink-0 gap-3">
                <Button
                  @variant="link"
                  data-test-away-change={{away.id}}
                  {{on "click" (fn this.edit away)}}
                >Change</Button>
                <Button
                  @variant="link"
                  data-test-away-cancel={{away.id}}
                  {{on "click" (fn this.askCancel away)}}
                >Cancel</Button>
              </span>
            </div>
          {{/each}}
        </section>
      {{/if}}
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
        {{#if this.refusal}}
          <FormError data-test-away-refusal>{{this.refusal}}</FormError>
        {{/if}}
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
    {{#if this.cancelling}}
      <ConfirmDialog
        @title="Cancel your away days {{awayDays this.cancelling}}?"
        @confirm="Cancel them"
        @onConfirm={{this.cancel}}
        @onCancel={{fn this.askCancel null}}
        data-test-away-cancel-dialog
      >
        <p class="text-sm leading-normal">From today your meals go back to the
          usual. Days already past stay away.</p>
      </ConfirmDialog>
    {{/if}}
  </template>
}
