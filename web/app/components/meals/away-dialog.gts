import Component from '@glimmer/component';
import type Owner from '@ember/owner';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { array, fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import { waitForPromise } from '@ember/test-waiters';
import type MealsService from '../../services/meals';
import type { AwayChanged, AwayDay, TodaySession } from '../../services/meals';
import {
  awaySkippedText,
  canCancelAway,
  canChangeAway,
} from '../../utils/away';
import { daysText } from '../../utils/meals';
import Button from '../ui/button';
import ConfirmDialog from '../ui/confirm-dialog';
import FormDialog from '../ui/form-dialog';
import AwayForm from './away-form';
import AwayStatusTag from './away-status-tag';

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
  /** The away days being changed; none while adding. */
  @tracked editing: AwayDay | null = null;
  /** The away days asked about before they are cancelled. */
  @tracked cancelling: AwayDay | null = null;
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

  /** The form starts again for each away days changed, and for adding. */
  get formKey(): string {
    return this.editing?.id ?? 'new';
  }

  /** Change: the form shows the away days to change (B5). */
  @action edit(away: AwayDay): void {
    this.editing = away;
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

  /** Saved: closes, unless some meals were left as they were (B2). */
  @action saved(answer: AwayChanged): void {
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
              <span class="flex min-w-0 flex-col items-start gap-1">
                <span class="break-words">{{awayText away}}</span>
                <AwayStatusTag @status={{away.status}} />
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
            </div>
          {{/each}}
        </section>
      {{/if}}
      {{#each (array this.formKey) key="@identity"}}
        <AwayForm
          @from={{@today}}
          @fromHint="Days before today wait for the owner or a manager."
          @away={{this.editing}}
          @sessions={{@sessions}}
          @requestBefore={{@today}}
          @onSaved={{this.saved}}
        >
          {{#if this.skipped}}
            <p class="text-sm leading-normal" data-test-away-skipped>
              {{this.skipped}}
            </p>
          {{/if}}
        </AwayForm>
      {{/each}}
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
