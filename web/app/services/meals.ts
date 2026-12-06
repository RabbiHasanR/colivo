import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import {
  getMealMonth,
  getTodaysMeals,
  saveHomeGuests,
  saveMealEntry,
  type MealDayFields,
  type MealEntryFields,
  type MealMonth,
  type SavedMealDay,
  type SavedMeals,
  type TodaysMeals,
} from '../data/builders/meals';
import type { Doc } from '../data/builders/request';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  GridMember,
  GridSession,
  MealCount,
  MealDayFields,
  MealEntryFields,
  MealMonth,
  TodayMember,
  TodaySession,
  TodaysMeals,
} from '../data/builders/meals';

/** Today's meals with a saved entry in place: its counts and the totals. */
function withSaved(today: TodaysMeals, saved: SavedMeals): TodaysMeals {
  const { meal_session_id: sessionId, own, guests } = saved;
  return {
    ...today,
    sessions: today.sessions.map((session) =>
      session.id === sessionId
        ? { ...session, cook_for: saved.cook_for }
        : session,
    ),
    cook_for_total: saved.cook_for_total,
    members: today.members.map((member) =>
      member.membership_id === saved.membership_id
        ? {
            ...member,
            total: saved.member_total,
            meals: member.meals.map((meal) =>
              meal.meal_session_id === sessionId
                ? { ...meal, own, guests }
                : meal,
            ),
          }
        : member,
    ),
  };
}

/** The grid's fields with a saved entry in place: its cell and the totals. */
function gridWithSaved(grid: MealMonth, saved: SavedMeals) {
  const { membership_id, meal_session_id, served_on, own, guests } = saved;
  const inColumn = (each: { membership_id: string; meal_session_id: string }) =>
    each.membership_id === membership_id &&
    each.meal_session_id === meal_session_id;
  return {
    entries: [
      ...grid.entries.filter(
        (each) => !(inColumn(each) && each.served_on === served_on),
      ),
      { membership_id, meal_session_id, served_on, own, guests },
    ],
    day_totals: grid.day_totals.map((day) =>
      day.served_on === served_on ? { ...day, total: saved.day_total } : day,
    ),
    column_totals: grid.column_totals.map((column) =>
      inColumn(column) ? { ...column, total: saved.column_total } : column,
    ),
    total: saved.month_total,
  };
}

/** Meals (Phase 3): today's meals on Home, and the meal grid. */
export default class MealsService extends Service {
  @service declare store: Store;

  /**
   * Today's meals as Home shows them: a plain copy of the cached record, so
   * emptying the cache (switching home) never takes them off the page.
   */
  @tracked today: TodaysMeals | null = null;

  /** The month the meal grid shows: a plain copy, as with `today`. */
  @tracked month: MealMonth | null = null;

  /** Read today's meals (from the cache while fresh) for Home to show. */
  async readToday(): Promise<void> {
    await this.store.request(getTodaysMeals());
    this.today = this.store.plain<TodaysMeals>('todays-meals', 'todays-meals');
  }

  /** Read a month's meal grid (from the cache while fresh), this month's with none given. */
  async readMonth(month?: string): Promise<void> {
    const { content } = await this.store.request<Doc<{ id: string }>>(
      getMealMonth(month),
    );
    this.month = this.store.plain<MealMonth>('meal-month', content.data.id);
  }

  /**
   * Save one session's meals. Home and the cached record show the answer
   * at once, with nothing read again (B72), when the date is today: the
   * grid saves other days too (B12).
   */
  async saveMeals(fields: MealEntryFields): Promise<void> {
    const { content } = await this.store.request<SavedMeals>(
      saveMealEntry(fields),
    );
    this.showInGrid(content);
    if (this.today?.date !== content.served_on) return;
    const { sessions, cook_for_total, members } = withSaved(
      this.today,
      content,
    );
    this.showToday({ sessions, cook_for_total, members });
  }

  /**
   * Set the home guests of a date and session (B17). Home shows the
   * answer's Cook for and home guests at once when the date is today.
   */
  async saveHomeGuests(fields: MealDayFields): Promise<void> {
    const { content } = await this.store.request<SavedMealDay>(
      saveHomeGuests(fields),
    );
    if (this.today?.date !== content.served_on) return;
    this.showToday({
      sessions: this.today.sessions.map((session) =>
        session.id === content.meal_session_id
          ? {
              ...session,
              cook_for: content.cook_for,
              home_guests: content.home_guests,
            }
          : session,
      ),
      cook_for_total: content.cook_for_total,
      home_guests_total: content.day_home_guests,
    });
  }

  /** Today's meals with `fields` changed, on Home and in the cache (B72). */
  private showToday(fields: Partial<TodaysMeals>): void {
    if (!this.today) return;
    this.today = { ...this.today, ...fields };
    this.store.updateIfRead('todays-meals', 'todays-meals', fields);
  }

  /** The saved entry in its month's grid, if that month was read (B12). */
  private showInGrid(saved: SavedMeals): void {
    const month = `${saved.served_on.slice(0, 8)}01`;
    const grid = this.store.plain<Partial<MealMonth>>('meal-month', month);
    if (!grid.entries) return;
    const fields = gridWithSaved(grid as MealMonth, saved);
    this.store.updateIfRead('meal-month', month, fields);
    if (this.month?.month === month) this.month = { ...this.month, ...fields };
  }
}

declare module '@ember/service' {
  interface Registry {
    meals: MealsService;
  }
}
