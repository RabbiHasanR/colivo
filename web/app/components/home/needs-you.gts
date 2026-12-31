import Component from '@glimmer/component';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { Entry } from '../../services/entries';
import type MealsService from '../../services/meals';
import { isCorrection, waitingText } from '../../utils/entries';
import EntryActions from '../expenses/entry-actions';
import RequestRows from '../meals/request-rows';
import { buttonClasses } from '../ui/button';
import Card from '../ui/card';
import Tag from '../ui/tag';

/** Details ›: a link that looks like the design's link button. */
const DETAILS = buttonClasses('link');

/**
 * Groceries (B40), a correction, whose page has its reason (Phase 5 B39), and
 * an expense in parts, whose page says who paid what (B164).
 */
const hasDetails = (entry: Entry): boolean =>
  entry.kind === 'grocery' || isCorrection(entry) || Boolean(entry.split);

/**
 * Needs you on Home (colivo-design/web/WebManagerHome.html): the entries
 * waiting for me to confirm (B3), and for the owner and managers members'
 * meal and away requests too (B89, B16), counted together.
 */
export default class NeedsYou extends Component<{
  Args: {
    /** Whether they are the owner or a manager. */
    runsHome?: boolean;
  };
}> {
  @service declare entries: EntriesService;
  @service declare meals: MealsService;

  /** A member's own requests are listed on Meals, not here to answer. */
  get waiting(): number {
    const { requests, awayRequests } = this.meals;
    const forStaff = this.args.runsHome
      ? requests.length + awayRequests.length
      : 0;
    return forStaff + this.entries.waiting.length;
  }

  <template>
    <Card class="flex min-w-0 flex-col" data-test-change-requests>
      <div class="flex items-center justify-between gap-2.5 px-4 pt-3.5 pb-1.5">
        <h2 class="font-sans text-base font-semibold">Needs you</h2>
        <Tag @tone="brown" data-test-waiting>{{this.waiting}}</Tag>
      </div>
      {{#if @runsHome}}
        <RequestRows />
      {{/if}}
      {{#each this.entries.waiting key="id" as |entry|}}
        <div
          class="flex flex-wrap items-center justify-between gap-2 border-t border-divider px-4 py-2.5"
          data-test-waiting-entry={{entry.id}}
        >
          <span class="text-sm">{{waitingText entry}}</span>
          <span class="flex flex-wrap items-center gap-2">
            <EntryActions @entry={{entry}} />
            {{#if (hasDetails entry)}}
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
