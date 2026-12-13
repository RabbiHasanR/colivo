import {
  apiRequest,
  jsonRequest,
  readRequest,
  saveRequest,
  type Records,
} from './request';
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
export type MealDayFields = Schemas['HomeGuestsIn'];
export type SavedMealDay = Schemas['MealDayOut'];
/** Sessions of a date to confirm, and what confirming answers. */
export type ConfirmFields = Schemas['ConfirmIn'];
export type Confirmed = Schemas['ConfirmedOut'];
export type UndoFields = Schemas['MealDayKeyIn'];
/** My own meals, eating or not, and what a plan answers (B55, B56). */
export type MealPlanFields = Schemas['MealPlanIn'];
export type MealPlan = Schemas['MealPlanOut'];
export type Skipped = Schemas['SkippedOut'];
/** What a plan or an undo changed today, for Home (B62). */
export type TodayChange = Schemas['TodayChangeOut'];
/** My own meals to put back to the default (B57, B63). */
export type MealUndoFields = Schemas['MealUndoIn'];
/** A run of days I answered the same way (B65). */
export type Planned = Schemas['PlannedOut'];
/** A meal session on Home rules, and what saving them sends. */
export type ChangeRequest = Schemas['ChangeRequestOut'];
export type ChangeRequestFields = Schemas['ChangeRequestIn'];
export type RequestDecided = Schemas['RequestDecidedOut'];

/** Each session's default meals, and what saving them sends (B44-B46). */
export type MealDefaults = Schemas['MealDefaultsOut'];
export type MyDefaultsFields = Schemas['MyDefaultsIn'];
export type MealDefaultFields = Schemas['MealDefaultIn'];

/** A member's away days (Phase 3c). */
export type AwayDay = Schemas['AwayOut'];
export type AwayFields = Schemas['AwayIn'];
export type AwayChangeFields = Schemas['AwayChangeIn'];
export type AwayChanged = Schemas['AwayChangedOut'];

export type MealSession = Schemas['MealSessionOut'];
export type MealSessionFields = Schemas['MealSessionIn'];
export type NewMealSessionFields = Schemas['NewMealSessionIn'];

const TODAY: Records = { resource: 'todays-meals' };
const MONTH: Records = { resource: 'meal-month', id: 'month' };
const SESSION: Records = { resource: 'meal-session' };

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
 * Set a day's home guests in one or more sessions (owner and managers). Its
 * answer, a day per session, updates the page by hand, so it names no
 * records.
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

/**
 * Undo a session's confirmation on a date (owner and managers, before it
 * closes). Its answer updates the page by hand, so it names no records.
 */
export function undoConfirm(fields: UndoFields) {
  return jsonRequest('POST', 'meal-days/undo-confirm', fields);
}

/**
 * Set my own meals, eating or not (B55, B56). Its answer updates the page
 * by hand, so it names no records.
 */
export function planMeals(fields: MealPlanFields) {
  return jsonRequest('POST', 'meal-entries/plan', fields);
}

/**
 * Put my meals back to the default (B57, B63). Its answer updates the page
 * by hand, so it names no records.
 */
export function undoMeals(fields: MealUndoFields) {
  return jsonRequest('POST', 'meal-entries/undo', fields);
}

/**
 * My answered meals from today to the end of next month, as runs (B65):
 * a record per run, kept in the cache.
 */
export function getPlannedMeals() {
  return readRequest('meal-entries/planned', { resource: 'meal-plan' });
}

/** The home's meal sessions for Home rules, with their weights this month. */
export function getMealSessions() {
  return readRequest('meal-sessions', SESSION);
}

/**
 * Turn the sessions on or off and set their weights (owner only). The
 * answer replaces the cached sessions.
 */
export function saveMealSessions(sessions: MealSessionFields[]) {
  return saveRequest('PUT', 'meal-sessions', sessions, {
    ...SESSION,
    replaces: 'meal-sessions',
  });
}

/**
 * Add a session, on and last (owner and managers, B50). The answer, every
 * session, replaces the cached sessions.
 */
