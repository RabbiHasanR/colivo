import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import type { TodaySession, TodaysMeals } from '../../services/meals';
import { dayMonth, timeOfDay } from '../../utils/dates';
import { firstName, mealCount, sessionName } from '../../utils/meals';
import Button from '../ui/button';
import Card from '../ui/card';
import HomeGuestsDialog from './home-guests-dialog';

/**
 * A session's confirmation as the design writes it: "Confirmed by Rabbi ·
 * 2:10 pm · locked for members", or "Waiting · not counted yet".
 */
function statusOf(session: TodaySession): string {
  if (!session.confirmed_by || !session.confirmed_at) {
    return 'Waiting · not counted yet';
  }
  return `Confirmed by ${firstName(session.confirmed_by)} · ${timeOfDay(session.confirmed_at)} · locked for members`;
}

/** Today's home guests by session id, for their popup. */
function homeGuestsToday(today: TodaysMeals): Record<string, number> {
  return Object.fromEntries(
    today.sessions.map((session) => [session.id, session.home_guests]),
  );
}

/**
 * Today's sessions on the Meals page (colivo-design/web/WebMeals.html):
 * Cook for and whether each is confirmed; the owner and managers confirm
 * a waiting one (B19).
 */
export default class TodayCard extends Component<{
  Args: {
    today: TodaysMeals;
    /** The owner or a manager: confirms sessions. */
    canManage?: boolean;
  };
}> {
  @service declare meals: MealsService;

  /** Today's home guests popup is open. */
  @tracked addingGuests = false;

  @action openGuests(): void {
    this.addingGuests = true;
  }

  @action closeGuests(): void {
    this.addingGuests = false;
  }

  @action async confirm(session: TodaySession): Promise<void> {
    await this.meals.confirmMeals(this.args.today.date, [session.id]);
  }

  <template>
    <Card class="flex flex-col gap-3 p-4" data-test-today-card>
      <h2 class="font-sans text-base font-semibold">Today ·
        {{dayMonth @today.date}}</h2>
      {{#each @today.sessions as |session|}}
        <div class="flex flex-col gap-1">
          <span
            class="text-sm font-medium"
            data-test-today-session={{session.kind}}
          >{{sessionName session.kind}}
            · cook for
            {{mealCount session.cook_for}}</span>
          <span
            class="text-[13px] text-muted"
            data-test-today-status={{session.kind}}
          >{{statusOf session}}</span>
          {{#if @canManage}}
            {{#unless session.confirmed_by}}
              <Button
                class="self-start"
                data-test-today-confirm={{session.kind}}
                {{on "click" (fn this.confirm session)}}
              >Confirm {{session.kind}}</Button>
            {{/unless}}
          {{/if}}
        </div>
      {{/each}}
      {{#if @canManage}}
        <Button
          class="self-start"
          data-test-add-home-guest
          {{on "click" this.openGuests}}
        >+ Add a home guest</Button>
      {{/if}}
    </Card>
    {{#if this.addingGuests}}
      <HomeGuestsDialog
        @sessions={{@today.sessions}}
        @day={{@today.date}}
        @saved={{homeGuestsToday @today}}
        @onClose={{this.closeGuests}}
      />
    {{/if}}
  </template>
}
