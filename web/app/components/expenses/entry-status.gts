import type { TOC } from '@ember/component/template-only';
import { LinkTo } from '@ember/routing';
import type { Entry, EntryRow } from '../../services/entries';
import { pendingText, returnedText, statusText } from '../../utils/entries';
import Tag, { type TagTone } from '../ui/tag';

const TONES: Record<Entry['status'], TagTone> = {
  waiting: 'amber',
  confirmed: 'teal',
  rejected: 'brown',
  withdrawn: 'grey',
  deleted: 'grey',
  replaced: 'grey',
};

const toneOf = (entry: EntryRow): TagTone => TONES[entry.status];

/**
 * An entry's status in its row (colivo-design/web/WebExpenses.html) and
 * on its page, with the note a rejection (B3) or a delete (B42) left, and
 * the money back of its returns (Phase 5, B36). While a correction waits
 * it says so instead, linked to the correction (B39).
 */
const EntryStatus: TOC<{
  // Only a whole entry, on its page, can be deleted.
  Args: { entry: EntryRow & Partial<Pick<Entry, 'delete_note'>> };
}> = <template>
  <span class="flex flex-col items-start gap-1">
    {{#if @entry.pending_correction}}
      <LinkTo
        @route="authenticated.expenses.entry"
        @model={{@entry.pending_correction.id}}
        class="inline-flex min-h-touch items-center"
        data-test-pending-correction
      >
        <Tag @tone="amber" data-test-entry-status>{{pendingText
            @entry.pending_correction
          }}</Tag>
      </LinkTo>
    {{else}}
      <Tag @tone={{toneOf @entry}} data-test-entry-status>{{statusText
          @entry
        }}</Tag>
    {{/if}}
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
