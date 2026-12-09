import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import type { TodaysMeals } from '../../services/meals';
import { refusalFrom } from '../../utils/refusal';
import Button from '../ui/button';
import FormError from '../ui/form-error';

/**
 * Confirm today's meals (colivo-design/web/WebMeals.html): confirms every
 * session of today still waiting, in one request; hidden when none is
 * (B19). For the owner and managers only: the page decides.
 */
export default class ConfirmToday extends Component<{
  Args: { today: TodaysMeals };
}> {
  @service declare meals: MealsService;

  /** While the confirmation is out: one press, one request. */
  @tracked sending = false;

  /** The API's message when it refuses the confirmation. */
  @tracked refusal: string | null = null;

  get waiting(): string[] {
    return this.args.today.sessions
      .filter((session) => !session.confirmed_by)
      .map((session) => session.id);
  }

  @action async confirm(): Promise<void> {
    if (this.sending) return;
    this.sending = true;
    this.refusal = null;
    try {
      await this.meals.confirmMeals({
        served_on: this.args.today.date,
        meal_session_ids: this.waiting,
      });
    } catch (error) {
      const refusal = refusalFrom(error);
      if (!refusal) throw error;
      this.refusal = refusal.message;
    } finally {
      this.sending = false;
    }
  }

  <template>
    {{#if this.waiting.length}}
      <div class="flex flex-col gap-1.5">
        <Button
          disabled={{this.sending}}
          data-test-confirm-all
          {{on "click" this.confirm}}
        >Confirm today's meals</Button>
        {{#if this.refusal}}
          <FormError data-test-confirm-refusal>{{this.refusal}}</FormError>
        {{/if}}
      </div>
    {{/if}}
  </template>
}
