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
/** The meal grid for a month (`GET /meals?month=`). */
export type MealMonth = Schemas['MealMonthOut'];
export type GridMember = Schemas['GridMemberOut'];
export type GridSession = Schemas['GridSessionOut'];
/** A session on a date: its home guests and confirmation. */
export type SessionDay = Schemas['SessionDayOut'];
/** Home guests for a date and session, and the saved answer. */
export type MealDayFields = Schemas['MealDayIn'];
export type SavedMealDay = Schemas['MealDayOut'];
/** Sessions of a date to confirm, and what confirming answers. */
export type ConfirmFields = Schemas['ConfirmIn'];
export type Confirmed = Schemas['ConfirmedOut'];

const TODAY: Records = { resource: 'todays-meals' };
const MONTH: Records = { resource: 'meal-month', id: 'month' };

/** Today's meals in the home: one record, kept in the cache (B70). */
export function getTodaysMeals() {
  return readRequest('meals/today', TODAY);
}

/**
 * A month's meal grid (its 1st), or this month's with none given: a
 * record per month, kept in the cache (B12).
 */
export function getMealMonth(month?: string) {
  return readRequest(month ? `meals?month=${month}` : 'meals', MONTH);
}

/**
 * Set a member's meals for a date and session. Its answer updates Home by
 * hand (`MealsService.save`), so it names no records.
 */
export function saveMealEntry(fields: MealEntryFields) {
  return jsonRequest('PUT', 'meal-entries', fields);
}

/**
 * Set the home guests of a date and session (owner and managers). Its
 * answer updates the page by hand, so it names no records.
 */
export function saveHomeGuests(fields: MealDayFields) {
  return jsonRequest('PUT', 'meal-days', fields);
}

/**
 * Confirm sessions of a date (owner and managers). Its answer updates the
 * page by hand, so it names no records.
 */
export function confirmMeals(fields: ConfirmFields) {
  return jsonRequest('POST', 'meal-days/confirm', fields);
}
