import type { TOC } from '@ember/component/template-only';
import type { Entry } from '../../services/entries';
import { returnedText, statusText } from '../../utils/entries';
import Tag, { type TagTone } from '../ui/tag';

const TONES: Record<Entry['status'], TagTone> = {
  waiting: 'amber',
  confirmed: 'teal',
  rejected: 'brown',
  withdrawn: 'grey',
  deleted: 'grey',
  replaced: 'grey',
};

const toneOf = (entry: Entry): TagTone => TONES[entry.status];

/**
 * An entry's status in its row (colivo-design/web/WebExpenses.html) and
 * on its page, with the note a rejection (B3) or a delete (B42) left, and
 * the money back of its returns (Phase 5, B36).
 */
const EntryStatus: TOC<{ Args: { entry: Entry } }> = <template>
  <span class="flex flex-col items-start gap-1">
    <Tag @tone={{toneOf @entry}} data-test-entry-status>{{statusText
        @entry
      }}</Tag>
    {{#if (returnedText @entry.money_back)}}
      <span
        class="text-xs font-semibold text-primary"
        data-test-entry-returned
      >{{returnedText @entry.money_back}}</span>
    {{/if}}
    {{#if @entry.reject_note}}
      <span
        class="text-xs whitespace-normal text-muted"
        data-test-rejected-note
      >{{@entry.reject_note}}</span>
    {{/if}}
    {{#if @entry.delete_note}}
      <span
        class="text-xs whitespace-normal text-muted"
        data-test-deleted-note
      >{{@entry.delete_note}}</span>
    {{/if}}
  </span>
</template>;

export default EntryStatus;
