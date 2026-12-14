import { http, HttpResponse } from 'msw';
import type { components } from 'colivo-web/data/types/api.generated';

/**
 * Typed API bodies for meals (Phase 3), shared by web tests. Typed with the
 * generated API types, so a changed contract fails `make lint`.
 */
type Schemas = components['schemas'];
export type TodaysMeals = Schemas['TodaysMealsOut'];
export type TodayMember = Schemas['TodayMemberOut'];
export type TodaySession = Schemas['TodaySessionOut'];
export type MealEntry = Schemas['MealEntryOut'];
export type MealEntryFields = Schemas['MealEntryIn'];

export const BREAKFAST_ID = '01a1fd00-0000-7000-8000-0000000003a0';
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
      {
        meal_session_id: LUNCH_ID,
        own: lunch[0],
        guests: lunch[1],
        sure: false,
        is_default: false,
      },
      {
        meal_session_id: DINNER_ID,
        own: dinner[0],
        guests: dinner[1],
        sure: false,
        is_default: false,
      },
    ],
    total,
  };
}

/** When each session closes in a new home (B34), as the API writes it. */
const CLOSES_AT: Record<string, string> = {
  Breakfast: '07:00:00',
  Lunch: '12:00:00',
  Dinner: '18:00:00',
};

/** A session today: no home guests and waiting, unless given. */
export function todaySession(
  id: string,
  name: string,
  cook_for: string,
  fields: Partial<TodaySession> = {},
): TodaySession {
  return {
    id,
    name,
    closes_at: CLOSES_AT[name] ?? '17:00:00',
    cook_for,
    home_guests: 0,
    confirmed_by: null,
    confirmed_at: null,
    locked: false,
    can_undo: false,
    my_request: null,
    ...fields,
  };
}

