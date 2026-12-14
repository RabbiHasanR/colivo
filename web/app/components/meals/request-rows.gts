import Component from '@glimmer/component';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { tracked } from '@glimmer/tracking';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import type { AwayDay, ChangeRequest } from '../../services/meals';
import { dayMonth } from '../../utils/dates';
import { daysText, mealCount } from '../../utils/meals';
import { refusalFrom } from '../../utils/refusal';
import Button from '../ui/button';
import FormError from '../ui/form-error';

/** "Maruf · Lunch, 21 Nov · 1 → 2 · +1 guest": who asks what (B41). */
function requestText(request: ChangeRequest): string {
  const guests = mealCount(request.guests);
  const change = `${mealCount(request.was_own)} → ${mealCount(request.own)}`;
  return [
    request.name,
    `${request.session_name}, ${dayMonth(request.served_on)}`,
    change,
    ...(Number(guests) > 0
      ? [`+${guests} ${Number(guests) === 1 ? 'guest' : 'guests'}`]
      : []),
  ].join(' · ');
}

/** "Maruf · Away 18–19 Nov · Visiting family": who asks for which days (B16). */
function awayRequestText(away: AwayDay): string {
  return [
    away.added_by,
    `Away ${daysText(away.first_day, away.last_day)}`,
    ...(away.note ? [away.note] : []),
  ].join(' · ');
}

/**
 * Members' open meal change requests (B41) and away requests (B16), a row
 * each, for the owner and managers: Approve changes the meal at once,
 * Decline leaves it. On Meals' Change requests card and Home's Needs you.
 */
export default class RequestRows extends Component {
  @service declare meals: MealsService;

  /** The away request the API last refused to answer, and why (B17). */
  @tracked refused: { id: string; message: string | null } | null = null;

  @action async decide(
    request: ChangeRequest,
    decision: 'approve' | 'decline',
  ): Promise<void> {
    await this.meals.decide(request.id, decision);
  }

  /** Approve or decline an away request (B16). */
  @action async answerAway(
    away: AwayDay,
    answer: 'approve' | 'decline',
  ): Promise<void> {
    this.refused = null;
    try {
      await (answer === 'approve'
        ? this.meals.approveAway(away.id)
        : this.meals.declineAway(away.id));
    } catch (error) {
      const refusal = refusalFrom(error);
      if (!refusal) throw error;
      this.refused = { id: away.id, message: refusal.message };
    }
  }

  refusedMessage = (away: AwayDay): string | null =>
    this.refused?.id === away.id ? this.refused.message : null;

  <template>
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
    {{#each this.meals.awayRequests as |away|}}
      <div
        class="flex flex-wrap items-center justify-between gap-2 border-t border-divider px-4 py-2.5"
        data-test-away-request={{away.id}}
      >
        <span class="text-sm" data-test-request-text>{{awayRequestText
            away
          }}</span>
        <span class="flex gap-2">
          <Button
            @variant="outline"
            class="px-3.5!"
            data-test-approve-away={{away.id}}
            {{on "click" (fn this.answerAway away "approve")}}
          >Approve</Button>
          <Button
            @variant="link"
            data-test-decline-away={{away.id}}
            {{on "click" (fn this.answerAway away "decline")}}
          >Decline</Button>
        </span>
        {{#let (this.refusedMessage away) as |message|}}
          {{#if message}}
            <FormError
              class="basis-full"
              data-test-away-error
            >{{message}}</FormError>
          {{/if}}
        {{/let}}
      </div>
    {{/each}}
  </template>
}
