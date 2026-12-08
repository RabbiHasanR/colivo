import type { TOC } from '@ember/component/template-only';
import { answerOf } from '../../utils/meals';

/** A member's answer for a meal (B55, B56): ✓ eating, ✗ not eating, or nothing. */
const AnswerMark: TOC<{
  Args: {
    meal: {
      own: string;
      guests: string;
      meal_session_id: string;
      sure?: boolean;
    };
  };
}> = <template>
  {{#let (answerOf @meal) as |answer|}}
    {{#if (isEating answer)}}
      <span
        class="text-primary"
        aria-label="eating"
        data-test-sure-mark
      >✓</span>
    {{else if answer}}
      <span
        class="text-ink-soft"
        aria-label="not eating"
        data-test-not-eating-mark
      >✗</span>
    {{/if}}
  {{/let}}
</template>;

function isEating(answer: ReturnType<typeof answerOf>): boolean {
  return answer === 'eating';
}

export default AnswerMark;
