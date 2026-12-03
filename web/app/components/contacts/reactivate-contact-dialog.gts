import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type ContactsService from '../../services/contacts';
import type { Contact } from '../../services/contacts';
import { formatDate } from '../../utils/dates';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import Button from '../ui/button';
import Dialog from '../ui/dialog';
import FormError from '../ui/form-error';
import Stack from '../ui/stack';

interface ReactivateContactDialogSignature {
  Args: {
    contact: Contact;
    onDone: (contact: Contact) => void;
    onCancel: () => void;
  };
}

/** Working again (B99): a past contact moves back to Current, as they were. */
export default class ReactivateContactDialog extends Component<ReactivateContactDialogSignature> {
  @service declare contacts: ContactsService;

  @tracked refusal: Refusal | null = null;

  @action
  async confirm(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    let back: Contact;
    try {
      back = await this.contacts.reactivate(this.args.contact.id);
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onDone(back);
  }

  <template>
    <Dialog
      @title="Bring back {{@contact.name}}?"
      @onClose={{@onCancel}}
      data-test-reactivate-contact-dialog
    >
      <form {{on "submit" this.confirm}}>
        <Stack>
          <p class="text-sm leading-normal text-muted">They move back to Current
            contacts, with their details and bills. Their start date stays
            {{formatDate @contact.started_on}}.</p>
          {{#if this.refusal.message}}
            <FormError data-test-reactivate-contact-error>
              {{this.refusal.message}}
            </FormError>
          {{/if}}
          <div class="flex flex-wrap justify-end gap-2">
            <Button
              @variant="secondary"
              data-test-reactivate-contact-cancel
              {{on "click" @onCancel}}
            >Cancel</Button>
            <Button type="submit" data-test-reactivate-contact-confirm>Working
              again</Button>
          </div>
        </Stack>
      </form>
    </Dialog>
  </template>
}
