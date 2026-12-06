import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type HomeDetailsService from '../../services/home-details';
import type { HomeDetails, Rent } from '../../services/home-details';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import { rentLine } from '../../utils/rents';
import Button from '../ui/button';
import Dialog from '../ui/dialog';
import FormError from '../ui/form-error';
import Stack from '../ui/stack';

interface RemoveRentChangeDialogSignature {
  Args: {
    rent: Rent;
    onDone: (home: HomeDetails) => void;
    onCancel: () => void;
  };
}

/** Remove a rent change that hasn't started (B101). */
export default class RemoveRentChangeDialog extends Component<RemoveRentChangeDialogSignature> {
  @service declare homeDetails: HomeDetailsService;

  @tracked refusal: Refusal | null = null;

  @action
  async confirm(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    let home: HomeDetails;
    try {
      home = await this.homeDetails.removeRentChange(this.args.rent.starts_on);
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onDone(home);
  }

  <template>
    <Dialog
      @title="Remove this rent change?"
      @onClose={{@onCancel}}
      data-test-remove-rent-change-dialog
    >
      <form {{on "submit" this.confirm}}>
        <Stack>
          <p class="text-sm leading-normal">{{rentLine @rent}}</p>
          <p class="text-sm leading-normal text-muted">It hasn't started, so the
            rent stays as it is now.</p>
          {{#if this.refusal.message}}
            <FormError
              data-test-remove-rent-change-error
            >{{this.refusal.message}}</FormError>
          {{/if}}
          <div class="flex flex-wrap justify-end gap-2">
            <Button
              @variant="secondary"
              {{on "click" @onCancel}}
            >Cancel</Button>
            <Button
              type="submit"
              data-test-remove-rent-change-confirm
            >Remove</Button>
          </div>
        </Stack>
      </form>
    </Dialog>
  </template>
}
