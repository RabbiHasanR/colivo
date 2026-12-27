import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { EntryRow, RejectReason } from '../../services/entries';
import {
  REJECT_REASONS,
  firstRejectReason,
  waitingText,
} from '../../utils/entries';
import { formatTaka } from '../../utils/money';
import { firstName } from '../../utils/names';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import { eq } from '../../utils/template';
import Button from '../ui/button';
import Field from '../ui/field';
import FormDialog from '../ui/form-dialog';
import FormError from '../ui/form-error';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';

const REASON =
  'inline-flex min-h-touch cursor-pointer items-center rounded-full px-3.5 ' +
  'text-[13px] has-focus-visible:outline-2 has-focus-visible:outline-offset-2 ' +
  'has-focus-visible:outline-owes';

/** A reason chip: brown when chosen, as the design's reject panel. */
const reasonClasses = (chosen: boolean): string =>
  chosen
    ? `${REASON} border-[1.5px] border-owes bg-owes-tint font-semibold text-owes-ink`
    : `${REASON} border border-field bg-surface font-medium text-ink hover:bg-page`;

interface RejectDialogSignature {
  Args: {
    entry: EntryRow;
    onClose: () => void;
  };
}

/**
 * Reject an entry (colivo-design/web/WebReject.html): why it isn't right
 * and a note for its sender (B3, FR-91).
 */
export default class RejectDialog extends Component<RejectDialogSignature> {
  @service declare entries: EntriesService;

  readonly reasons = REJECT_REASONS;

  @tracked reason: RejectReason = firstRejectReason(this.args.entry);
  @tracked note = '';
  @tracked refusal: Refusal | null = null;

  /** Who recorded it, and so hears why it was rejected. */
  get sender(): string {
    return this.args.entry.created_by;
  }

  /** What is rejected: Needs you's words, but a refund's are a question. */
  get what(): string {
    const { entry } = this.args;
    return entry.kind === 'refund'
      ? `a refund of ${formatTaka(entry.amount)} from ${firstName(entry.created_by)}`
      : waitingText(entry);
  }

  /** Groceries, a payment in or a bill paid can be fixed and sent again (B30). */
  get canFix(): boolean {
    return ['grocery', 'fund_in', 'bill'].includes(this.args.entry.kind);
  }

  @action choose(reason: RejectReason): void {
    this.reason = reason;
  }

  @action setNote(value: string): void {
    this.note = value;
  }

  @action
  async send(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    try {
      await this.entries.reject(this.args.entry.id, {
        reason: this.reason,
        note: this.note.trim() || null,
      });
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onClose();
  }

  <template>
    <FormDialog
      @title="Reject · why isn't it right?"
      @onClose={{@onClose}}
      data-test-reject-dialog
    >
      <form {{on "submit" this.send}}>
        <Stack>
          <p class="text-sm text-muted" data-test-rejecting>Rejecting
            {{this.what}}</p>
          <div class="flex flex-wrap gap-2" role="radiogroup">
            {{#each this.reasons as |reason|}}
              <label
                class={{reasonClasses (eq reason.value this.reason)}}
                data-test-reject-reason={{reason.value}}
              >
                <input
                  type="radio"
                  name="reject-reason"
                  class="sr-only"
                  value={{reason.value}}
                  checked={{eq reason.value this.reason}}
                  {{on "change" (fn this.choose reason.value)}}
                />
                {{reason.label}}
              </label>
            {{/each}}
          </div>
          <Field @label="Note for {{this.sender}} (optional)" as |id|>
            <TextInput
              id={{id}}
              maxlength="200"
              @value={{this.note}}
              @onInput={{this.setNote}}
              data-test-reject-note
            />
          </Field>
          <p class="text-[13px] text-muted" data-test-reject-line>Nothing is
            counted.
            {{this.sender}}
            {{if
              this.canFix
              "sees your reason and can fix it and send it again."
              "sees your reason on the entry."
            }}</p>
          {{#if this.refusal.message}}
            <FormError>{{this.refusal.message}}</FormError>
          {{/if}}
          <Button type="submit" @variant="danger" data-test-reject-send>Reject
            and tell
            {{this.sender}}</Button>
        </Stack>
      </form>
    </FormDialog>
  </template>
}
