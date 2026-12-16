import Component from '@glimmer/component';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type MealsService from '../../services/meals';
import { waitingText } from '../../utils/entries';
import EntryActions from '../expenses/entry-actions';
import RequestRows from '../meals/request-rows';
import { buttonClasses } from '../ui/button';
import Card from '../ui/card';
import Tag from '../ui/tag';

/** Details ›: a link that looks like the design's link button. */
const DETAILS = buttonClasses('link');

/** Only groceries have a page (B40). */
const isGroceries = (entry: { kind: string }): boolean =>
  entry.kind === 'grocery';

/**
 * Needs you on Home, for the owner and managers
 * (colivo-design/web/WebManagerHome.html): members' meal and away requests
 * (B89, B16) and the entries waiting for them to confirm (B3), counted
 * together.
 */
export default class NeedsYou extends Component {
  @service declare entries: EntriesService;
  @service declare meals: MealsService;

  get waiting(): number {
    const { requests, awayRequests } = this.meals;
    return requests.length + awayRequests.length + this.entries.waiting.length;
  }

  <template>
    <Card class="flex min-w-0 flex-col" data-test-change-requests>
      <div class="flex items-center justify-between gap-2.5 px-4 pt-3.5 pb-1.5">
        <h2 class="font-sans text-base font-semibold">Needs you</h2>
        <Tag @tone="brown" data-test-waiting>{{this.waiting}}</Tag>
      </div>
      <RequestRows />
      {{#each this.entries.waiting as |entry|}}
        <div
          class="flex flex-wrap items-center justify-between gap-2 border-t border-divider px-4 py-2.5"
          data-test-waiting-entry={{entry.id}}
        >
          <span class="text-sm">{{waitingText entry}}</span>
          <span class="flex flex-wrap items-center gap-2">
            <EntryActions @entry={{entry}} />
            {{#if (isGroceries entry)}}
              <LinkTo
                @route="authenticated.expenses.entry"
                @model={{entry.id}}
                class={{DETAILS}}
                data-test-entry-details={{entry.id}}
              >Details ›</LinkTo>
            {{/if}}
          </span>
        </div>
      {{/each}}
    </Card>
  </template>
}
