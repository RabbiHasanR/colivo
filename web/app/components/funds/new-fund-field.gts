import type { TOC } from '@ember/component/template-only';
import Field from '../ui/field';
import TextInput from '../ui/text-input';

interface NewFundFieldSignature {
  Args: {
    name: string;
    errors?: string[];
    onInput: (name: string) => void;
  };
}

/**
 * The name + New fund asks for, on Put money in and Hand over cash (Phase 5,
 * B127): the fund is made with the money.
 */
const NewFundField: TOC<NewFundFieldSignature> = <template>
  <Field
    @label="Name of the new fund"
    @errors={{@errors}}
    data-test-field="new_fund"
    as |id|
  >
    <TextInput
      id={{id}}
      placeholder="e.g. New sofa"
      maxlength="40"
      @value={{@name}}
      @onInput={{@onInput}}
      data-test-new-fund-name
    />
  </Field>
</template>;

export default NewFundField;
