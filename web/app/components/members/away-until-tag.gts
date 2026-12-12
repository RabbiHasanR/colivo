import type { TOC } from '@ember/component/template-only';
import { dayMonth } from '../../utils/dates';
import Tag from '../ui/tag';

interface AwayUntilTagSignature {
  Element: HTMLSpanElement;
  Args: {
    /** Their last away day when away today; none when they aren't away. */
    until: string | null;
  };
}

/** "Away until 22 Nov" on a member's row in Members (Phase 3c, B19). */
const AwayUntilTag: TOC<AwayUntilTagSignature> = <template>
  {{#if @until}}
    <Tag @tone="amber" data-test-away-until ...attributes>Away until
      {{dayMonth @until}}</Tag>
  {{/if}}
</template>;

export default AwayUntilTag;
