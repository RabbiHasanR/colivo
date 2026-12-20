import Component from '@glimmer/component';
import { service } from '@ember/service';
import type FundsService from '../../services/funds';
import type MealsService from '../../services/meals';
import type SessionService from '../../services/session';
import { fundOf, isNone } from '../../utils/funds';
import { mealCount } from '../../utils/meals';
import { formatTaka } from '../../utils/money';
import { firstName } from '../../utils/names';
import StatCard from './stat-card';

interface HomeStatsSignature {
  Args: {
    /** The month the home is in: `November 2026`. */
    month: string;
  };
}

/**
 * Home's stat cards (colivo-design/web/WebHomeEmpty.html): the home fund,
 * the cost per meal and the month's groceries, as the API answers them
 * (B36), and what I put in the grocery fund (B51); bills wait for Phase 5.
 */
export default class HomeStats extends Component<HomeStatsSignature> {
  @service declare funds: FundsService;
  @service declare meals: MealsService;
  @service declare session: SessionService;

  get homeFund(): string {
    return fundOf(this.funds.shown, 'home')?.total ?? '0';
  }

  /** Who holds the home fund: "Rabbi ৳200 · Maruf ৳100", or none yet. */
  get homeFundNote(): string {
    const holders = (fundOf(this.funds.shown, 'home')?.holders ?? []).filter(
      (each) => !isNone(each.cash),
    );
    if (!holders.length) return 'No payments yet';
    return holders
      .map((each) => `${firstName(each.name)} ${formatTaka(each.cash)}`)
      .join(' · ');
  }

  get costPerMeal(): string | null {
    return this.meals.month?.cost_per_meal ?? null;
  }

  get mealsNote(): string {
    return `${mealCount(this.meals.month?.billable_meals ?? '0')} meals`;
  }

  get groceries(): string {
    return this.meals.month?.groceries ?? '0';
  }

  /** My row of the grocery fund's money put in this month, if any (B51). */
  get myPutIn() {
    const myId = this.session.me?.membership.id;
    return fundOf(this.funds.shown, 'grocery')?.put_in_by.find(
      (row) => row.member.id === myId,
    );
  }

  /** What I put in that counts: confirmed. */
  get putIn(): string {
    return this.myPutIn?.confirmed ?? '0';
  }

  /** "Grocery fund · December", and " · ৳200 waiting" while some waits. */
  get putInNote(): string {
    // The month's name alone, from "December 2026".
    const month = this.args.month.split(' ')[0] ?? '';
    const waiting = this.myPutIn?.waiting ?? '0';
    return [
      `Grocery fund · ${month}`,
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
          data-test-stat="cost-per-meal"
        />
      {{/if}}
      <StatCard
        @label="Groceries"
        @value={{formatTaka this.groceries}}
        @note={{@month}}
        @empty={{isNone this.groceries}}
        data-test-stat="groceries"
      />
      <StatCard
        @label="I put in"
        @value={{formatTaka this.putIn}}
        @note={{this.putInNote}}
        @empty={{isNone this.putIn}}
        data-test-stat="put-in"
      />
      <StatCard
        @label="Bills to pay"
        @value="৳0"
        @note="Add bills in settings"
        @empty={{true}}
      />
    </div>
  </template>
}
