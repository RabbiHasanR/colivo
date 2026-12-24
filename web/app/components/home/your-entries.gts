import Component from '@glimmer/component';
import { service } from '@ember/service';
import { LinkTo } from '@ember/routing';
import type EntriesService from '../../services/entries';
import type { Entry } from '../../services/entries';
import type SessionService from '../../services/session';
import { isCorrection, updateText } from '../../utils/entries';
import { buttonClasses } from '../ui/button';
import Card from '../ui/card';

const DETAILS = buttonClasses('link');

/** Groceries (B40), and a correction, whose page has its reason (Phase 5 B42). */
const hasDetails = (entry: Entry): boolean =>
  entry.kind === 'grocery' || isCorrection(entry);

/** The note the decider wrote, if any. */
const noteOf = (entry: Entry): string | null =>
  entry.reject_note ?? entry.delete_note ?? null;

/**
 * Home's Your entries (B44): my entries someone else rejected or deleted in
 * the last 30 days, latest first, until the Inbox (Phase 8). No design: it
 * looks like Needs you. No card when there are none.
 */
export default class YourEntries extends Component {
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  <template>
    {{#if this.entries.updates.length}}
      <Card
        aria-label="Your entries"
        class="flex min-w-0 flex-col"
        data-test-your-entries
      >
        <h2 class="px-4 pt-3.5 pb-1.5 text-base font-semibold">Your entries</h2>
        {{#each this.entries.updates as |entry|}}
          <div
            class="flex items-center justify-between gap-3 border-t border-divider px-4 py-2.5"
            data-test-entry-update={{entry.id}}
          >
            <span class="flex min-w-0 flex-1 flex-col gap-0.5">
              <span class="text-sm">{{updateText entry this.myId}}</span>
              {{#let (noteOf entry) as |note|}}
                {{#if note}}
                  <span
                    class="text-xs break-words text-muted"
                    data-test-entry-update-note
                  >{{note}}</span>
                {{/if}}
              {{/let}}
            </span>
            {{#if (hasDetails entry)}}
              <LinkTo
                @route="authenticated.expenses.entry"
                @model={{entry.id}}
                class="{{DETAILS}} shrink-0"
                data-test-update-details
              >Details ›</LinkTo>
            {{/if}}
          </div>
        {{/each}}
      </Card>
    {{/if}}
  </template>
}
