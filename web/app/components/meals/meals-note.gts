import type { TOC } from '@ember/component/template-only';
import { LinkTo } from '@ember/routing';
import type { MealMonth } from '../../services/meals';
import { sessionsText } from '../../utils/meals';
import Card from '../ui/card';

/** The footer note on Meals (colivo-design/web/WebMeals.html). */
const MealsNote: TOC<{ Args: { sessions: MealMonth['sessions'] } }> = <template>
  <Card
    class="px-4 py-3.5 text-[13px] leading-normal text-ink-soft"
    data-test-meals-note
  >
    Only confirmed sessions count in the cost per meal. Members can change their
    own meals until the session is confirmed or the day ends; after that the
    owner or a manager can change any day until the month is closed, and the
    change is kept in history. Home guests are cooked for but not charged to
    anyone; their cost is shared through the cost per meal. Sessions:
    {{sessionsText @sessions}}
    · change in Home settings ›
    <LinkTo
      @route="authenticated.settings.rules"
      class="text-primary underline"
      data-test-home-rules-link
    >Home rules</LinkTo>.
  </Card>
</template>;

export default MealsNote;
