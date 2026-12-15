import Component from '@glimmer/component';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type RouterService from '@ember/routing/router-service';
import type EntriesService from '../../services/entries';
import { formatMonth } from '../../utils/months';
import Select, { type SelectOption } from '../ui/select';

/**
 * Expenses' header (colivo-design/web/WebExpenses.html) and its month
 * picker, offering the months the API answered (B6): the tab on screen
 * moves to the month chosen (B23).
 */
export default class ExpensesHeader extends Component {
  @service declare entries: EntriesService;
  @service declare router: RouterService;

  get monthOptions(): SelectOption[] {
    return (this.entries.month?.months ?? []).map((value) => ({
      value,
      label: formatMonth(value),
    }));
  }

  @action chooseMonth(month: string): void {
    void this.router.transitionTo({ queryParams: { month } });
  }

  <template>
    <header class="flex flex-wrap items-end justify-between gap-3">
      <div class="flex flex-col gap-1">
        <p class="text-[13px] text-muted">Groceries, bills and the grocery fund</p>
        <h1 class="text-3xl font-semibold">Expenses</h1>
      </div>
      {{#if this.entries.month}}
        <Select
          aria-label="Month"
          class="h-10! w-auto! text-sm! font-medium"
          @options={{this.monthOptions}}
          @value={{this.entries.month.month}}
          @onChange={{this.chooseMonth}}
          data-test-expenses-month
        />
      {{/if}}
    </header>
  </template>
}
