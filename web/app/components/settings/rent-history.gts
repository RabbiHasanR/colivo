import type { TOC } from '@ember/component/template-only';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import type { Rent } from '../../services/home-details';
import { formatShortMonth } from '../../utils/dates';
import { rentLine } from '../../utils/rents';
import Button from '../ui/button';
import Card from '../ui/card';
import Tag from '../ui/tag';

interface RentHistorySignature {
  Args: {
    rents: Rent[];
    /** The owner removes a change that hasn't started (B101). */
    onRemove?: (rent: Rent) => void;
  };
}

/**
 * Every rent the landlord has asked, newest first, with what changed and
 * why (B84). Not in the design, whose Rent page comes in Phase 6.
 */
const RentHistory: TOC<RentHistorySignature> = <template>
  {{#if @rents.length}}
    <Card class="min-w-0 p-4" aria-labelledby="rent-history-title">
      <h2
        id="rent-history-title"
        class="mb-1 font-sans text-[17px] font-semibold"
      >Rent history</h2>
      <ul data-test-rent-history>
        {{#each @rents key="starts_on" as |rent|}}
          <li
            class="flex min-h-touch flex-wrap items-center gap-x-3 gap-y-1 border-t border-divider py-2 text-sm first:border-t-0"
            data-test-rent-row={{rent.starts_on}}
          >
            <span
              class="min-w-0 flex-1 basis-full break-words tabular-nums sm:basis-0"
              data-test-rent-line
            >{{rentLine rent}}</span>
            {{#if rent.coming}}
              <Tag @tone="teal" data-test-rent-coming>Starts
                {{formatShortMonth rent.starts_on}}</Tag>
              {{#if @onRemove}}
                <Button
                  @variant="danger-link"
                  aria-label="Remove the rent from {{formatShortMonth
                    rent.starts_on
                  }}"
                  data-test-remove-rent-change={{rent.starts_on}}
                  {{on "click" (fn @onRemove rent)}}
                >Remove</Button>
              {{/if}}
            {{/if}}
          </li>
        {{/each}}
      </ul>
    </Card>
  {{/if}}
</template>;

export default RentHistory;
