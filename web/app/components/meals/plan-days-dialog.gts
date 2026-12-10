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
import type { TOC } from '@ember/component/template-only';

/** One planned run in the list, with Edit and Clear (B66, B67). */
const RunRow: TOC<{
  Args: {
    run: Planned;
    text: (run: Planned) => string;
    onEdit: (run: Planned) => void;
    onClear: (run: Planned) => void;
  };
}> = <template>
  <div
    class="flex flex-wrap items-center justify-between gap-x-3 text-sm"
    data-test-planned-run={{@run.id}}
  >
    <span>{{@text @run}}</span>
    <span class="flex gap-3">
      <Button
        @variant="link"
        data-test-planned-edit={{@run.id}}
        {{on "click" (fn @onEdit @run)}}
      >Edit</Button>
      <Button
        @variant="link"
        data-test-planned-clear={{@run.id}}
        {{on "click" (fn @onClear @run)}}
      >Clear</Button>
    </span>
  </div>
</template>;

interface PlanDaysDialogSignature {
  Args: {
    /** The sessions that are on today. */
    sessions: TodaySession[];
    /** Today in the home: `2026-11-21`. */
    today: string;
    /** The last day meals can be planned, from the API: `2026-11-30` (B74). */
    lastDay: string;
    /** The owner or a manager: they plan for others too (B78). */
    canManage?: boolean;
    /** Who lives in the home today, whose meals may be planned (B78). */
    members?: Array<{ membership_id: string; name: string }>;
    onClose: () => void;
  };
}

/** What a plan or an undo saved and skipped. */
type PlanAnswer = Awaited<ReturnType<MealsService['planMeals']>>;

/** Whose meals a plan is for (B78). */
type Whose = 'me' | 'everyone' | 'chosen';

