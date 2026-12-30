import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { get } from '@ember/helper';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import Button from '../ui/button';
import Field from '../ui/field';
import FormDialog from '../ui/form-dialog';
import FormError from '../ui/form-error';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';

interface RenameFundDialogSignature {
  Args: { fund: Fund; onClose: () => void };
}

/** Rename a fund the home made (Phase 5, B133): old entries say it too. */
export default class RenameFundDialog extends Component<RenameFundDialogSignature> {
  @service declare funds: FundsService;

  @tracked typedName: string | null = null;
  /** Why the API refused it: a name in use (B130). */
  @tracked refusal: Refusal | null = null;

  /** Typed, or the name it has. */
  get name(): string {
    return this.typedName ?? this.args.fund.name;
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  @action setName(name: string): void {
    this.typedName = name;
  }

  @action async save(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    try {
      await this.funds.rename(this.args.fund.id, this.name);
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onClose();
  }

  <template>
    <FormDialog
      @title="Rename fund"
      @onClose={{@onClose}}
      data-test-rename-fund-dialog
    >
      <form {{on "submit" this.save}}>
        <Stack>
          <Field
            @label="Name"
            @errors={{get this.fieldErrors "name"}}
            data-test-field="name"
            as |id|
          >
            <TextInput
              id={{id}}
              maxlength="40"
              required
              @value={{this.name}}
              @onInput={{this.setName}}
              data-test-fund-name
            />
          </Field>
          {{#if this.refusal.message}}
            <FormError
              data-test-fund-name-error
            >{{this.refusal.message}}</FormError>
          {{/if}}
          <Button type="submit" data-test-save-fund-name>Save</Button>
        </Stack>
      </form>
    </FormDialog>
  </template>
}
