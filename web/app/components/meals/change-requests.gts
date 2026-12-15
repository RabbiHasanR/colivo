import Component from '@glimmer/component';
import { service } from '@ember/service';
import type MealsService from '../../services/meals';
import Card from '../ui/card';
import Tag from '../ui/tag';
import RequestRows from './request-rows';

/**
 * Members' open change and away requests, for the owner and managers on
 * Meals (B41, B16), with the number waiting.
 */
export default class ChangeRequests extends Component {
  @service declare meals: MealsService;

  /** Meal and away requests waiting, counted together. */
  get waiting(): number {
    return this.meals.requests.length + this.meals.awayRequests.length;
  }

  <template>
    {{#if this.waiting}}
      <Card class="flex min-w-0 flex-col" data-test-change-requests>
        <div
          class="flex items-center justify-between gap-2.5 px-4 pt-3.5 pb-1.5"
        >
          <h2 class="font-sans text-base font-semibold">Change requests</h2>
          <Tag @tone="brown" data-test-waiting>{{this.waiting}}</Tag>
        </div>
        <RequestRows />
      </Card>
    {{/if}}
  </template>
}
