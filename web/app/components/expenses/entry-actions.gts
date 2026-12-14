import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { Entry } from '../../services/entries';
import Button from '../ui/button';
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

  @action async confirm(): Promise<void> {
    await this.entries.confirm(this.args.entry.id);
  }

  @action async withdraw(): Promise<void> {
    await this.entries.withdraw(this.args.entry.id);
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
        >Reject</Button>
      </span>
    {{else if @entry.can_withdraw}}
      <Button
        @variant="danger-link"
        data-test-withdraw-entry={{@entry.id}}
        {{on "click" this.withdraw}}
      >Withdraw</Button>
    {{/if}}
    {{#if this.rejecting}}
      <RejectDialog @entry={{@entry}} @onClose={{fn this.reject false}} />
    {{/if}}
  </template>
}
