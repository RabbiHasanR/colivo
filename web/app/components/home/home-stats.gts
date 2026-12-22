import Component from '@glimmer/component';
import { service } from '@ember/service';
import type HomeSummaryService from '../../services/home-summary';
import { homeFundNote, isNone } from '../../utils/funds';
import { mealCount } from '../../utils/meals';
import { formatTaka } from '../../utils/money';
import StatCard from './stat-card';

interface HomeStatsSignature {
  Args: {
    /** The month the home is in: `November 2026`. */
    month: string;
    /** The summary isn't read yet: the cards show their labels (B63). */
    loading?: boolean;
  };
}

/**
 * Home's stat cards (colivo-design/web/WebHomeEmpty.html): the home fund,
 * the cost per meal, the month's groceries (B36), what I paid (B58) and the
 * bills the home still owes (Phase 5 B13), as the API's summary answers them.
 */
export default class HomeStats extends Component<HomeStatsSignature> {
  @service declare homeSummary: HomeSummaryService;

  get homeFund(): string {
    return this.homeSummary.shown?.home_fund.total ?? '0';
  }

  get homeFundNote(): string {
    return homeFundNote(this.homeSummary.shown?.home_fund);
  }

  get costPerMeal(): string | null {
    return this.homeSummary.shown?.cost_per_meal ?? null;
  }

  get mealsNote(): string {
    return `${mealCount(this.homeSummary.shown?.billable_meals ?? '0')} meals`;
  }

  get groceries(): string {
    return this.homeSummary.shown?.groceries ?? '0';
  }

  get billsToPay(): string {
    return this.homeSummary.shown?.bills_to_pay ?? '0';
  }

  get iPaid(): string {
    return this.homeSummary.shown?.i_paid.total ?? '0';
  }

  /** "Fund ৳2,000 · Pocket ৳1,000", and " · ৳200 waiting" while some waits. */
  get iPaidNote(): string {
    const paid = this.homeSummary.shown?.i_paid;
    const waiting = paid?.waiting ?? '0';
    return [
      `Fund ${formatTaka(paid?.fund ?? '0')}`,
      `Pocket ${formatTaka(paid?.pocket ?? '0')}`,
      isNone(waiting) ? null : `${formatTaka(waiting)} waiting`,
    ]
      .filter(Boolean)
      .join(' · ');
  }

  <template>
    <div class="flex flex-wrap gap-3">
      <StatCard
        @label="Home fund"
        @value={{formatTaka this.homeFund}}
        @note={{this.homeFundNote}}
        @empty={{isNone this.homeFund}}
        @loading={{@loading}}
        data-test-stat="home-fund"
      />
      {{#if this.costPerMeal}}
        <StatCard
          @label="Cost per meal"
          @value={{formatTaka this.costPerMeal}}
          @note={{this.mealsNote}}
          data-test-stat="cost-per-meal"
        />
      {{else}}
        <StatCard
          @label="Cost per meal"
          @value="—"
          @note="Shows after the first groceries"
          @empty={{true}}
          @loading={{@loading}}
          data-test-stat="cost-per-meal"
        />
      {{/if}}
      <StatCard
        @label="Groceries"
        @value={{formatTaka this.groceries}}
        @note={{@month}}
        @empty={{isNone this.groceries}}
        @loading={{@loading}}
        data-test-stat="groceries"
      />
      <StatCard
        @label="I paid"
        @value={{formatTaka this.iPaid}}
        @note={{this.iPaidNote}}
        @empty={{isNone this.iPaid}}
        @loading={{@loading}}
        data-test-stat="i-paid"
      />
      <StatCard
        @label="Bills to pay"
        @value={{formatTaka this.billsToPay}}
        @note={{@month}}
        @empty={{isNone this.billsToPay}}
        @loading={{@loading}}
        data-test-stat="bills-to-pay"
      />
    </div>
  </template>
}
