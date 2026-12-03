import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import Button from './button';
import Dialog from './dialog';
import FormError from './form-error';
import Stack from './stack';

interface ConfirmDialogSignature {
  Element: HTMLDialogElement;
  Args: {
    /** "Remove this photo?" */
    title: string;
    /** The confirm button's word: "Remove". */
    confirm: string;
    /** Does it; a refusal is said here, with the dialog still open. */
    onConfirm: () => Promise<void>;
    onCancel: () => void;
  };
  /** What it is about: a photo, or what happens next. */
  Blocks: { default: [] };
}

/**
 * Asks before something is done:
 * `<ConfirmDialog @title="Remove this photo?" @confirm="Remove" … >…</ConfirmDialog>`.
 */
export default class ConfirmDialog extends Component<ConfirmDialogSignature> {
  @tracked refusal: Refusal | null = null;

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    try {
      await this.args.onConfirm();
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
    }
  }

  <template>
    <Dialog @title={{@title}} @onClose={{@onCancel}} ...attributes>
      <form {{on "submit" this.submit}}>
        <Stack>
          {{yield}}
          {{#if this.refusal.message}}
            <FormError
              data-test-confirm-error
            >{{this.refusal.message}}</FormError>
          {{/if}}
          <div class="flex flex-wrap justify-end gap-2">
            <Button
              @variant="secondary"
              data-test-confirm-cancel
              {{on "click" @onCancel}}
            >Cancel</Button>
            <Button type="submit" data-test-confirm>{{@confirm}}</Button>
          </div>
        </Stack>
      </form>
    </Dialog>
  </template>
}
