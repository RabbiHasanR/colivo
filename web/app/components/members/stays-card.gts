import type { TOC } from '@ember/component/template-only';
import type { Member, Stays } from '../../services/members';
import { stayText } from '../../utils/stays';
import Card from '../ui/card';

interface StaysCardSignature {
  Args: { member: Member; stays: Stays };
}

/**
 * A member's stays, latest first, for the owner and managers (B4). Not in
 * colivo-design: it sits below the Member card and follows its look.
 */
const StaysCard: TOC<StaysCardSignature> = <template>
  <Card
    class="flex min-w-0 flex-col gap-3 p-4"
    aria-labelledby="stays-card-title"
    data-test-stays-card
  >
    <h2 id="stays-card-title" class="font-sans text-[17px] font-semibold">
      Stays
    </h2>
    {{#if @stays.stays.length}}
      <ul class="flex flex-col divide-y divide-line">
        {{#each @stays.stays as |stay|}}
          <li class="flex min-h-touch items-center justify-between gap-3">
            <span class="text-sm" data-test-stay>{{stayText stay}}</span>
          </li>
        {{/each}}
      </ul>
    {{else}}
      <p class="text-sm text-muted" data-test-no-stays>No stays</p>
    {{/if}}
  </Card>
</template>;

export default StaysCard;
