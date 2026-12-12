import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import type { AwayChanged, AwayDay, MealSession } from '../../services/meals';
import type { Member } from '../../services/members';
import { canCancelAway, canChangeAway, withAway } from '../../utils/away';
import { todayIn } from '../../utils/dates';
import { daysText, firstName } from '../../utils/meals';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import AwayForm from '../meals/away-form';
import AwayStatusTag from '../meals/away-status-tag';
import Button from '../ui/button';
import Card from '../ui/card';
import ConfirmDialog from '../ui/confirm-dialog';
import FormDialog from '../ui/form-dialog';

interface AwayDaysCardSignature {
  Args: {
    member: Member;
    /** Their away days, latest first, as the route read them (B11). */
    away: AwayDay[];
    /** The current time; tests fix it. */
    now?: Date;
  };
}

/** Away days as the card writes them: "25–27 Nov 2026 · Visiting family". */
function awayText(away: AwayDay): string {
  const days = `${daysText(away.first_day, away.last_day)} ${away.last_day.slice(0, 4)}`;
  return away.note ? `${days} · ${away.note}` : days;
}

/**
 * A member's away days, latest first, for the owner and managers (B11),
 * with who added each; they add any days, past ones included (B12). Not in
 * colivo-design: it sits below the Stays card and follows its look.
 */
export default class AwayDaysCard extends Component<AwayDaysCardSignature> {
  @service declare meals: MealsService;

  /** Whether the form is open, to add. */
  @tracked adding = false;
  /** The away days being changed in the form, if any. */
  @tracked editing: AwayDay | null = null;
  /** The away days asked about before they are cancelled. */
  @tracked cancelling: AwayDay | null = null;
  /** The list after this card's changes, and the list they were made to. */
  @tracked changed: AwayDay[] | null = null;
  @tracked changedFrom: AwayDay[] | null = null;
  /** The sessions that are on, for the form's guest meals (B18). */
  @tracked sessions: MealSession[] = [];

  /** The list: as changed here, unless the route read it again since. */
  get list(): AwayDay[] {
    return this.changedFrom === this.args.away && this.changed
      ? this.changed
      : this.args.away;
  }

  get today(): string {
    return todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE);
  }

  get formOpen(): boolean {
    return this.adding || this.editing !== null;
  }

  get formTitle(): string {
    const whose = `${firstName(this.args.member.name)}'s away days`;
    return this.editing ? `Change ${whose}` : `Add ${whose}`;
  }

  /** The meal sessions that are on, read before the form opens (B18). */
  async readSessions(): Promise<void> {
    const sessions = await this.meals.readSessions();
    this.sessions = sessions.filter((each) => each.is_on);
  }

  @action async add(): Promise<void> {
    await this.readSessions();
    this.adding = true;
  }

  @action async edit(away: AwayDay): Promise<void> {
    await this.readSessions();
    this.editing = away;
  }

  @action close(): void {
    this.adding = false;
    this.editing = null;
  }

  get cancelTitle(): string {
    const away = this.cancelling;
    if (!away) return '';
    const days = daysText(away.first_day, away.last_day);
    return `Cancel ${firstName(this.args.member.name)}'s away days ${days}?`;
  }

  @action askCancel(away: AwayDay | null): void {
    this.cancelling = away;
  }

  /** Cancel the away days asked about, past days included (B13). */
  @action async cancel(): Promise<void> {
    if (!this.cancelling) return;
    const answer = await this.meals.cancelAway(this.cancelling.id);
    this.cancelling = null;
    this.show(answer);
  }

  /** Saved: the row shows from the answer, with nothing read (B11). */
  @action saved(answer: AwayChanged): void {
    this.show(answer);
    this.close();
  }

  show(answer: AwayChanged): void {
    this.changed = withAway(this.list, answer.away);
    this.changedFrom = this.args.away;
  }

  <template>
    <Card
      class="flex min-w-0 flex-col gap-3 p-4"
      aria-labelledby="away-days-card-title"
      data-test-away-card
    >
      <h2 id="away-days-card-title" class="font-sans text-[17px] font-semibold">
        Away days
      </h2>
      {{#if this.list.length}}
        <ul class="flex flex-col divide-y divide-line">
          {{#each this.list as |away|}}
            <li
              class="flex min-h-touch items-center justify-between gap-3 py-2"
              data-test-away-row={{away.id}}
            >
              <span class="flex min-w-0 flex-col">
                <span class="text-sm break-words" data-test-away-days-text>
                  {{awayText away}}
                </span>
                <span class="text-xs text-muted" data-test-away-added-by>
                  Added by
                  {{away.added_by}}
                </span>
                <AwayStatusTag
                  class="mt-1 self-start"
                  @status={{away.status}}
                />
              </span>
              <span class="flex shrink-0 gap-3">
                {{#if (canChangeAway away)}}
                  <Button
                    @variant="link"
                    data-test-away-change={{away.id}}
                    {{on "click" (fn this.edit away)}}
                  >Change</Button>
                {{/if}}
                {{#if (canCancelAway away)}}
                  <Button
                    @variant="link"
                    data-test-away-cancel={{away.id}}
                    {{on "click" (fn this.askCancel away)}}
                  >Cancel</Button>
                {{/if}}
              </span>
            </li>
          {{/each}}
        </ul>
      {{else}}
        <p class="text-sm text-muted" data-test-away-none>No away days.</p>
      {{/if}}
      <div>
        <Button
          @variant="secondary"
          data-test-away-add
          {{on "click" this.add}}
        >Add away days</Button>
      </div>
    </Card>
    {{#if this.formOpen}}
      <FormDialog
        @title={{this.formTitle}}
        @onClose={{this.close}}
        data-test-away-form-dialog
      >
        <AwayForm
          @from={{this.today}}
          @membershipId={{@member.id}}
          @away={{this.editing}}
          @sessions={{this.sessions}}
          @onSaved={{this.saved}}
        />
      </FormDialog>
    {{/if}}
    {{#if this.cancelling}}
      <ConfirmDialog
        @title={{this.cancelTitle}}
        @confirm="Cancel them"
        @onConfirm={{this.cancel}}
        @onCancel={{fn this.askCancel null}}
        data-test-away-cancel-dialog
      >
        <p class="text-sm leading-normal">Their meals go back to the usual on
          every one of these days.</p>
      </ConfirmDialog>
    {{/if}}
  </template>
}
