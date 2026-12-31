import type { TOC } from '@ember/component/template-only';
import { LinkTo } from '@ember/routing';
import type { EntryRow } from '../../services/entries';
import { pendingText, returnedText } from '../../utils/entries';
import Tag from '../ui/tag';

export type Part = NonNullable<EntryRow['split']>['parts'][number];

/**
 * What became of one part of an expense since (Phase 5, B167): a correction
 * that waits, linked to it, and the money back of its returns.
 */
const PartState: TOC<{ Args: { part: Part } }> = <template>
  {{#if @part.pending_correction}}
    <LinkTo
      @route="authenticated.expenses.entry"
      @model={{@part.pending_correction.id}}
    >
      <Tag @tone="amber">{{pendingText @part.pending_correction}}</Tag>
    </LinkTo>
  {{/if}}
  {{#if (returnedText @part.money_back)}}
    <span class="text-xs font-semibold text-primary">{{returnedText
        @part.money_back
      }}</span>
  {{/if}}
</template>;

export default PartState;
