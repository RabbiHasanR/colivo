import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { Entry } from '../../services/entries';
import { refusalFrom } from '../../utils/refusal';
import Button from '../ui/button';
import FormError from '../ui/form-error';
import RejectDialog from './reject-dialog';

/**
 * What a person may do with an entry's row: Confirm or Reject one waiting
 * for them, Withdraw their own (B3, B4).
 */
export default class EntryActions extends Component<{
  Args: { entry: Entry };
}> {
  @service declare entries: EntriesService;

  /** The reject dialog is open. */
  @tracked rejecting = false;
  /** Why the API refused the last action, if it did (B10). */
  @tracked refused: string | null = null;

  /** Cash given or handed over is refused as never received (B28, B34, B65). */
  get rejectLabel(): string {
    const { kind } = this.args.entry;
    return kind === 'give' || kind === 'handover' ? 'Not received' : 'Reject';
  }

  /** Send an action; a refusal (403, 404, 409) shows on the row. */
  private async send(action: (id: string) => Promise<void>): Promise<void> {
    this.refused = null;
    try {
      await action(this.args.entry.id);
    } catch (error) {
      const refusal = refusalFrom(error);
      if (!refusal) throw error;
      this.refused = refusal.message;
    }
  }

  @action async confirm(): Promise<void> {
    await this.send((id) => this.entries.confirm(id));
  }

  @action async withdraw(): Promise<void> {
    await this.send((id) => this.entries.withdraw(id));
  }

  @action reject(open: boolean): void {
    this.rejecting = open;
  }

  <template>
    {{#if @entry.can_confirm}}
      <span class="flex gap-2">
        <Button
          @variant="outline"
          class="px-3.5!"
          data-test-confirm-entry={{@entry.id}}
          {{on "click" this.confirm}}
        >Confirm</Button>
        <Button
          @variant="link"
          data-test-reject-entry={{@entry.id}}
          {{on "click" (fn this.reject true)}}
        >{{this.rejectLabel}}</Button>
      </span>
    {{else if @entry.can_withdraw}}
      <Button
        @variant="danger-link"
        data-test-withdraw-entry={{@entry.id}}
        {{on "click" this.withdraw}}
      >Withdraw</Button>
    {{/if}}
    {{#if this.refused}}
      <FormError
        class="basis-full"
        data-test-entry-error
      >{{this.refused}}</FormError>
    {{/if}}
    {{#if this.rejecting}}
      <RejectDialog @entry={{@entry}} @onClose={{fn this.reject false}} />
    {{/if}}
  </template>
}
