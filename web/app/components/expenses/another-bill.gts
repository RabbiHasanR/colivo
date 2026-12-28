import Component from '@glimmer/component';
import { get } from '@ember/helper';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type { BillPaymentFields } from '../../services/entries';
import type SessionService from '../../services/session';
import { classLabel } from '../../utils/bills';
import Checkbox from '../ui/checkbox';
import Field from '../ui/field';
import Select from '../ui/select';
import TextInput from '../ui/text-input';

/** A bill saved to our bills with its first payment, or money given for it. */
export type NewBill = NonNullable<BillPaymentFields['new_bill']>;

/** A bill that isn't in our bills, as it is typed. */
export interface AnotherBillTyped {
  name: string;
  /** Save it to our bills for next time, as this type (B58). */
  saves: boolean;
  billClass: NewBill['bill_class'];
}

/** Nothing typed yet. */
export const BLANK_BILL: AnotherBillTyped = {
  name: '',
  saves: false,
  billClass: 'postpaid',
};

/** What type of bill is it? The landlord's rent is always there. */
const CLASS_OPTIONS = ['prepaid', 'postpaid', 'other'].map((value) => ({
  value,
  label: classLabel(value),
}));

interface AnotherBillSignature {
  Args: {
    bill: AnotherBillTyped;
    onChange: (bill: AnotherBillTyped) => void;
    /** It names something else, which isn't a bill (B95). */
    other?: boolean;
    /** The form's field errors. */
    errors: Record<string, string[]>;
  };
}

/**
 * + Another bill (Phase 5, B57, B67), or something else (B95): what it is
 * called and, for the owner and managers, whether to save it to our bills
 * (B58, B69).
 */
export default class AnotherBill extends Component<AnotherBillSignature> {
  @service declare session: SessionService;

  /** Its name goes as the entry's words, or as a new bill's name. */
  get nameErrors(): string[] | undefined {
    return this.args.errors['new_bill.name'] ?? this.args.errors['note'];
  }

  @action setName(name: string): void {
    this.args.onChange({ ...this.args.bill, name });
  }

  @action setSaves(saves: boolean): void {
    this.args.onChange({ ...this.args.bill, saves });
  }

  @action setBillClass(value: string): void {
    const billClass = value as NewBill['bill_class'];
    this.args.onChange({ ...this.args.bill, billClass });
  }

  <template>
    <Field
      @label={{if @other "What was it?" "What is the bill?"}}
      @errors={{this.nameErrors}}
      data-test-field="bill_name"
      as |id|
    >
      <TextInput
        id={{id}}
        placeholder={{if @other "e.g. Eid party" "e.g. plumber, water bill"}}
        maxlength="40"
        @value={{@bill.name}}
        @onInput={{this.setName}}
        data-test-expense-bill-name
      />
    </Field>
    {{#if this.session.isOwnerOrManager}}
      <Checkbox
        @checked={{@bill.saves}}
        @onChange={{this.setSaves}}
        data-test-expense-save-bill
      >Save it to our bills for next time</Checkbox>
    {{/if}}
    {{#if @bill.saves}}
      <Field
        @label="What type of bill is it?"
        @errors={{get @errors "new_bill.bill_class"}}
        data-test-field="bill_class"
        as |id|
      >
        <Select
          id={{id}}
          @options={{CLASS_OPTIONS}}
          @value={{@bill.billClass}}
          @onChange={{this.setBillClass}}
          data-test-expense-bill-class
        />
      </Field>
    {{/if}}
  </template>
}
