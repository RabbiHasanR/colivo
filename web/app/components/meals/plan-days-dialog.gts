import Component from '@glimmer/component';
import type Owner from '@ember/owner';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { concat, fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import { waitForPromise } from '@ember/test-waiters';
import type MealsService from '../../services/meals';
import type {
  MealPlanFields,
  Planned,
  TodaySession,
} from '../../services/meals';
import { daysIn, planUntil, type PlanFor } from '../../utils/dates';
import {
  mealCount,
  planDoneText,
  plannedText,
  steppedPlan,
} from '../../utils/meals';
import { refusalFrom } from '../../utils/refusal';
import { eq } from '../../utils/template';
import Button from '../ui/button';
import Checkbox from '../ui/checkbox';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormDialog from '../ui/form-dialog';
import FormError from '../ui/form-error';
import TextInput from '../ui/text-input';
import { SEGMENT_TRACK, segmentClasses } from '../ui/segment-classes';
import MealStepper from './meal-stepper';

interface PlanDaysDialogSignature {
  Args: {
    /** The sessions that are on today. */
    sessions: TodaySession[];
    /** Today in the home: `2026-11-21`. */
    today: string;
    /** The last day meals can be planned, from the API: `2026-11-30` (B74). */
    lastDay: string;
    onClose: () => void;
  };
}

/** What a plan or an undo saved and skipped. */
type PlanAnswer = Awaited<ReturnType<MealsService['planMeals']>>;

/** The For choices, in the order shown. */
const FOR_CHOICES: Array<{ value: PlanFor; label: string }> = [
  { value: 'one', label: 'One day' },
  { value: 'days', label: 'Next N days' },
  { value: 'month', label: 'Rest of month' },
];

/**
 * Plan days (B60): eating or not, the sessions, and the days, from a date
 * for one day, a number of days or the rest of its month; one plan.
 */
export default class PlanDaysDialog extends Component<PlanDaysDialogSignature> {
  @service declare meals: MealsService;

  readonly forChoices = FOR_CHOICES;

  @tracked eating = true;
  /** The From date picked; until then, today. */
  @tracked pickedFrom: string | null = null;
  @tracked for: PlanFor = 'one';
  @tracked days = 3;
  /** Sessions unticked; every session starts ticked. */
  @tracked unticked: string[] = [];
  /** Why the plan was refused; the popup stays open to show it. */
  @tracked refusal: string | null = null;
  /** What the plan saved and skipped, once it skipped some. */
  @tracked done: string | null = null;
  /** Counts pressed, by session id; none is "default". */
  @tracked counts: Record<string, string | null> = {};
  /** My planned days (B66); none until read. */
  @tracked planned: Planned[] | null = null;

  constructor(owner: Owner, args: PlanDaysDialogSignature['Args']) {
    super(owner, args);
    void this.readPlanned();
  }

  /** Read my planned days: from the cache while fresh (B66). */
  async readPlanned(): Promise<void> {
    // Tests wait for the read, as they wait for a request.
    this.planned = await waitForPromise(this.meals.readPlanned());
  }

  runText = (run: Planned): string => plannedText(run, this.args.sessions);

  /**
   * Fill the form with a planned run (B67): its answer, its sessions (with
   * their counts when eating), its first day and its days. Saving replaces
   * those days.
   */
  @action edit(run: Planned): void {
    const ids = run.sessions.map((each) => each.meal_session_id);
    this.eating = run.eating;
    this.unticked = this.args.sessions
      .filter((session) => !ids.includes(session.id))
      .map((session) => session.id);
    this.counts = run.eating
      ? Object.fromEntries(
          run.sessions.map((each) => [
            each.meal_session_id,
            mealCount(each.own),
          ]),
        )
      : {};
    this.pickedFrom = run.served_on;
    this.days = daysIn(run.served_on, run.until);
    this.for = this.days === 1 ? 'one' : 'days';
  }

  /** Put a planned run back to the default in one undo (B67). */
  @action async clear(run: Planned): Promise<void> {
    const answer = await this.send(() =>
      this.meals.undoMeals({
        served_on: run.served_on,
        until: run.until,
        meal_session_ids: run.sessions.map((each) => each.meal_session_id),
      }),
    );
    if (answer) await this.readPlanned();
  }

  /** My planned days have been read (none planned is a list too). */
  get readDone(): boolean {
    return this.planned !== null;
  }

  /** The ticked sessions, which the plan is for. */
  get ticked(): TodaySession[] {
    return this.args.sessions.filter(
      (session) => !this.unticked.includes(session.id),
    );
  }

  isTicked = (session: TodaySession): boolean =>
    !this.unticked.includes(session.id);

  @action tick(session: TodaySession, ticked: boolean): void {
    this.unticked = ticked
      ? this.unticked.filter((id) => id !== session.id)
      : [...this.unticked, session.id];
  }

  /** The days planned: never past the last day (B74). */
  get planDays(): number {
    return Math.min(this.days, daysIn(this.from, this.args.lastDay));
  }

  get daysText(): string {
    return String(this.planDays);
  }

  get from(): string {
    return this.pickedFrom ?? this.args.today;
  }

  count = (session: TodaySession): string | null =>
    this.counts[session.id] ?? null;

  /** The count for the stepper; "default" is shown in place of 0. */
  countShown = (session: TodaySession): string => this.count(session) ?? '0';

  @action step(session: TodaySession, by: 1 | -1): void {
    this.counts = {
      ...this.counts,
      [session.id]: steppedPlan(this.count(session), by),
    };
  }

  get notEating(): boolean {
    return !this.eating;
  }

  @action setEating(eating: boolean): void {
    this.eating = eating;
  }

  @action pickFrom(day: string): void {
    this.pickedFrom = day;
  }

  @action setDays(value: string): void {
    this.days = Math.max(1, Math.round(Number(value)) || 1);
  }

  @action choose(choice: PlanFor): void {
    this.for = choice;
  }

  /** The plan as the API takes it. */
  get fields(): MealPlanFields {
    return {
      served_on: this.from,
      until: planUntil(this.from, this.for, this.planDays),
      eating: this.eating,
      sessions: this.ticked.map((session) => {
        const own = this.count(session);
        // Not eating takes no count; "default" sends none either.
        return own === null || !this.eating
          ? { meal_session_id: session.id }
          : { meal_session_id: session.id, own };
      }),
    };
  }

  @action async save(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const answer = await this.send(() => this.meals.planMeals(this.fields));
    if (!answer) return;
    // With skips the popup stays open to list them, and the new runs (B67);
    // else it is done.
    if (!answer.skipped.length) return this.args.onClose();
    await this.readPlanned();
  }

  /**
   * Send a plan or an undo: a refusal shows the API's message, and what it
   * skipped is listed (B60, B67). The answer, or null when refused.
   */
  async send(change: () => Promise<PlanAnswer>): Promise<PlanAnswer | null> {
    this.refusal = null;
    this.done = null;
    let answer;
    try {
      answer = await change();
    } catch (error) {
      const refusal = refusalFrom(error);
      if (!refusal) throw error;
      this.refusal = refusal.message;
      return null;
    }
    if (answer.skipped.length) {
      this.done = planDoneText(
        answer.saved,
        answer.skipped,
        this.args.sessions,
      );
    }
    return answer;
  }

  <template>
    <FormDialog
      @title="Plan days"
      @closeLabel={{if this.done "Close"}}
      @onClose={{@onClose}}
      data-test-plan-dialog
    >
      <form class="flex flex-col gap-3" {{on "submit" this.save}}>
        {{#if this.readDone}}
          <section class="flex flex-col gap-1" aria-label="Planned">
            <h3 class="text-xs font-semibold text-muted">Planned</h3>
            {{#each this.planned as |run|}}
              <div
                class="flex flex-wrap items-center justify-between gap-x-3 text-sm"
                data-test-planned-run={{run.id}}
              >
                <span>{{this.runText run}}</span>
                <span class="flex gap-3">
                  <Button
                    @variant="link"
                    data-test-planned-edit={{run.id}}
                    {{on "click" (fn this.edit run)}}
                  >Edit</Button>
                  <Button
                    @variant="link"
                    data-test-planned-clear={{run.id}}
                    {{on "click" (fn this.clear run)}}
                  >Clear</Button>
                </span>
              </div>
            {{else}}
              <p class="text-sm text-muted" data-test-planned-none>Nothing
                planned yet.</p>
            {{/each}}
          </section>
        {{/if}}
        <div
          role="group"
          aria-label="Eating or not"
          class="{{SEGMENT_TRACK}} grid grid-cols-2"
        >
          <button
            type="button"
            class={{segmentClasses this.eating}}
            aria-pressed={{if this.eating "true" "false"}}
            data-test-plan-eating
            {{on "click" (fn this.setEating true)}}
          >✓ Eating</button>
          <button
            type="button"
            class={{segmentClasses this.notEating}}
            aria-pressed={{if this.eating "false" "true"}}
            data-test-plan-not-eating
            {{on "click" (fn this.setEating false)}}
          >✗ Not eating</button>
        </div>
        {{#each @sessions as |session|}}
          <div class="flex items-center justify-between gap-3">
            <Checkbox
              @checked={{this.isTicked session}}
              @onChange={{fn this.tick session}}
              data-test-plan-session={{session.id}}
            >{{session.name}}</Checkbox>
            {{#if this.eating}}
              <MealStepper
                @name={{session.name}}
                @key={{concat "plan:" session.id}}
                @value={{this.countShown session}}
                @text={{unless (this.count session) "default"}}
                @onLess={{fn this.step session -1}}
                @onMore={{fn this.step session 1}}
              />
            {{/if}}
          </div>
        {{/each}}
        <Field @label="From" as |id|>
          <DateInput
            id={{id}}
            min={{@today}}
            max={{@lastDay}}
            @value={{this.from}}
            @onInput={{this.pickFrom}}
            data-test-plan-from
          />
        </Field>
        <div
          role="group"
          aria-label="For"
          class="{{SEGMENT_TRACK}} grid sm:grid-cols-3"
        >
          {{#each this.forChoices as |choice|}}
            <button
              type="button"
              class={{segmentClasses (eq this.for choice.value)}}
              aria-pressed={{if (eq this.for choice.value) "true" "false"}}
              data-test-plan-for={{choice.value}}
              {{on "click" (fn this.choose choice.value)}}
            >{{choice.label}}</button>
          {{/each}}
        </div>
        {{#if (eq this.for "days")}}
          <Field @label="Number of days" as |id|>
            <TextInput
              id={{id}}
              type="number"
              min="1"
              inputmode="numeric"
              @value={{this.daysText}}
              @onInput={{this.setDays}}
              data-test-plan-days-count
            />
          </Field>
        {{/if}}
        {{#if this.refusal}}
          <FormError data-test-plan-refusal>{{this.refusal}}</FormError>
        {{/if}}
        {{#if this.done}}
          <p class="text-sm leading-normal" data-test-plan-skipped>
            {{this.done}}
          </p>
        {{/if}}
        <Button
          type="submit"
          class="mt-2 w-full"
          disabled={{eq this.ticked.length 0}}
          data-test-plan-save
        >Save</Button>
      </form>
    </FormDialog>
  </template>
}
