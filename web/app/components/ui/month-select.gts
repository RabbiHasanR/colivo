import Component from '@glimmer/component';
import { formatMonth } from '../../utils/months';
import Field from './field';
import Select, { type SelectOption } from './select';

interface MonthSelectSignature {
  Element: HTMLSelectElement;
  Args: {
    /** The months to choose from, by their 1st. */
    months: string[];
    value: string;
    onChange: (month: string) => void;
    errors?: string[];
  };
}

/** "From": the month something starts, of the few allowed (B123). */
export default class MonthSelect extends Component<MonthSelectSignature> {
  get options(): SelectOption[] {
    return this.args.months.map((value) => ({
      value,
      label: formatMonth(value),
    }));
  }

  <template>
    <Field
      @label="From"
      @errors={{@errors}}
      data-test-field="starts_on"
      as |id|
    >
      <Select
        id={{id}}
        @options={{this.options}}
        @value={{@value}}
        @onChange={{@onChange}}
        ...attributes
      />
    </Field>
  </template>
}
