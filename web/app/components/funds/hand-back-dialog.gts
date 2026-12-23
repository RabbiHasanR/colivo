import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn, get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import { todayIn } from '../../utils/dates';
import { newId } from '../../utils/ids';
import { formatTaka } from '../../utils/money';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import { firstName } from '../../utils/names';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import { eq } from '../../utils/template';
import Button from '../ui/button';
import { choiceClasses } from '../ui/choice-classes';
import Field from '../ui/field';
import FormDialog from '../ui/form-dialog';
import FormError from '../ui/form-error';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';

interface HandBackDialogSignature {
  Args: {
    /** The fund the money came from: who holds it, to choose who gets it. */
    fund: Fund;
    onClose: () => void;
    /** The current time; tests fix it. */
    now?: Date;
  };
}

/**
 * A shopper hands the money left with them back to a holder of the fund it
 * came from, who confirms it: grocery money (B28), or home fund money given
 * for a bill (Phase 5, B26). Each hand-back gets its own id, kept
 * until it is saved.
 */
export default class HandBackDialog extends Component<HandBackDialogSignature> {
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  @tracked id = newId();
  @tracked holderId: string | null = null;
  @tracked amount = '';
  @tracked refusal: Refusal | null = null;

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  /** "Hand back grocery money", or home fund money given for a bill (B26). */
  get title(): string {
    return this.args.fund.kind === 'home'
      ? 'Hand back home fund money'
      : 'Hand back grocery money';
  }

  /** Give it to: the fund's holders but me. */
  get holders(): Fund['holders'] {
    return this.args.fund.holders.filter((each) => each.id !== this.myId);
  }

  /** "Hand back ৳80 to Shusil" once both are chosen. */
  get saveLabel(): string {
    const holder = this.holders.find((each) => each.id === this.holderId);
    return holder && this.amount
      ? `Hand back ${formatTaka(this.amount)} to ${firstName(holder.name)}`
      : 'Hand back';
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  @action choose(id: string): void {
    this.holderId = id;
  }

  @action setAmount(value: string): void {
    this.amount = value;
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    try {
      await this.entries.handOver({
        id: this.id,
        fund_id: this.args.fund.id,
        holder_id: this.holderId ?? '',
        from: 'given',
        occurred_on: todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE),
        amount: this.amount,
      });
    } catch (error) {
      // Not saved: the same id goes with the next try (NFR-08).
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onClose();
  }

  <template>
    <FormDialog
      @title={{this.title}}
      @onClose={{@onClose}}
      data-test-hand-back-dialog
    >
      <form {{on "submit" this.submit}}>
        <Stack>
          <fieldset
            class="flex min-w-0 flex-col gap-1.5"
            data-test-field="holder_id"
          >
            <legend class="pb-1.5 text-xs text-muted">Give it to</legend>
            <div class="flex flex-wrap gap-2">
              {{#each this.holders as |holder|}}
                <label
                  class={{choiceClasses (eq holder.id this.holderId)}}
                  data-test-hand-back-to={{holder.id}}
                >
                  <input
                    type="radio"
                    class="sr-only"
                    name="holder"
                    value={{holder.id}}
                    checked={{eq holder.id this.holderId}}
                    {{on "change" (fn this.choose holder.id)}}
                  />
                  {{holder.name}}
                </label>
              {{/each}}
            </div>
            {{#each (get this.fieldErrors "holder_id") as |error|}}
              <FormError>{{error}}</FormError>
            {{/each}}
          </fieldset>
          <Field
            @label="Amount (৳)"
            @errors={{get this.fieldErrors "amount"}}
            data-test-field="amount"
            as |id|
          >
            <TextInput
              id={{id}}
              inputmode="decimal"
              @value={{this.amount}}
              @onInput={{this.setAmount}}
              data-test-hand-back-amount
            />
          </Field>
          {{#if this.refusal.message}}
            <FormError
              data-test-hand-back-error
            >{{this.refusal.message}}</FormError>
          {{/if}}
          <Button
            type="submit"
            data-test-save-hand-back
          >{{this.saveLabel}}</Button>
        </Stack>
      </form>
    </FormDialog>
  </template>
}