export function addMealSession(fields: NewMealSessionFields) {
  return saveRequest('POST', 'meal-sessions', fields, {
    ...SESSION,
    replaces: 'meal-sessions',
  });
}

/**
 * Remove a session from today (owner and managers, B53). The answer, the
 * sessions left, replaces the cached sessions.
 */
export function removeMealSession(id: string) {
  return saveRequest('DELETE', `meal-sessions/${id}`, undefined, {
    ...SESSION,
    replaces: 'meal-sessions',
  });
}

/**
 * Ask to change one's own meals after the lock (B40). Its answer is cached
 * as a request, so the grid shows it as asked (B86).
 */
export function askChange(fields: ChangeRequestFields) {
  return saveRequest('POST', 'meal-change-requests', fields, {
    resource: 'meal-change-request',
  });
}

/**
 * Open change requests (owner and managers: everyone's, a member their
 * own). Always read from the API, as others change them (B88); still kept
 * in the cache, so an ask or a decision updates the cached list.
 */
export function getChangeRequests() {
  const read = readRequest('meal-change-requests', {
    resource: 'meal-change-request',
  });
  return { ...read, cacheOptions: { ...read.cacheOptions, reload: true } };
}

/**
 * Approve or decline a change request (owner and managers, B41). Its answer
 * updates the page by hand, so it names no records.
 */
export function decideRequest(id: string, decision: 'approve' | 'decline') {
  return apiRequest('POST', `meal-change-requests/${id}/${decision}`);
}

const DEFAULTS: Records = { resource: 'meal-defaults' };

/** Each session's default meals: the home's and mine (B44-B46), kept in the cache. */
export function getMealDefaults() {
  return readRequest('meal-defaults', DEFAULTS);
}

/**
 * Set all my own default meals and whether the home's count (B44, B46).
 * The answer replaces the cached defaults.
 */
export function saveMyDefaults(fields: MyDefaultsFields) {
  return saveRequest('PUT', 'meal-defaults/me', fields, {
    ...DEFAULTS,
    replaces: 'meal-defaults',
  });
}

/**
 * Set the home's default meals for everyone (owner and managers, B45); a
 * session not sent keeps its own. The answer replaces the cached defaults.
 */
export function saveHomeDefaults(defaults: MealDefaultFields[]) {
  return saveRequest('PUT', 'meal-defaults/home', defaults, {
    ...DEFAULTS,
    replaces: 'meal-defaults',
  });
}

/** My away days, latest first (B1): a record each, kept in the cache. */
export function getAwayDays(membershipId?: string) {
  const path = membershipId
    ? `away-days?membership_id=${membershipId}`
    : 'away-days';
  return readRequest(path, { resource: 'away-day' });
}

/**
 * Add away days (B1, B2). Its answer updates the page by hand, so it names
 * no records.
 */
export function addAwayDays(fields: AwayFields) {
  return jsonRequest('POST', 'away-days', fields);
}

/** Change away days' dates or note (B5), shown as an add is. */
export function changeAwayDays(id: string, fields: AwayChangeFields) {
  return jsonRequest('PATCH', `away-days/${id}`, fields);
}

/** Cancel away days (B5), shown as an add is. */
export function cancelAwayDays(id: string) {
  return jsonRequest('POST', `away-days/${id}/cancel`, {});
}

/**
 * The home's away requests (owner and managers, B16). Always read from the
 * API, as members ask at any time.
 */
export function getAwayRequests() {
  const read = readRequest('away-days/requests', { resource: 'away-day' });
  return { ...read, cacheOptions: { ...read.cacheOptions, reload: true } };
}

/** Approve an away request (owner and managers, B16), shown as an add is. */
export function approveAwayDays(id: string) {
  return apiRequest('POST', `away-days/${id}/approve`);
}

/**
 * Decline an away request (owner and managers, B16). Its answer updates
 * the page by hand, so it names no records.
 */
export function declineAwayDays(id: string) {
  return apiRequest('POST', `away-days/${id}/decline`);
}
