import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type HomeDetailsService from '../../services/home-details';
import type { HomeDetails } from '../../services/home-details';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import Button from '../ui/button';
import Dialog from '../ui/dialog';
import FormError from '../ui/form-error';
import Stack from '../ui/stack';

interface RemoveHomePhotoDialogSignature {
  Args: {
    photo: HomeDetails['photos'][number];
    onDone: (home: HomeDetails) => void;
    onCancel: () => void;
  };
}

/** Remove one of the home's photos (B110). */
export default class RemoveHomePhotoDialog extends Component<RemoveHomePhotoDialogSignature> {
  @service declare homeDetails: HomeDetailsService;

  @tracked refusal: Refusal | null = null;

  @action
  async confirm(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    let home: HomeDetails;
    try {
      home = await this.homeDetails.removePhoto(this.args.photo.id);
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onDone(home);
  }

  <template>
    <Dialog
      @title="Remove this photo?"
      @onClose={{@onCancel}}
      data-test-remove-home-photo-dialog
    >
      <form {{on "submit" this.confirm}}>
        <Stack>
          <img
            src={{@photo.url}}
            alt="The home"
            class="max-h-60 w-full rounded-field object-contain"
          />
          {{#if this.refusal.message}}
            <FormError
              data-test-remove-home-photo-error
            >{{this.refusal.message}}</FormError>
          {{/if}}
          <div class="flex flex-wrap justify-end gap-2">
            <Button
              @variant="secondary"
              data-test-remove-home-photo-cancel
              {{on "click" @onCancel}}
            >Cancel</Button>
            <Button
              type="submit"
              data-test-remove-home-photo-confirm
            >Remove</Button>
          </div>
        </Stack>
      </form>
    </Dialog>
  </template>
}
