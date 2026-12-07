import Component from '@glimmer/component';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import type { TodaysMeals } from '../../services/meals';
import Button from '../ui/button';

/**
 * Confirm today's meals (colivo-design/web/WebMeals.html): confirms every
 * session of today still waiting, in one request; hidden when none is
 * (B19). For the owner and managers only: the page decides.
 */
export default class ConfirmToday extends Component<{
  Args: { today: TodaysMeals };
}> {
  @service declare meals: MealsService;

  get waiting(): string[] {
    return this.args.today.sessions
      .filter((session) => !session.confirmed_by)
      .map((session) => session.id);
  }

  @action async confirm(): Promise<void> {
    await this.meals.confirmMeals({
      served_on: this.args.today.date,
      meal_session_ids: this.waiting,
    });
  }

  <template>
    {{#if this.waiting.length}}
      <Button data-test-confirm-all {{on "click" this.confirm}}>Confirm today's
        meals</Button>
    {{/if}}
  </template>
}