/** The Whose meals choices, in the order shown. */
const WHOSE_CHOICES: Array<{ value: Whose; label: string }> = [
  { value: 'me', label: 'Me' },
  { value: 'everyone', label: 'Everyone' },
  { value: 'chosen', label: 'Chosen members' },
];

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
  readonly whoseChoices = WHOSE_CHOICES;

  @tracked whose: Whose = 'me';
  /** Members ticked under Chosen members, by id. */
  @tracked chosen: string[] = [];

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
   * Fill the form with a planned run (B67): whose it is (B84), its answer,
   * its sessions (with their counts when eating), its first day and its
   * days. Saving replaces those days.
   */
  @action edit(run: Planned): void {
    const ids = run.sessions.map((each) => each.meal_session_id);
    // Another member's run is planned for them alone (B84).
    const mine = this.isMine(run);
    this.whose = mine ? 'me' : 'chosen';
    this.chosen = mine ? [] : [run.membership_id];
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

  /**
   * Put a planned run back to the default in one undo (B67), naming its
   * member when it isn't mine (B84).
   */
  @action async clear(run: Planned): Promise<void> {
    const answer = await this.send(() =>
      this.meals.undoMeals({
        ...(this.isMine(run) ? {} : { membership_ids: [run.membership_id] }),
        served_on: run.served_on,
        until: run.until,
        meal_session_ids: run.sessions.map((each) => each.meal_session_id),
      }),
    );
    if (answer) await this.readPlanned();
  }

  /**
   * The Planned list shows once the planned days have been read (none
   * planned is a list too), with every Whose meals choice (B83).
   */
  get showsPlanned(): boolean {
    return this.planned !== null;
  }

  /** A run of mine: a member's list is all their own (B83). */
  isMine(run: Planned): boolean {
    return (
      !this.args.canManage ||
      run.membership_id === this.meals.today?.my_membership_id
    );
  }

  /** My planned runs, for Me (B83). */
  get myRuns(): Planned[] {
    return (this.planned ?? []).filter((run) => this.isMine(run));
  }

  /**
   * Each named member's planned runs, under their name, for Everyone or
   * Chosen members; members with none are left out (B83).
   */
  get memberRuns(): Array<{
    member: { membership_id: string; name: string };
    runs: Planned[];
  }> {
    const ids = this.membershipIds ?? [];
    return (this.args.members ?? [])
      .filter((member) => ids.includes(member.membership_id))
      .map((member) => ({
        member,
        runs: (this.planned ?? []).filter(
          (run) => run.membership_id === member.membership_id,
        ),
      }))
      .filter((group) => group.runs.length > 0);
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

  @action chooseWhose(choice: Whose): void {
    this.whose = choice;
  }

  isChosen = (member: { membership_id: string }): boolean =>
    this.chosen.includes(member.membership_id);

  @action pick(member: { membership_id: string }, picked: boolean): void {
    this.chosen = picked
      ? [...this.chosen, member.membership_id]
      : this.chosen.filter((id) => id !== member.membership_id);
  }

  /** Whose meals the plan names: none is mine (B78). */
  get membershipIds(): string[] | undefined {
    const ids = (this.args.members ?? []).map((each) => each.membership_id);
    if (this.whose === 'everyone') return ids;
    if (this.whose === 'chosen')
      return ids.filter((id) => this.chosen.includes(id));
    return undefined;
  }

  /** Save needs a session, and with Chosen members a member. */
  get cantSave(): boolean {
    return (
      this.ticked.length === 0 ||
      (this.whose === 'chosen' && this.chosen.length === 0)
    );
  }

  /** The plan as the API takes it. */
  get fields(): MealPlanFields {
    const ids = this.membershipIds;
    return {
      ...(ids ? { membership_ids: ids } : {}),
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
    // The Planned list shows with every Whose meals choice (B83).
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
        // A plan for others names whose meal each skip is (B78).
        this.whose === 'me' ? undefined : this.args.members,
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
        {{#if @canManage}}
          <div
            role="group"
            aria-label="Whose meals"
            class="{{SEGMENT_TRACK}} grid sm:grid-cols-[auto_auto_auto]"
          >
            {{#each this.whoseChoices as |choice|}}
              <button
                type="button"
                class={{segmentClasses (eq this.whose choice.value)}}
                aria-pressed={{if (eq this.whose choice.value) "true" "false"}}
                data-test-plan-whose={{choice.value}}
                {{on "click" (fn this.chooseWhose choice.value)}}
              >{{choice.label}}</button>
            {{/each}}
          </div>
          {{#if (eq this.whose "chosen")}}
            <div
              role="group"
              aria-label="Members"
              class="flex flex-wrap gap-x-4 gap-y-2"
            >
              {{#each @members as |member|}}
                <Checkbox
                  @checked={{this.isChosen member}}
                  @onChange={{fn this.pick member}}
                  data-test-plan-member={{member.membership_id}}
                >{{member.name}}</Checkbox>
              {{/each}}
            </div>
          {{/if}}
        {{/if}}
        {{#if this.showsPlanned}}
          <section
            class="flex flex-col gap-1"
            aria-label="Planned"
            data-test-planned
          >
            <h3 class="text-xs font-semibold text-muted">Planned</h3>
            {{#if (eq this.whose "me")}}
              {{#each this.myRuns as |run|}}
                <RunRow
                  @run={{run}}
                  @text={{this.runText}}
                  @onEdit={{this.edit}}
                  @onClear={{this.clear}}
                />
              {{else}}
                <p class="text-sm text-muted" data-test-planned-none>Nothing
                  planned yet.</p>
              {{/each}}
            {{else}}
              {{#each this.memberRuns as |group|}}
                <div
                  class="flex flex-col gap-1"
                  data-test-planned-member={{group.member.membership_id}}
                >
                  <h4
                    class="text-xs font-semibold text-muted"
                    data-test-planned-name
                  >{{group.member.name}}</h4>
                  {{#each group.runs as |run|}}
                    <RunRow
                      @run={{run}}
                      @text={{this.runText}}
                      @onEdit={{this.edit}}
                      @onClear={{this.clear}}
                    />
                  {{/each}}
                </div>
              {{else}}
                <p class="text-sm text-muted" data-test-planned-none>Nothing
                  planned yet.</p>
              {{/each}}
            {{/if}}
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
          disabled={{this.cantSave}}
          data-test-plan-save
        >Save</Button>
      </form>
    </FormDialog>
  </template>
}
