import { http, HttpResponse } from 'msw';
import type { components } from 'colivo-web/data/types/api.generated';

/**
 * Typed API bodies for meals (Phase 3), shared by web tests. Typed with the
 * generated API types, so a changed contract fails `make lint`.
 */
type Schemas = components['schemas'];
export type TodaysMeals = Schemas['TodaysMealsOut'];
export type TodayMember = Schemas['TodayMemberOut'];
export type MealEntry = Schemas['MealEntryOut'];
export type MealEntryFields = Schemas['MealEntryIn'];

export const LUNCH_ID = '01a1fd00-0000-7000-8000-0000000003a1';
export const DINNER_ID = '01a1fd00-0000-7000-8000-0000000003a2';
/** Rabbi is `me()`'s membership; Maruf and Hijam live with him. */
export const RABBI_ID = '01a1fd00-0000-7000-8000-000000000002';
export const MARUF_ID = '01a1fd00-0000-7000-8000-0000000003b1';
export const HIJAM_ID = '01a1fd00-0000-7000-8000-0000000003b2';

/** Someone's lunch and dinner today: `[own, guests]` each. */
export function todayMember(
  membership_id: string,
  name: string,
  lunch: [string, string],
  dinner: [string, string],
  total: string,
): TodayMember {
  return {
    membership_id,
    name,
    meals: [
      { meal_session_id: LUNCH_ID, own: lunch[0], guests: lunch[1] },
      { meal_session_id: DINNER_ID, own: dinner[0], guests: dinner[1] },
    ],
    total,
  };
}

/** Today's meals on 21 Nov 2026: Lunch and Dinner on. */
export function todaysMeals(fields: Partial<TodaysMeals> = {}): TodaysMeals {
  return {
    date: '2026-11-21',
    sessions: [
      { id: LUNCH_ID, kind: 'lunch', cook_for: '0' },
      { id: DINNER_ID, kind: 'dinner', cook_for: '0' },
    ],
    cook_for_total: '0',
    members: [],
    my_membership_id: null,
    ...fields,
  };
}

/** A new home: only Rabbi lives there, with no meals yet. */
export const onlyRabbiToday = todaysMeals({
  members: [todayMember(RABBI_ID, 'Rabbi Hasan', ['0', '0'], ['0', '0'], '0')],
  my_membership_id: RABBI_ID,
});

/** `GET /meals/today` answers with `today`. */
export function todaysMealsApi(today: TodaysMeals = onlyRabbiToday) {
  return http.get('*/api/v1/meals/today', () =>
    HttpResponse.json({ success: true, message: "Today's meals", data: today }),
  );
}

/** The totals a save answers with; the grid's three are 0 unless given. */
type SavedTotals = Pick<
  MealEntry,
  'member_total' | 'cook_for' | 'cook_for_total'
> &
  Partial<Pick<MealEntry, 'day_total' | 'column_total' | 'month_total'>>;

/**
 * `PUT /meal-entries` answers with the counts sent and the totals given
 * (the API works them out; a test only says what it answers). Each body
 * sent is added to `sent`.
 */
export function saveMealsApi(
  totals: SavedTotals,
  sent: MealEntryFields[] = [],
) {
  return http.put('*/api/v1/meal-entries', async ({ request }) => {
    const fields = (await request.json()) as MealEntryFields;
    sent.push(fields);
    const saved: MealEntry = {
      ...fields,
      own: String(fields.own),
      guests: String(fields.guests),
      day_total: '0',
      column_total: '0',
      month_total: '0',
      ...totals,
    };
    return HttpResponse.json({
      success: true,
      message: 'Meals saved',
      data: saved,
    });
  });
}

/** `PUT /meal-entries` refuses with `status` and the API's `message`. */
export function refuseMealsApi(status: number, message: string) {
  return http.put('*/api/v1/meal-entries', () =>
    HttpResponse.json(
      { success: false, message, errors: [message] },
      { status },
    ),
  );
}
