import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type ContactsService from '../../services/contacts';
import type { Contact } from '../../services/contacts';
import { todayIn } from '../../utils/dates';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import Button from '../ui/button';
import DateInput from '../ui/date-input';
import Dialog from '../ui/dialog';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Stack from '../ui/stack';

interface EndContactDialogSignature {
  Args: {
    contact: Contact;
    /** The current time; tests fix it. */
    now?: Date;
    onDone: (contact: Contact) => void;
    onCancel: () => void;
  };
}

/** Mark a contact as left (FR-110): they move to Past contacts, never deleted. */
export default class EndContactDialog extends Component<EndContactDialogSignature> {
  @service declare contacts: ContactsService;

  @tracked typedOn: string | null = null;
  @tracked refusal: Refusal | null = null;

  get on(): string {
    return (
      this.typedOn ?? todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE)
    );
  }

  @action setOn(value: string): void {
    this.typedOn = value;
  }

  @action
  async confirm(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    let ended: Contact;
    try {
      ended = await this.contacts.end(this.args.contact.id, this.on);
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onDone(ended);
  }

  <template>
    <Dialog
      @title="Mark {{@contact.name}} as left?"
      @onClose={{@onCancel}}
      data-test-end-contact-dialog
    >
      <form {{on "submit" this.confirm}}>
        <Stack>
          <p class="text-sm leading-normal text-muted">They move to Past
            contacts, with their details and payments kept.</p>
          <Field @label="Left on" as |id|>
            <DateInput
              id={{id}}
              @value={{this.on}}
              @onInput={{this.setOn}}
              data-test-end-contact-on
            />
          </Field>
          {{#if this.refusal.message}}
            <FormError data-test-end-contact-error>
              {{this.refusal.message}}
            </FormError>
          {{/if}}
          <div class="flex flex-wrap justify-end gap-2">
            <Button
              @variant="secondary"
              data-test-end-contact-cancel
              {{on "click" @onCancel}}
            >Cancel</Button>
            <Button type="submit" data-test-end-contact-confirm>Mark as left</Button>
          </div>
        </Stack>
      </form>
    </Dialog>
  </template>
}