/** Today's meals on 21 Nov 2026: Lunch and Dinner on. */
export function todaysMeals(fields: Partial<TodaysMeals> = {}): TodaysMeals {
  return {
    date: '2026-11-21',
    last_day: '2026-11-30',
    sessions: [
      todaySession(LUNCH_ID, 'Lunch', '0'),
      todaySession(DINNER_ID, 'Dinner', '0'),
    ],
    cook_for_total: '0',
    home_guests_total: 0,
    members: [],
    my_membership_id: null,
    away: [],
    my_planned_until: null,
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

/**
 * The totals a save answers with; the grid's three and billable meals are
 * 0 unless given.
 */
type SavedTotals = Pick<
  MealEntry,
  'member_total' | 'cook_for' | 'cook_for_total'
> &
  Partial<
    Pick<
      MealEntry,
      | 'day_total'
      | 'column_total'
      | 'month_total'
      | 'billable'
      | 'billable_meals'
    >
  >;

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
      sure: fields.sure ?? false,
      is_default: false,
      day_total: '0',
      column_total: '0',
      month_total: '0',
      billable: '0',
      billable_meals: '0',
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

export type MealMonth = Schemas['MealMonthOut'];
export type GridMember = Schemas['GridMemberOut'];

/** Every day of November 2026, as the API writes dates. */
export function novemberDays(from = 1, to = 30): string[] {
  return Array.from(
    { length: to - from + 1 },
    (_, n) => `2026-11-${String(from + n).padStart(2, '0')}`,
  );
}

/**
 * Someone in the grid: the days they lived in the home (all November
 * unless given), those the one asking may change (all they lived), no
 * billable meals, no cost before groceries and no away days.
 */
export function gridMember(
  membership_id: string,
  name: string,
  open_days?: string[],
  lived_days: string[] = novemberDays(),
): GridMember {
  return {
    membership_id,
    name,
    lived_days,
    open_days: open_days ?? lived_days,
    billable: '0',
    cost: null,
    away: [],
  };
}

/**
 * November 2026's grid on 21 Nov, as a manager sees it: Hijam, Maruf and
 * Rabbi with Lunch and Dinner, every day open, no meals, home guests or
 * confirmations yet, and no groceries.
 */
export function mealMonth(fields: Partial<MealMonth> = {}): MealMonth {
  const members = fields.members ?? [
    gridMember(HIJAM_ID, 'Hijam Shusil'),
    gridMember(MARUF_ID, 'Maruf'),
    gridMember(RABBI_ID, 'Rabbi Hasan'),
  ];
  const sessions = fields.sessions ?? [
    { id: LUNCH_ID, name: 'Lunch', is_on: true, closed_today: false },
    { id: DINNER_ID, name: 'Dinner', is_on: true, closed_today: false },
  ];
  return {
    month: '2026-11-01',
    months: ['2026-11-01'],
    today: '2026-11-21',
    sessions,
    members,
    entries: [],
    day_totals: novemberDays().map((served_on) => ({ served_on, total: '0' })),
    column_totals: members.flatMap((member) =>
      sessions.map((session) => ({
        membership_id: member.membership_id,
        meal_session_id: session.id,
        total: '0',
      })),
    ),
    total: '0',
    days: [],
    home_guests_total: 0,
    billable_meals: '0',
    groceries: '0.00',
    cost_per_meal: null,
    cost_total: null,
    ...fields,
  };
}

/** `GET /meals` answers the month asked for (its 1st), or the first given. */
export function mealMonthApi(...months: MealMonth[]) {
  return http.get('*/api/v1/meals', ({ request }) => {
    const asked = new URL(request.url).searchParams.get('month');
    const month = months.find((each) => each.month === asked) ?? months[0]!;
    return HttpResponse.json({ success: true, message: 'Meals', data: month });
  });
}

export type SessionDay = Schemas['SessionDayOut'];
export type MealDay = Schemas['MealDayOut'];
export type MealDayFields = Schemas['HomeGuestsIn'];
export type Confirmed = Schemas['ConfirmedOut'];

/** A session on a date: no home guests and waiting, unless given. */
export function sessionDay(
  meal_session_id: string,
  served_on: string,
  fields: Partial<SessionDay> = {},
): SessionDay {
  return {
    meal_session_id,
    served_on,
    home_guests: 0,
    confirmed_by: null,
    confirmed_at: null,
    locked: false,
    ...fields,
  };
}

/**
 * `PUT /meal-days` answers a day per session sent, with its home guests,
 * waiting, and the totals given (the API works them out). Each body sent is
 * added to `sent`.
 */
export function saveHomeGuestsApi(
  totals: Pick<
    MealDay,
    'cook_for' | 'cook_for_total' | 'day_home_guests' | 'home_guests_total'
  >,
  sent: MealDayFields[] = [],
) {
  return http.put('*/api/v1/meal-days', async ({ request }) => {
    const fields = (await request.json()) as MealDayFields;
    sent.push(fields);
    const saved: MealDay[] = fields.sessions.map((each) => ({
      ...sessionDay(each.meal_session_id, fields.served_on, {
        home_guests: each.home_guests,
      }),
      ...totals,
      can_undo: false,
    }));
    return HttpResponse.json({
      success: true,
      message: 'Home guests saved',
      data: saved,
    });
  });
}

/** `PUT /meal-days` refuses with a status and message, as the API does. */
export function refuseHomeGuestsApi(status: number, message: string) {
  return http.put('*/api/v1/meal-days', () =>
    HttpResponse.json(
      { success: false, message, errors: [message] },
      { status },
    ),
  );
}

export type ConfirmFields = Schemas['ConfirmIn'];

/**
 * `POST /meal-days/confirm` answers with `confirmed`. Each body sent is
 * added to `sent`.
 */
/** A confirm or undo answer; `written` is none unless given (B68). */
type ConfirmAnswer = Omit<Confirmed, 'written'> &
  Partial<Pick<Confirmed, 'written'>>;

export function confirmMealsApi(
  confirmed: ConfirmAnswer,
  sent: ConfirmFields[] = [],
) {
  return http.post('*/api/v1/meal-days/confirm', async ({ request }) => {
    sent.push((await request.json()) as ConfirmFields);
    return HttpResponse.json({
      success: true,
      message: 'Meals confirmed',
      data: { written: [], ...confirmed },
    });
  });
}

/** A saved session day as confirm and undo answer: no totals, unless given. */
export function mealDay(
  meal_session_id: string,
  served_on: string,
  fields: Partial<MealDay> = {},
): MealDay {
  return {
    ...sessionDay(meal_session_id, served_on),
    cook_for: '0',
    cook_for_total: '0',
    day_home_guests: 0,
    home_guests_total: 0,
    can_undo: false,
    ...fields,
  };
}

export type UndoFields = Schemas['MealDayKeyIn'];

/**
 * `POST /meal-days/undo-confirm` answers with `undone`. Each body sent is
 * added to `sent`.
 */
export function undoConfirmApi(undone: ConfirmAnswer, sent: UndoFields[] = []) {
  return http.post('*/api/v1/meal-days/undo-confirm', async ({ request }) => {
    sent.push((await request.json()) as UndoFields);
    return HttpResponse.json({
      success: true,
      message: 'Confirmation undone',
      data: { written: [], ...undone },
    });
  });
}

export type MealPlanFields = Schemas['MealPlanIn'];
export type MealPlan = Schemas['MealPlanOut'];
export type TodayChange = Schemas['TodayChangeOut'];
export type MealUndoFields = Schemas['MealUndoIn'];

/**
 * What a plan or an undo answers for today (B62, B78), from today's meals
 * after it: each named member's meals in the sessions sent and their total
 * (mine with none named), their Cook for and the day's; null when the dates
 * don't start today, or none of them lives here today.
 */
export function todayChange(
  today: TodaysMeals,
  servedOn: string,
  sessionIds: string[],
  membershipIds?: string[] | null,
): TodayChange | null {
  const ids = membershipIds ?? [today.my_membership_id];
  const changed = today.members.filter((each) =>
    ids.includes(each.membership_id),
  );
  if (servedOn !== today.date || !changed.length) return null;
  return {
    members: changed.map((member) => ({
      membership_id: member.membership_id,
      meals: member.meals.filter((meal) =>
        sessionIds.includes(meal.meal_session_id),
      ),
      member_total: member.total,
    })),
    sessions: today.sessions
      .filter((session) => sessionIds.includes(session.id))
      .map(({ id, cook_for }) => ({ id, cook_for })),
    cook_for_total: today.cook_for_total,
  };
}

/**
 * `POST /meal-entries/plan` answers each of `todays` in turn (the last one
 * again after) as today's meals after it, cut to what changed today (B62),
 * every session sent saved (B55, B56). Each body sent is added to `sent`.
 */
export function planMealsApi(
  todays: TodaysMeals[],
  sent: MealPlanFields[] = [],
  answer: Partial<
    Pick<MealPlan, 'saved' | 'skipped' | 'month' | 'my_planned_until'>
  > = {},
) {
  let answered = 0;
  return http.post('*/api/v1/meal-entries/plan', async ({ request }) => {
    const fields = (await request.json()) as MealPlanFields;
    sent.push(fields);
    const today = todays[Math.min(answered, todays.length - 1)]!;
    answered += 1;
    const ids = fields.sessions.map((each) => each.meal_session_id);
    return HttpResponse.json({
      success: true,
      message: 'Meals planned',
      data: {
        saved: ids.length,
        skipped: [],
        today: todayChange(today, fields.served_on, ids, fields.membership_ids),
        month: null,
        my_planned_until: today.my_planned_until,
        ...answer,
      },
    });
  });
}

/**
 * `POST /meal-entries/undo` answers each of `todays` in turn as today's
 * meals after it, cut to what changed today, as a plan (B62, B63). Each body
 * sent is added to `sent`.
 */
export function undoMealsApi(
  todays: TodaysMeals[],
  sent: MealUndoFields[] = [],
  answer: Partial<
    Pick<MealPlan, 'saved' | 'skipped' | 'month' | 'my_planned_until'>
  > = {},
) {
  let answered = 0;
  return http.post('*/api/v1/meal-entries/undo', async ({ request }) => {
    const fields = (await request.json()) as MealUndoFields;
    sent.push(fields);
    const today = todays[Math.min(answered, todays.length - 1)]!;
    answered += 1;
    return HttpResponse.json({
      success: true,
      message: 'Meal back to the default',
      data: {
        saved: fields.meal_session_ids.length,
        skipped: [],
        today: todayChange(today, fields.served_on, fields.meal_session_ids),
        month: null,
        my_planned_until: today.my_planned_until,
        ...answer,
      },
    });
  });
}

export type Planned = Schemas['PlannedOut'];

/**
 * A planned run as `GET /meal-entries/planned` answers it (B65, B83): eating
 * with any count above 0 in `sessions`, else not eating; `[session id, own]`;
 * Maruf's unless another member is given.
 */
export function plannedRun(
  served_on: string,
  until: string,
  sessions: Array<[string, string]>,
  membership_id = MARUF_ID,
): Planned {
  const eating = sessions.some(([, own]) => Number(own) > 0);
  return {
    id: `${membership_id}:${served_on}:${eating ? 'eating' : 'not-eating'}`,
    membership_id,
    served_on,
    until,
    eating,
    sessions: sessions.map(([meal_session_id, own]) => ({
      meal_session_id,
      own,
    })),
  };
}

/**
 * `GET /meal-entries/planned` answers each of `answers` in turn (the last
 * one again after); with none, nothing planned.
 */
export function plannedMealsApi(...answers: Planned[][]) {
  let answered = 0;
  return http.get('*/api/v1/meal-entries/planned', () => {
    const runs = answers[Math.min(answered, answers.length - 1)] ?? [];
    answered += 1;
    return HttpResponse.json({
      success: true,
      message: 'Planned meals',
      data: runs,
    });
  });
}

/** A meal as a save or an undo answers it: the totals 0 unless given. */
export function savedMeal(
  fields: Pick<MealEntry, 'membership_id' | 'meal_session_id' | 'own'> &
    Partial<MealEntry>,
): MealEntry {
  return {
    served_on: '2026-11-21',
    guests: '0.0',
    sure: false,
    is_default: false,
    member_total: '0',
    cook_for: '0',
    cook_for_total: '0',
    day_total: '0',
    column_total: '0',
    month_total: '0',
    billable: '0',
    billable_meals: '0',
    ...fields,
  };
}

export type MealSession = Schemas['MealSessionOut'];
export type MealSessionFields = Schemas['MealSessionIn'];
export type NewMealSessionFields = Schemas['NewMealSessionIn'];

/** The id the API gives a session added in a test. */
export const SNACK_ID = '01a1fd00-0000-7000-8000-0000000003a3';

/** A new home's sessions: Breakfast off at half a meal, Lunch and Dinner on at 1. */
export const startingSessions: MealSession[] = [
  {
    id: BREAKFAST_ID,
    name: 'Breakfast',
    is_on: false,
    weight: '0.5',
    closes_at: CLOSES_AT['Breakfast']!,
  },
  {
    id: LUNCH_ID,
    name: 'Lunch',
    is_on: true,
    weight: '1.0',
    closes_at: CLOSES_AT['Lunch']!,
  },
  {
    id: DINNER_ID,
    name: 'Dinner',
    is_on: true,
    weight: '1.0',
    closes_at: CLOSES_AT['Dinner']!,
  },
];

/**
 * `GET`, `PUT` and `POST /meal-sessions`, starting with `sessions`. A save
 * answers with what was sent, in its order, as the API does; an add puts
 * the new session last, on, with `SNACK_ID`. Each body sent is added to
 * `sent` or `added`.
 */
export function mealSessionsApi(
  sessions: MealSession[] = startingSessions,
  sent: MealSessionFields[][] = [],
  added: NewMealSessionFields[] = [],
  removed: string[] = [],
) {
  let saved = sessions;
  return [
    http.get('*/api/v1/meal-sessions', () =>
      HttpResponse.json({
        success: true,
        message: 'Meal sessions',
        data: saved,
      }),
    ),
    http.put('*/api/v1/meal-sessions', async ({ request }) => {
      const fields = (await request.json()) as MealSessionFields[];
      sent.push(fields);
      saved = fields.map((each) => ({
        ...saved.find((session) => session.id === each.id)!,
        name: each.name,
        is_on: each.is_on,
        weight: String(each.weight),
      }));
      return HttpResponse.json({
        success: true,
        message: 'Meal sessions saved',
        data: saved,
      });
    }),
    http.post('*/api/v1/meal-sessions', async ({ request }) => {
      const fields = (await request.json()) as NewMealSessionFields;
      added.push(fields);
      saved = [
        ...saved,
        {
          id: SNACK_ID,
          name: fields.name,
          is_on: true,
          weight: String(fields.weight),
          closes_at: `${fields.closes_at}:00`,
        },
      ];
      return HttpResponse.json(
        { success: true, message: 'Meal session added', data: saved },
        { status: 201 },
      );
    }),
    http.delete('*/api/v1/meal-sessions/:id', ({ params }) => {
      removed.push(params['id'] as string);
      saved = saved.filter((session) => session.id !== params['id']);
      return HttpResponse.json({
        success: true,
        message: 'Meal session removed',
        data: saved,
      });
    }),
  ];
}

export type ChangeRequest = Schemas['ChangeRequestOut'];
export type ChangeRequestFields = Schemas['ChangeRequestIn'];
export type RequestDecided = Schemas['RequestDecidedOut'];

export const REQUEST_ID = '01a1fd00-0000-7000-8000-0000000003c1';

/** Maruf's pending ask today: lunch 1 → 2, unless given. */
export function changeRequest(
  fields: Partial<ChangeRequest> = {},
): ChangeRequest {
  return {
    id: REQUEST_ID,
    membership_id: MARUF_ID,
    name: 'Maruf',
    meal_session_id: LUNCH_ID,
    session_name: 'Lunch',
    served_on: '2026-11-21',
    own: '2.0',
    guests: '0.0',
    was_own: '1.0',
    was_guests: '0.0',
    status: 'pending',
    requested_at: '2026-11-21T12:30:00+06:00',
    ...fields,
  };
}

/** `GET /meal-change-requests` answers with `requests`. */
export function changeRequestsApi(requests: ChangeRequest[] = []) {
  return http.get('*/api/v1/meal-change-requests', () =>
    HttpResponse.json({
      success: true,
      message: 'Change requests',
      data: requests,
    }),
  );
}

/**
 * `POST /meal-change-requests` answers 201 with the request asked for.
 * Each body sent is added to `sent`.
 */
export function askChangeApi(sent: ChangeRequestFields[] = []) {
  return http.post('*/api/v1/meal-change-requests', async ({ request }) => {
    const fields = (await request.json()) as ChangeRequestFields;
    sent.push(fields);
    return HttpResponse.json(
      {
        success: true,
        message: 'Request sent',
        data: changeRequest({
          meal_session_id: fields.meal_session_id,
          served_on: fields.served_on,
          own: String(fields.own),
          guests: String(fields.guests),
        }),
      },
      { status: 201 },
    );
  });
}

/** `POST /meal-change-requests/{id}/approve` or `/decline` answers with `decided`. */
export function decideRequestApi(decided: RequestDecided) {
  return http.post('*/api/v1/meal-change-requests/:id/:decision', () =>
    HttpResponse.json({
      success: true,
      message:
        decided.request.status === 'approved'
          ? 'Request approved'
          : 'Request declined',
      data: decided,
    }),
  );
}

export type MealDefaults = Schemas['MealDefaultsOut'];
export type SessionDefault = Schemas['SessionDefaultOut'];
export type MyDefaultsFields = Schemas['MyDefaultsIn'];
export type MealDefaultFields = Schemas['MealDefaultIn'];

/** A session's defaults: none from the home or the member, unless given. */
export function sessionDefault(
  meal_session_id: string,
  name: string,
  fields: Partial<SessionDefault> = {},
): SessionDefault {
  return {
    meal_session_id,
    name,
    is_on: name !== 'Breakfast',
    home: '0',
    mine: null,
    ...fields,
  };
}

/** The defaults of a new home: none, and the member uses the home's. */
export function mealDefaults(fields: Partial<MealDefaults> = {}): MealDefaults {
  return {
    uses_home_default: true,
    sessions: [
      sessionDefault(BREAKFAST_ID, 'Breakfast'),
      sessionDefault(LUNCH_ID, 'Lunch'),
      sessionDefault(DINNER_ID, 'Dinner'),
    ],
    ...fields,
  };
}

/**
 * `GET /meal-defaults` answers with `defaults`. A save, `PUT
 * /meal-defaults/me` or `/home`, answers with `saved` (the API works the
 * defaults out; a test only says what it answers); each body sent is added
 * to `sent`.
 */
export function mealDefaultsApi(
  defaults: MealDefaults = mealDefaults(),
  saved: MealDefaults = defaults,
  sent: (MyDefaultsFields | MealDefaultFields[])[] = [],
) {
  const answer = (data: MealDefaults, message: string) =>
    HttpResponse.json({ success: true, message, data });
  return [
    http.get('*/api/v1/meal-defaults', () => answer(defaults, 'Meal defaults')),
    http.put('*/api/v1/meal-defaults/:whose', async ({ request }) => {
      sent.push((await request.json()) as MyDefaultsFields);
      return answer(saved, 'Default meals saved');
    }),
  ];
}

export type AwayDay = Schemas['AwayOut'];
export type AwayFields = Schemas['AwayIn'];
export type AwayChangeFields = Schemas['AwayChangeIn'];
export type AwayChanged = Schemas['AwayChangedOut'];

/** Maruf's away days, added by himself: approved, no note, unless given. */
export function awayDay(
  id: string,
  first_day: string,
  last_day: string,
  fields: Partial<AwayDay> = {},
): AwayDay {
  return {
    id,
    membership_id: MARUF_ID,
    first_day,
    last_day,
    note: null,
    status: 'approved',
    added_by: 'Maruf',
    ...fields,
  };
}

/** `GET /away-days` answers each of `lists` in turn (the last one again after). */
export function awayDaysApi(...lists: AwayDay[][]) {
  let answered = 0;
  return http.get('*/api/v1/away-days', () => {
    const list = lists[Math.min(answered, lists.length - 1)] ?? [];
    answered += 1;
    return HttpResponse.json({
      success: true,
      message: 'Away days',
      data: list,
    });
  });
}

/**
 * What a change of away days answers: the away days, and today's meals
 * after it (`today`, cut to what changed today, as a plan's), nothing
 * skipped and no grid change unless given.
 */
export function awayChanged(
  away: AwayDay,
  today: TodaysMeals | null,
  fields: Partial<AwayChanged> = {},
): AwayChanged {
  return {
    away,
    skipped: [],
    today: today
      ? todayChange(
          today,
          today.date,
          today.sessions.map((each) => each.id),
          [away.membership_id],
        )
      : null,
    month: null,
    away_until:
      away.status === 'approved' && today && away.first_day <= today.date
        ? away.last_day
        : null,
    my_planned_until: today?.my_planned_until ?? null,
    ...fields,
  };
}

/** `POST /away-days` answers 201 with `answer`; each body sent is added to `sent`. */
export function addAwayApi(answer: AwayChanged, sent: AwayFields[] = []) {
  return http.post('*/api/v1/away-days', async ({ request }) => {
    sent.push((await request.json()) as AwayFields);
    return HttpResponse.json(
      { success: true, message: 'Away days added', data: answer },
      { status: 201 },
    );
  });
}

/** `PATCH /away-days/:id` answers `answer`; each body sent is added to `sent`. */
export function changeAwayApi(
  answer: AwayChanged,
  sent: AwayChangeFields[] = [],
) {
  return http.patch('*/api/v1/away-days/:id', async ({ request }) => {
    sent.push((await request.json()) as AwayChangeFields);
    return HttpResponse.json({
      success: true,
      message: 'Away days changed',
      data: answer,
    });
  });
}

/** `POST /away-days/:id/cancel` answers `answer`; each id cancelled is added to `sent`. */
export function cancelAwayApi(answer: AwayChanged, sent: string[] = []) {
  return http.post('*/api/v1/away-days/:id/cancel', ({ params }) => {
    sent.push(String(params['id']));
    return HttpResponse.json({
      success: true,
      message: 'Away days cancelled',
      data: answer,
    });
  });
}

/** `GET /away-days/requests` answers each of `lists` in turn (the last one again after). */
export function awayRequestsApi(...lists: AwayDay[][]) {
  let answered = 0;
  return http.get('*/api/v1/away-days/requests', () => {
    const list = lists[Math.min(answered, lists.length - 1)] ?? [];
    answered += 1;
    return HttpResponse.json({
      success: true,
      message: 'Away requests',
      data: list,
    });
  });
}

/** `POST /away-days/:id/approve` answers `answer`; each id approved is added to `sent`. */
export function approveAwayApi(answer: AwayChanged, sent: string[] = []) {
  return http.post('*/api/v1/away-days/:id/approve', ({ params }) => {
    sent.push(String(params['id']));
    return HttpResponse.json({
      success: true,
      message: 'Away request approved',
      data: answer,
    });
  });
}

/** `POST /away-days/:id/decline` answers `answer`; each id declined is added to `sent`. */
export function declineAwayApi(answer: AwayDay, sent: string[] = []) {
  return http.post('*/api/v1/away-days/:id/decline', ({ params }) => {
    sent.push(String(params['id']));
    return HttpResponse.json({
      success: true,
      message: 'Away request declined',
      data: answer,
    });
  });
}

/** Any away days request refused with `status` and `message`. */
export function refuseAwayApi(status: number, message: string) {
  return http.all('*/api/v1/away-days*', ({ request }) =>
    request.method === 'GET'
      ? HttpResponse.json({ success: true, message: 'Away days', data: [] })
      : HttpResponse.json(
          { success: false, message, errors: [message] },
          { status },
        ),
  );
}
