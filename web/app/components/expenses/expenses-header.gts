import Component from '@glimmer/component';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type RouterService from '@ember/routing/router-service';
import type SessionService from '../../services/session';
import {
  DEFAULT_TIME_ZONE,
  formatMonth,
  monthsFrom,
  thisMonth,
} from '../../utils/months';
import Select, { type SelectOption } from '../ui/select';

interface ExpensesHeaderSignature {
  Args: {
    /** What the page is about, over its title. */
    eyebrow: string;
    /** The month asked for: none for this month. */
    month?: string;
  };
  /** What can be done here, beside the month: + Add expense. */
  Blocks: { default: [] };
}

/**
 * Expenses' header (colivo-design/web/WebExpenses.html) and its month
 * picker, from the home's first month to this month (B72): the tab on
 * screen moves to the month chosen (B23).
 */
export default class ExpensesHeader extends Component<ExpensesHeaderSignature> {
  @service declare router: RouterService;
  @service declare session: SessionService;

  get month(): string {
    return this.args.month ?? thisMonth(new Date(), DEFAULT_TIME_ZONE);
  }

  get monthOptions(): SelectOption[] {
    const first = this.session.me?.home.first_month ?? this.month;
    return monthsFrom(first, new Date(), DEFAULT_TIME_ZONE).map((value) => ({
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
        <p class="text-[13px] text-muted">{{@eyebrow}}</p>
        <h1 class="text-3xl font-semibold">Expenses</h1>
      </div>
      <div class="flex flex-wrap items-center gap-2.5">
        <Select
          aria-label="Month"
          class="h-10! w-auto! text-sm! font-medium"
          @options={{this.monthOptions}}
          @value={{this.month}}
          @onChange={{this.chooseMonth}}
          data-test-expenses-month
        />
        {{yield}}
      </div>
    </header>
  </template>
}
