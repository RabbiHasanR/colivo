import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import {
  getTodaysMeals,
  saveMealEntry,
  type MealEntryFields,
  type SavedMeals,
  type TodaysMeals,
} from '../data/builders/meals';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  MealCount,
  MealEntryFields,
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

/** Meals (Phase 3): today's meals on Home. */
export default class MealsService extends Service {
  @service declare store: Store;

  /**
   * Today's meals as Home shows them: a plain copy of the cached record, so
   * emptying the cache (switching home) never takes them off the page.
   */
  @tracked today: TodaysMeals | null = null;

  /** Read today's meals (from the cache while fresh) for Home to show. */
  async readToday(): Promise<void> {
    await this.store.request(getTodaysMeals());
    this.today = this.store.plain<TodaysMeals>('todays-meals', 'todays-meals');
  }

  /**
   * Save one session's meals. Home and the cached record show the answer
   * at once, with nothing read again (B72).
   */
  async saveMeals(fields: MealEntryFields): Promise<void> {
    const { content } = await this.store.request<SavedMeals>(
      saveMealEntry(fields),
    );
    if (!this.today) return;
    this.today = withSaved(this.today, content);
    const { sessions, cook_for_total, members } = this.today;
    this.store.updateIfRead('todays-meals', 'todays-meals', {
      sessions,
      cook_for_total,
      members,
    });
  }
}

declare module '@ember/service' {
  interface Registry {
    meals: MealsService;
  }
}
