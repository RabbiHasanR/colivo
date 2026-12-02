import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type HomeDetailsService from '../../services/home-details';
import type { HomeDetails } from '../../services/home-details';
import { amount, checkFields, required } from '../../utils/form-checks';
import { formatMonth, type MonthChoice } from '../../utils/months';
import { checksRefusal, refusalFrom, type Refusal } from '../../utils/refusal';
import Button from '../ui/button';
import Dialog from '../ui/dialog';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Select from '../ui/select';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';

interface ChangeRentDialogSignature {
  Args: {
    /** The months a change may start in, each as its 1st, from the API. */
    months: string[];
    onDone: (home: HomeDetails) => void;
    onCancel: () => void;
  };
}

/** The landlord's new rent, from a month, and why (B83). */
export default class ChangeRentDialog extends Component<ChangeRentDialogSignature> {
  @service declare homeDetails: HomeDetailsService;

  @tracked amount = '';
  @tracked month = this.args.months[0] ?? '';
  @tracked reason = '';
  @tracked refusal: Refusal | null = null;

  get choices(): MonthChoice[] {
    return this.args.months.map((value) => ({
      value,
      label: formatMonth(value),
    }));
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  @action setAmount(value: string): void {
    this.amount = value;
  }

  @action setMonth(value: string): void {
    this.month = value;
  }

  @action setReason(value: string): void {
    this.reason = value;
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const label = 'New monthly rent';
    this.refusal = checksRefusal(
      checkFields({
        amount: required(this.amount, label) ?? amount(this.amount, label),
        reason: required(this.reason, 'Reason'),
      }),
    );
    if (this.refusal) return;
    let home: HomeDetails;
    try {
      home = await this.homeDetails.changeRent({
        amount: this.amount.trim(),
        starts_on: this.month,
        reason: this.reason,
      });
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onDone(home);
  }

  <template>
    <Dialog
      @title="Change rent"
      @onClose={{@onCancel}}
      data-test-change-rent-dialog
    >
      <form {{on "submit" this.submit}}>
        <Stack>
          <p class="text-sm leading-normal text-muted">For when the landlord
            raises or lowers the rent. Earlier months keep the rent they had.</p>
          <Field
            @label="New monthly rent (৳)"
            @errors={{get this.fieldErrors "amount"}}
            data-test-field="amount"
            as |id|
          >
            <TextInput
              id={{id}}
              inputmode="decimal"
              @value={{this.amount}}
              @onInput={{this.setAmount}}
              data-test-change-rent-amount
            />
          </Field>
          <Field
            @label="Starts from"
            @errors={{get this.fieldErrors "starts_on"}}
            data-test-field="starts_on"
            as |id|
          >
            <Select
              id={{id}}
              @options={{this.choices}}
              @value={{this.month}}
              @onChange={{this.setMonth}}
              data-test-change-rent-month
            />
          </Field>
          <Field
            @label="Reason"
            @errors={{get this.fieldErrors "reason"}}
            data-test-field="reason"
            as |id|
          >
            <TextInput
              id={{id}}
              placeholder="Yearly increase"
              @value={{this.reason}}
              @onInput={{this.setReason}}
              data-test-change-rent-reason
            />
          </Field>
          {{#if this.refusal.message}}
            <FormError
              data-test-change-rent-error
            >{{this.refusal.message}}</FormError>
          {{/if}}
          <div class="flex flex-wrap justify-end gap-2">
            <Button
              @variant="secondary"
              {{on "click" @onCancel}}
            >Cancel</Button>
            <Button type="submit" data-test-change-rent-submit>Change rent</Button>
          </div>
        </Stack>
      </form>
    </Dialog>
  </template>
}
