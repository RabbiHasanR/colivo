import Component from '@glimmer/component';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import type { ChangeRequest } from '../../services/meals';
import { dayMonth } from '../../utils/dates';
import { mealCount, sessionName } from '../../utils/meals';
import Button from '../ui/button';
import Card from '../ui/card';

/** "Maruf · Lunch, 21 Nov · 1 → 2 · +1 guest": who asks what (B41). */
function requestText(request: ChangeRequest): string {
  const guests = mealCount(request.guests);
  const change = `${mealCount(request.was_own)} → ${mealCount(request.own)}`;
  return [
    request.name,
    `${sessionName(request.kind)}, ${dayMonth(request.served_on)}`,
    change,
    ...(Number(guests) > 0
      ? [`+${guests} ${Number(guests) === 1 ? 'guest' : 'guests'}`]
      : []),
  ].join(' · ');
}

/**
 * Members' open change requests, for the owner and managers on Meals
 * (B41): Approve changes the meal at once, Decline leaves it.
 */
export default class ChangeRequests extends Component {
  @service declare meals: MealsService;

  @action async decide(
    request: ChangeRequest,
    decision: 'approve' | 'decline',
  ): Promise<void> {
    await this.meals.decide(request.id, decision);
  }

  <template>
    {{#if this.meals.requests.length}}
      <Card class="flex min-w-0 flex-col" data-test-change-requests>
        <h2 class="px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold">Change
          requests</h2>
        {{#each this.meals.requests as |request|}}
          <div
            class="flex flex-wrap items-center justify-between gap-2 border-t border-divider px-4 py-2.5"
            data-test-change-request={{request.id}}
          >
            <span class="text-sm">{{requestText request}}</span>
            <span class="flex gap-2">
              <Button
                @variant="outline"
                class="px-3.5!"
                data-test-approve={{request.id}}
                {{on "click" (fn this.decide request "approve")}}
              >Approve</Button>
              <Button
                @variant="link"
                data-test-decline={{request.id}}
                {{on "click" (fn this.decide request "decline")}}
              >Decline</Button>
            </span>
          </div>
        {{/each}}
      </Card>
    {{/if}}
  </template>
}
