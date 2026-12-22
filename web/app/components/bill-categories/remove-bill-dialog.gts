import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type BillCategoriesService from '../../services/bill-categories';
import type { BillCategory } from '../../services/bill-categories';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import Button from '../ui/button';
import Dialog from '../ui/dialog';
import FormError from '../ui/form-error';
import Stack from '../ui/stack';

interface RemoveBillDialogSignature {
  Args: {
    bill: BillCategory;
    onDone: (bill: BillCategory) => void;
    onCancel: () => void;
  };
}

/** Remove a bill the home added (FR-96): it is archived and stays on record. */
export default class RemoveBillDialog extends Component<RemoveBillDialogSignature> {
  @service('bill-categories') declare billCategories: BillCategoriesService;

  @tracked refusal: Refusal | null = null;

  @action
  async confirm(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    let removed: BillCategory;
    try {
      removed = await this.billCategories.remove(this.args.bill.id);
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onDone(removed);
  }

  <template>
    <Dialog
      @title="Remove {{@bill.name}}?"
      @onClose={{@onCancel}}
      data-test-remove-bill-dialog
    >
      <form {{on "submit" this.confirm}}>
        <Stack>
          <p class="text-sm leading-normal text-muted">It leaves the list of
            bills. Its history stays on record.</p>
          {{#if this.refusal.message}}
            <FormError data-test-remove-bill-error>
              {{this.refusal.message}}
            </FormError>
          {{/if}}
          <div class="flex flex-wrap justify-end gap-2">
            <Button
              @variant="secondary"
              data-test-remove-bill-cancel
              {{on "click" @onCancel}}
            >Cancel</Button>
            <Button type="submit" data-test-remove-bill-confirm>Remove bill</Button>
          </div>
        </Stack>
      </form>
    </Dialog>
  </template>
}
