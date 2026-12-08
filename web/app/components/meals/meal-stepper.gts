import type { TOC } from '@ember/component/template-only';
import { on } from '@ember/modifier';
import { mealCount } from '../../utils/meals';

interface MealStepperSignature {
  Args: {
    /** What it counts, for its buttons: "Lunch". */
    name: string;
    /** Its test hook: the session's id, or a member's for guests. */
    key: string;
    /** The count as the API sends it: "1.0". */
    value: string;
    onLess: () => void;
    onMore: () => void;
    /** Both buttons off: a session locked by its confirmation (B21). */
    disabled?: boolean;
    /** Words shown in place of the count: "default" (Plan days, B60). */
    text?: string;
  };
}

/** − count +, for meals (colivo-design/web/WebMemberHome.html). */
const MealStepper: TOC<MealStepperSignature> = <template>
  <span class="inline-flex items-center rounded-[10px] bg-page">
    <button
      type="button"
      aria-label="Less {{@name}}"
      class="size-10 text-lg disabled:opacity-40"
      disabled={{@disabled}}
      data-test-less={{@key}}
      {{on "click" @onLess}}
    >−</button>
    <span
      class="min-w-6 text-center font-semibold"
      data-test-count={{@key}}
    >{{if @text @text (mealCount @value)}}</span>
    <button
      type="button"
      aria-label="More {{@name}}"
      class="text-brand size-10 text-lg disabled:opacity-40"
      disabled={{@disabled}}
      data-test-more={{@key}}
      {{on "click" @onMore}}
    >+</button>
  </span>
</template>;

export default MealStepper;
