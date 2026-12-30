import type { TOC } from '@ember/component/template-only';
import type { Fund } from '../../services/funds';
import { waitingText } from '../../utils/entries';
import EntryActions from '../expenses/entry-actions';
import Card from '../ui/card';

/**
 * What waits for me on Funds (Phase 5, B63), in the words and with the
 * buttons of Home's Needs you: money I was given, got or handed.
 */
const MyTurn: TOC<{ Args: { entries: Fund['waiting'] } }> = <template>
  <Card class="flex min-w-0 flex-col" aria-label="Needs you">
    <h2 class="px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold">Needs you</h2>
    {{#each @entries key="id" as |entry|}}
      <div
        class="flex flex-wrap items-center justify-between gap-2 border-t border-divider px-4 py-2.5"
        data-test-my-turn={{entry.id}}
      >
        <span class="text-sm">{{waitingText entry}}</span>
        <EntryActions @entry={{entry}} />
      </div>
    {{/each}}
  </Card>
</template>;

export default MyTurn;
