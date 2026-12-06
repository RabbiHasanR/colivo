import { jsonRequest, readRequest, type Records } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];

/** Who lives in the home today, their meals, and Cook for (`GET /meals/today`). */
export type TodaysMeals = Schemas['TodaysMealsOut'];
export type TodayMember = Schemas['TodayMemberOut'];
export type TodaySession = Schemas['TodaySessionOut'];
export type MealCount = Schemas['MealCountOut'];
/** One member's meals for a date and session, and the saved answer. */
export type MealEntryFields = Schemas['MealEntryIn'];
export type SavedMeals = Schemas['MealEntryOut'];

const TODAY: Records = { resource: 'todays-meals' };

/** Today's meals in the home: one record, kept in the cache (B70). */
export function getTodaysMeals() {
  return readRequest('meals/today', TODAY);
}

/**
 * Set a member's meals for a date and session. Its answer updates Home by
 * hand (`MealsService.save`), so it names no records.
 */
export function saveMealEntry(fields: MealEntryFields) {
  return jsonRequest('PUT', 'meal-entries', fields);
}
