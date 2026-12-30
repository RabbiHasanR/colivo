import type { TOC } from '@ember/component/template-only';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { eq } from '../../utils/template';
import { choiceClasses } from '../ui/choice-classes';

interface FundChoiceSignature {
  Args: {
    choices: ReadonlyArray<{ value: string; label: string }>;
    /** The value of the one chosen. */
    chosen?: string;
    onChange: (value: string) => void;
  };
}

/** Which fund?: the money that Give, Hand over and Refund take from. */
const FundChoice: TOC<FundChoiceSignature> = <template>
  <fieldset class="flex min-w-0 flex-col">
    <legend class="pb-1.5 text-xs text-muted">Which fund?</legend>
    <div class="flex flex-wrap gap-1.5">
      {{#each @choices key="value" as |choice|}}
        <label
          class={{choiceClasses (eq choice.value @chosen)}}
          data-test-fund-choice={{choice.value}}
        >
          <input
            type="radio"
            class="sr-only"
            name="fund-choice"
            value={{choice.value}}
            checked={{eq choice.value @chosen}}
            {{on "change" (fn @onChange choice.value)}}
          />
          {{choice.label}}
        </label>
      {{/each}}
    </div>
  </fieldset>
</template>;

export default FundChoice;
