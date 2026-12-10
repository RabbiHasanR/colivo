# Phase 3 — Meals and Cost per Meal: Tests

## Group 2 — Log my meals today

Backend acceptance: `backend/tests/meals/test_api.py::test_member_logs_todays_meals_and_sees_cook_for` ✅ (passed with B9)
Web acceptance: `web/tests/acceptance/todays-meals-test.ts` › member sets their lunch on Home and sees Cook for ✅ (passed with B2; it pressed + once and expected lunch 1, which B2's half steps make 0.5, so it presses twice, quickly, and still expects one save)

Earlier test code changed, because Home now reads today's meals:

- `web/tests/helpers/accounts.ts` `newHomeSetup` gains a one-person
  `/meals/today` answer, so the tests that start with it keep working.
- `web/tests/acceptance/first-log-in-test.ts` and `settings-nav-test.ts`
  start with `todaysMealsApi()`: they open Home with no default handler.
- `web/tests/acceptance/cache-test.ts` › each screen reads its data once:
  the reads now include `meals/today`, still once.

### B1 — Every home has Breakfast, Lunch and Dinner once; Lunch and Dinner on

- [x] T1.1 unit — `test_a_new_home_gets_breakfast_off_and_lunch_and_dinner_on` ✅ (sign-up, `meals/test_service.py`, as bills tests its starting bills)
- [x] T1.2 unit — `test_migration_gives_existing_homes_their_three_meal_sessions` ✅ (`meals/test_migration.py`)
- [x] T1.3 unit — `test_database_allows_each_meal_session_once_per_home` ✅ (`meals/test_models.py`)
- [ ] T1.4 unit — weights per session _(group 4: `meal_session_weight` comes with confirmation)_

### B2 — A member sets their own meals for today in half steps; saving again changes the same entry

- [x] T2.1 unit — `test_member_sets_their_own_meals_for_today` ✅
- [x] T2.2 unit — `test_saving_again_changes_the_same_entry` ✅
- [x] T2.3 unit — `test_database_allows_one_entry_per_member_date_and_session` ✅ (`meals/test_models.py`)
- [x] T2.4 integration — `PUT /api/v1/meal-entries` answers 200 with the entry, the member's total, Cook for and the day's total ✅ (`test_saving_meals_answers_with_the_entry_and_the_days_totals`)
- [x] T2.5 web unit — `stepped` moves in half steps and stays between 0 and the most ✅
- [x] T2.6 web integration — tapping + twice on My meals today's lunch saves once, with own 1 ✅
- [x] T2.7 web integration — a refused save shows the API's message and puts the old count back ✅

### B3 — A member sets guest meals apart from their own

- [x] T3.1 unit — `test_member_sets_guest_meals_apart_from_their_own` ✅ (passed at once: B2 stores both counts; checked it fails when guests are dropped)
- [ ] T3.2 web integration — guests in the cell popup _(group 3: Home has no guest stepper, as designed)_

### B4 — Own outside 0, 0.5, 1 or guests below 0 or off half steps → 422

- [x] T4.1 integration — `PUT /api/v1/meal-entries` answers 422 for own 0.3 or 1.5, guests −1 or 0.3 ✅ (`test_saving_meals_answers_422_for_counts_off_their_steps`)
- [x] T4.2 unit — `test_database_refuses_own_and_guests_off_their_steps` ✅ (`meals/test_models.py`)
- [ ] T4.3 web — a 422 message _(the steppers can't make a bad value)_

### B5 — A member can't change a day that has ended in the home's time zone; up to the end of next month is open

- [x] T5.1 unit — `test_member_cant_change_a_day_that_has_ended` ✅ _(group 8: replaced by T36.3)_
- [x] T5.2 unit — `test_the_day_ends_at_midnight_in_the_homes_time_zone` ✅ (passed at once after T5.1; checked it fails on the UTC date) _(group 8: replaced by T36.2)_
- [x] T5.3 unit — `test_member_sets_meals_up_to_the_end_of_next_month_and_no_later` ✅
- [ ] T5.4 web — the message _(T2.7 shows any refusal's message)_

### B6 — A member changing another member's meals → 403

- [x] T6.1 integration — `PUT /api/v1/meal-entries` answers 403 when a member changes someone else's meals ✅ (`test_saving_another_members_meals_answers_403_for_a_member`)

### B7 — Meals only on a day the member lives in the home

- [x] T7.1 unit — `test_meals_only_on_a_day_the_member_lives_in_the_home` ✅ (before they joined, from their stay's end, an owner with no stay)
- [x] T7.2 unit — `test_todays_meals_has_no_row_of_mine_when_i_dont_live_here` ✅ (passed at once: B9 wrote the rule; checked it fails without it)
- [x] T7.3 web acceptance — Home has no My meals today for an owner who doesn't live there ✅ (passed at once: B2's card shows only my own row; checked it fails when the card shows the first member's)

### B8 — A session that is off takes no meals

- [x] T8.1 unit — `test_a_session_that_is_off_takes_no_meals` ✅

### B9 — Home shows Today's meals with Cook for; one person keeps "Only you so far…"

- [x] T9.1 unit — `test_todays_meals_lists_who_lives_here_today_with_their_totals_and_cook_for` ✅ (A to Z, sessions that are on, own + guests without weights; someone who left isn't listed)
- [x] T9.2 integration — `GET /api/v1/meals/today` answers 200 with today in the home's time zone ✅ (`test_todays_meals_answer_200_with_today_in_the_homes_time_zone`)
- [x] T9.3 web unit — `mealText` writes "1", "0.5" and "1+1" ✅
- [x] T9.4 web integration — Today's meals shows each member's meals, their totals and Cook for per session ✅
- [x] T9.6 web acceptance — after switching home, Home shows the second home's meals, never the first's ✅ (added while building: Home is the first landing page to show cached records; switching from another page showed the last home's meals, then crashed when the cache was emptied)
- [ ] T9.5 web acceptance — one person keeps the empty state _(already covered by `home-test.ts` › owner opens Members from the empty "Today's meals", using the one-person helper answer)_

### B10 — Every change to a meal entry is kept in history

- [x] T10.1 unit — `test_every_meal_entry_change_is_kept_in_history` ✅ (create, then update with old and new counts)

### B11 — Another home's member or session → 404, revealing nothing

- [x] T11.1 integration — `PUT /api/v1/meal-entries` answers 404 for another home's session ✅ (`test_saving_meals_answers_404_for_another_homes_session`; passed at once: B8 looks sessions up in the home only, checked it fails without that). Another home's **member** answers 403 here, as every other member's meals do, revealing nothing; its 404 is tested in group 3, when the owner and managers change others' meals

## Group 3 — Meal grid

Backend acceptance: `backend/tests/meals/test_api.py::test_manager_changes_a_members_meals_on_the_grid` ✅ (passed with B16)
Web acceptance: `web/tests/acceptance/meal-grid-test.ts` › manager changes a member's past meals from the grid ✅ (passed with B15)

### B12 — The meal grid: a row per date, a column per member and session, "own+guests", day totals and a Month row, without weights

- [x] T12.1 unit — `test_meal_month_has_each_members_meals_with_day_and_column_totals` ✅
- [x] T12.2 integration — `GET /api/v1/meals?month=…` answers 200 with the month; with no month, this month ✅ (`test_meal_grid_answers_200_with_the_month`)
- [x] T12.3 unit — `test_saving_meals_answers_with_the_columns_and_months_totals` (`column_total`, `month_total`) ✅
- [x] T12.7 unit — `test_saving_meals_answers_the_grids_day_total_with_a_session_now_off` ✅ (added while building: the answer's `cook_for_total` leaves out sessions that are off, the grid's day total doesn't)
- [x] T12.4 web integration — the grid shows a row per date ("6 Dec · today"), a column per member and session ("Maruf L"), cells "1+1", day totals and the Month row ✅
- [x] T12.5 web unit — `MealsService.saveMeals` from the grid also updates Home's today's meals when the date is today ✅
- [x] T12.6 web acceptance — after changing my lunch on Home, the grid shows it ✅ (built from the save's answer, with nothing read again, by the cache rule; the sketch had the grid's month read again)
- [x] T12.8 web unit — the records handler names a one-object answer by the field the request gives (`month`), so each month is its own record ✅ (added while building: every month would otherwise be one record, `meal-month`)
- Changed: `layout/app-shell-test.gts` › lists Home and Meals, then the six Home settings pages: the main nav now has Meals after Home, for every role, as in `WebMeals.html`.

### B13 — The grid has who lived in the home that month, and the sessions on or with meals that month

- [x] T13.1 unit — `test_meal_month_has_who_lived_in_the_home_that_month` (joined mid-month in; left before the month out) ✅ (passed at once: built with T12.1; checked it fails when stays aren't de-duplicated, or when a stay that ended before the month counts)
- [x] T13.2 unit — `test_meal_month_has_sessions_on_or_with_meals_that_month` (Breakfast off with no meals out; a session off with meals in, `is_on` false) ✅ (passed at once: built with T12.1; checked it fails when only sessions that are on count)
- [x] T13.4 unit — `test_grid_members_have_the_days_they_lived_in_the_home` ✅ (added while building: `open_days` depends on who asks, so the web couldn't tell a day not lived from a day not theirs)
- [x] T13.3 web integration — a day a member didn't live in the home shows "—" and doesn't open ✅

### B14 — The month choice runs from the home's first month to next month; any other month → 400

- [x] T14.1 unit — `test_months_offered_run_from_the_first_month_to_next_month` ✅
- [x] T14.2 integration — `GET /api/v1/meals` answers 400 for the month after next, a month before the first, or a date that isn't a 1st ✅ (`test_meal_grid_answers_400_for_a_month_not_offered`)
- [x] T14.3 integration — `GET /api/v1/meals` answers 422 for a month that isn't a date ✅ (`test_meal_grid_answers_422_for_a_month_that_isnt_a_date`; passed at once: FastAPI checks the date; checked it fails with the month taken as text)
- [x] T14.4 web acceptance — choosing December on the grid shows December's meals ✅

### B15 — A cell opens a popup with Own and Guests steppers and Save; a member's own cells open from today on, other cells don't open for a member

- [x] T15.1 unit — `test_a_members_open_days_are_their_own_from_today` ✅
- [x] T15.2 web integration — only cells on an open day of a session that is on open the popup ✅
- [x] T15.3 web integration — the popup's + Own and + Guests, then Save, send one save with both, and the popup closes ✅
- [x] T15.4 web integration — Save is disabled until a count changes ✅ _(group 7: + then − back to 1, as + at 1 now goes to 1.5)_
- [x] T15.5 web integration — a refused save shows the API's message in the popup, which stays open ✅
- [ ] T15.6 web unit — guests step with no most _(T2.5 covers `stepped` with no most)_

### B16 — The owner or a manager changes any member's meals from the home's first month to the end of next month, days that have ended included

- [x] T16.1 unit — `test_manager_changes_a_members_meals_on_a_day_that_has_ended` ✅
- [x] T16.2 unit — `test_owner_cant_set_meals_before_the_homes_first_month` ✅
- [x] T16.3 unit — `test_an_owners_open_days_are_every_members_days_from_the_first_month` ✅
- [ ] T16.4 integration — a manager's save of another member's meals answers 200 _(the backend acceptance does exactly this)_

### B11 — Another home's member → 404 (moved here from group 2)

- [x] T11.2 integration — `PUT /api/v1/meal-entries` answers 404 when a manager sends another home's member ✅ (`test_saving_meals_answers_404_for_another_homes_member`; passed at once: the member is looked up in the home only; checked it answers 400 naming Karim without that)

## Group 4 — Home guests, confirmation and billable meals

Backend acceptance: `backend/tests/meals/test_api.py::test_manager_confirms_a_session_and_its_meals_count`
(a manager sets 1 home guest at dinner and confirms dinner today; the month's
grid then shows dinner confirmed by them, Maruf's dinner billable, and the
home's billable meals without the home guest)
Web acceptance: `web/tests/acceptance/confirm-meals-test.ts` › manager adds a home guest and confirms dinner on Meals
(only the two saves are sent, nothing read again; the grid shows the home
guest, "✓ Dinner", and By member's billable meals; the plan's "members can't
change it" is T21.4 and T21.5)

### B1 — Weights: breakfast half a meal, lunch and dinner 1, from the home's first month

- [x] T1.4 unit — `test_a_new_home_gets_weights_from_its_first_month` (sign-up) ✅
- [x] T1.5 unit — `test_migration_gives_existing_homes_their_weights_from_their_first_month` (`meals/test_migration.py`) ✅
- [x] T1.6 unit — `test_database_refuses_a_weight_other_than_half_or_one_meal` (`meals/test_models.py`) ✅ _(group 6: replaced by T33.3)_
- [x] T1.7 unit — `test_database_refuses_a_weight_that_starts_after_the_1st` ✅
- [x] T1.8 unit — `test_database_allows_one_weight_per_session_and_month` ✅ (passed at once: the agreed schema has the rule; checked all three fail with the rules taken out of the migration)

### B17 — The owner or a manager sets home guests; they show in the grid and Today's meals and count in Cook for

- [x] T17.1 unit — `test_manager_sets_home_guests_and_they_count_in_cook_for` (the answer: home guests, Cook for, Cook for total, the month's home guests) ✅
- [x] T17.2 unit — `test_home_guest_changes_are_kept_in_history` (set, then changed: one row, two `change_log` rows) ✅
- [x] T17.3 unit — `test_home_guests_refused_outside_the_meal_days_or_in_a_session_that_is_off` (parametrised: before the first month, after next month, session off) ✅
- [x] T17.4 unit — `test_todays_meals_count_home_guests_in_cook_for` (per session, Cook for, `home_guests_total`) ✅
- [x] T17.5 unit — `test_saving_meals_answers_cook_for_with_home_guests` ✅
- [x] T17.6 unit — `test_meal_month_has_each_days_home_guests_and_the_months_total` ✅
- [x] T17.7 unit — `test_database_allows_one_session_day_per_date` ✅ (passed at once: the agreed schema has the rule; checked it fails without the unique constraint)
- [x] T17.8 integration — `PUT /api/v1/meal-days` answers 200 for a manager ✅ (`test_setting_home_guests_answers_200_for_a_manager`)
- [x] T17.9 integration — `PUT /api/v1/meal-days` answers 404 for another home's session ✅ (`test_setting_home_guests_answers_404_for_another_homes_session`; passed at once: sessions are looked up in the editor's home; checked it fails with a lookup by id only)
- [x] T17.10 web integration — the grid's Home guests column shows "0 · 1" per session and the month's total ✅
- [x] T17.11 web integration — the home guests popup has a stepper per session; Save sends one save per session changed and closes ✅
- [x] T17.12 web integration — Today's meals on Home shows the Home guests row ✅
- [x] T17.13 web unit — `MealsService.saveHomeGuests` updates Home's Cook for from its answer when the date is today ✅
- [x] T17.14 unit — `test_saving_home_guests_answers_the_days_home_guests` ✅ (added while building T17.13: Home's Home guests total is the day's, and the answer had only the month's)
- [x] T17.15 web integration — the Today card's + Add a home guest (owner and managers) opens today's home guests popup, which saves them ✅ (added while building B22: the design has the button, and no test made it work)

### B18 — Home guests are whole numbers, 0 or more (422)

- [x] T18.1 integration — `PUT /api/v1/meal-days` answers 422 for 1.5 and −1 (parametrised) ✅ (`test_setting_home_guests_answers_422_for_other_than_whole_guests`; passed at once: `MealDayIn` takes a whole number ≥ 0; checked it fails with a float field)
- [x] T18.2 unit — `test_database_refuses_negative_home_guests` ✅ (passed at once: the agreed schema has the check; checked it fails without it)
- [x] T18.3 web unit — home guests step in whole numbers, never below 0 ✅ (`steppedGuests`)

### B19 — The owner or a manager confirms a session of a date, or every waiting session of today; "Confirmed by Rabbi · 2:10 pm" / "Waiting · not counted yet"

- [x] T19.1 unit — `test_manager_confirms_a_session_and_it_records_who_and_when` (name; time with the home's offset; logged) ✅ (the history keeps `{"confirmed_at": …}`, as home guests keep `{"home_guests": …}`)
- [x] T19.2 unit — `test_confirming_several_sessions_of_a_day_at_once` ✅ (passed at once: built with T19.1; checked it fails confirming only the first session)
- [x] T19.3 unit — `test_todays_meals_show_each_sessions_confirmation` ✅
- [x] T19.4 unit — `test_meal_month_has_each_days_confirmation` ✅ (passed at once: the grid's days come from `session_day_out`, built with T19.1; checked it fails without the confirmers' names)
- [x] T19.5 unit — `test_database_keeps_who_and_when_confirmed_together` ✅ (passed at once: the agreed schema has the check; checked both cases fail without it)
- [x] T19.6 integration — `POST /api/v1/meal-days/confirm` answers 200; 422 with no sessions ✅ (`test_confirming_answers_200_or_422_with_no_sessions`)
- [x] T19.7 web unit — `timeOfDay` writes "2:10 pm" from the time the API sends ✅
- [x] T19.8 web integration — the Today card shows "Confirmed by Rabbi · 2:10 pm · locked for members", or "Waiting · not counted yet" with Confirm dinner, which sends the confirmation ✅
- [x] T19.9 web integration — Confirm today's meals confirms every waiting session of today in one request, and is hidden when none is waiting ✅ (the hidden case passed at once against the empty component; mutation: always shown fails it)
- [x] T19.10 web integration — the Confirmed column shows "✓ Lunch · Dinner waiting", nothing on later days, and a "Confirm lunch" button on today or an earlier day that is waiting ✅
- [x] T19.11 web integration — Today's meals on Home shows "Lunch confirmed by Rabbi · Dinner waiting" and "Confirm dinner ›" to Meals ✅
- [x] T19.12 web unit — `confirmMeals` updates Home's today from its answer, only when the date is today ✅ (selected while building: the web acceptance shows the grid's change, not Home's)

### B20 — Not before its date (400); never undone; confirming again keeps the first

- [x] T20.1 unit — `test_a_session_cant_be_confirmed_before_its_date` ✅
- [x] T20.2 unit — `test_confirming_again_keeps_the_first_confirmation` (another manager, later: first name and time kept, nothing logged) ✅
- [ ] T20.3 integration — 400 from the endpoint _(the router passes the service's 400 on, as every endpoint does; T19.6 covers the endpoint)_

### B21 — A member can't change meals in a confirmed session (400); the owner or a manager still can, and it counts at once

- [x] T21.1 unit — `test_member_cant_change_meals_in_a_confirmed_session` (the message names the session and who confirmed it) ✅ (the message uses the first name, as the design: "confirmed by Rabbi")
- [x] T21.2 unit — `test_manager_changes_meals_in_a_confirmed_session_and_billable_follows` (the answer's `billable` and `billable_meals`; logged) ✅
- [x] T21.3 unit — `test_confirmed_sessions_are_locked_for_members_only` (today's and the grid's `locked`: member true, manager false) ✅
- [x] T21.4 web integration — My meals today shows "Lunch · confirmed, locked", its stepper disabled, and the sentence ✅
- [x] T21.5 web integration — a locked cell in the grid doesn't open ✅

### B22 — A member can't set home guests or confirm (403), and sees no Confirm buttons or home-guest popup

- [x] T22.1 integration — `PUT /api/v1/meal-days` answers 403 for a member ✅ (`test_member_cant_set_home_guests_or_confirm[home guests]`)
- [x] T22.2 integration — `POST /api/v1/meal-days/confirm` answers 403 for a member ✅ (`test_member_cant_set_home_guests_or_confirm[confirm]`)
- [x] T22.3 integration — `POST /api/v1/meal-days/confirm` answers 404 for another home's session ✅ `test_confirming_answers_404_for_another_homes_session` (passed at once, `get_meal_session` scopes it; mutation: without the home filter it answers 200)
- [x] T22.4 web integration — on Meals a member sees no Confirm buttons, no Confirm today's meals, no + Add a home guest, and Home guests cells don't open ✅ (renders the Meals page as a member; passed at once, the controls were built for staff only; mutation: showing them to everyone fails it)
- [x] T22.5 web integration — on Home a member sees no "Confirm dinner ›" ✅ (renders Home as a member; passed at once; mutation: the link for everyone fails it)

### B23 — Billable meals: confirmed sessions only, own + guests × weight, home guests left out; By member shows them

- [x] T23.1 unit — `test_billable_meals_count_confirmed_sessions_by_weight_without_home_guests` ✅ (passed at once, built for T21.2; mutations: counting sessions not confirmed, or leaving the weight out, fail it)
- [x] T23.2 unit — `test_a_months_weight_is_the_latest_that_has_started` ✅ (passed at once, built for T21.2; mutations: ignoring the start, taking the first row, or any session's row, fail it)
- [x] T23.3 unit — `test_meal_month_has_each_members_billable_meals_and_the_homes` ✅
- [x] T23.4 unit — `test_confirming_answers_the_months_billable_meals` ✅
- [x] T23.5 web integration — By member shows each member's billable meals and All ✅

### B24 — Cost per meal = groceries ÷ billable meals, 0 with none; October 2026 to the paisa

- [x] T24.1 unit — `test_cost_per_meal_matches_october_2026_to_the_paisa` (Rabbi 28, Hijam 33, Maruf 46 confirmed at weight 1; ৳10,430 → 97.4766…; ৳2,729.35, ৳3,216.73, ৳4,483.93) ✅
- [x] T24.2 unit — `test_cost_per_meal_is_0_with_no_billable_meals` (home guests only) ✅

### B25 — Until groceries (Phase 4): "—" and "Shows after the first groceries", with the billable meals

- [x] T25.1 unit — `test_meal_month_has_no_cost_per_meal_until_groceries` ✅
- [x] T25.2 web integration — the Live cost per meal card shows "—", "Shows after the first groceries" and "107 billable meals" ✅

## Group 5 — Meal sessions on Home rules

Backend acceptance: `backend/tests/meals/test_api.py::test_owner_turns_breakfast_on_at_half_a_meal`
(the owner turns breakfast on at half a meal; `GET /meal-sessions` then
lists Breakfast on at 0.5, and today's meals have a Breakfast session)
Web acceptance: `web/tests/acceptance/meal-sessions-test.ts` › owner turns breakfast on and it appears on the grid
(on Home rules one save is sent; opening Meals reads the grid and today's
meals again, as they are stale, and the grid shows the Breakfast columns)
End-to-end: `web/e2e/meals.spec.ts` › the phase journey (the owner turns
breakfast on, a member logs meals and a guest, a manager adds a home guest
and confirms today, the member can't change the confirmed session, the
grid's billable meals match)

### B26 — The owner turns sessions on or off; from today one that is off leaves Today's meals, takes no meals or confirmations, keeps its past meals

- [x] T26.1 unit — `test_owner_turns_a_session_off_and_it_leaves_todays_meals` ✅ (dinner off: today's meals list lunch only)
- [x] T26.2 unit — `test_a_session_that_is_off_cant_be_confirmed` ✅ (400 "Dinner is off in this home.", today and an earlier day)
- [ ] T26.3 unit — a session that is off takes no meals _(T8.1 covers it)_
- [ ] T26.4 unit — the grid keeps a session that is off while it has meals that month _(T13.2 covers it)_
- [x] T26.5 integration — `GET /api/v1/meal-sessions` answers 200 to a member with Breakfast, Lunch, Dinner in order, each on or off, with its weight this month ✅ (`test_meal_sessions_answer_200_to_a_member`)
- [x] T26.6 web integration — the owner's Meal sessions card: pressing Breakfast, then Save sessions, sends one save with all three; Save is off until something changes ✅
- [x] T26.7 web unit — `MealsService.saveSessions` updates the cached sessions from its answer, and today's meals and the grid are read again when next shown ✅
- [x] T26.8 web integration — the Meals note names the sessions on and off ("Sessions: Lunch, Dinner (Breakfast off)") and links to Home rules ✅

### B27 — At least one session stays on (400)

- [x] T27.1 unit — `test_at_least_one_meal_session_stays_on` ✅ ("Keep at least one meal session on."; nothing saved)
- [ ] T27.2 integration — 400 from the endpoint _(the router passes the service's 400 on, as every endpoint does)_
- [x] T27.3 web integration — a refused save shows the API's message on the card ✅

### B28 — Breakfast counts as half a meal or 1; a change applies to the whole month it is made in

- [x] T28.1 unit — `test_a_weight_change_applies_to_this_month_and_earlier_months_keep_theirs` ✅ (in December breakfast → 1: December's billable breakfast counts 1, November's still 0.5)
- [x] T28.2 unit — `test_changing_a_weight_again_in_the_month_updates_its_row` ✅ (one December row, not two)
- [x] T28.3 web integration — choosing "1 meal" under Breakfast counts as sends breakfast's weight 1 ✅ _(group 6: replaced by T33.4)_

### B29 — A weight other than half a meal or 1 is refused (422)

- [x] T29.1 integration — `PUT /api/v1/meal-sessions` answers 422 for weight 0.3 or 2, a session missing, or one sent twice (parametrised) ✅ (`test_saving_meal_sessions_answers_422_for_a_wrong_weight_or_set`) _(group 6: its weight cases replaced by T33.2)_

### B30 — Only the owner changes meal sessions (403); managers and members see text

- [x] T30.1 integration — `PUT /api/v1/meal-sessions` answers 403 for a manager and for a member (parametrised) ✅ (`test_only_the_owner_saves_meal_sessions`; passed at once, `OwnerDep` guards it; mutation: any member's role answers 200) _(group 6: managers may save; replaced by T32.2)_
- [x] T30.2 web integration — a manager or member sees "On: Lunch, Dinner · Off: Breakfast" and "Breakfast counts as half a meal", with no toggles or Save ✅ _(group 6: replaced by T32.4)_
- [ ] T30.3 integration — another home's sessions → 404 _(the request has no ids: sessions are found by kind in the owner's own home, so another home's can't be named)_

### B31 — Every change to the meal sessions is kept in history

- [x] T31.1 unit — `test_meal_session_changes_are_kept_in_history` ✅ (a row per changed session with old and new `is_on` and `weight`; an unchanged session logs nothing)

## Group 6 — Sessions by the owner or a manager, with closing times

Backend acceptance: `backend/tests/meals/test_api.py::test_manager_sets_lunch_to_close_at_noon_thirty`
(Hijam, a manager, saves lunch closing at 12:30; `GET /meal-sessions` and
today's meals then answer lunch `closes_at` 12:30)
Web acceptance: `web/tests/acceptance/meal-sessions-test.ts` › manager changes a closing time and a weight
(on Home rules one save is sent; Home's My meals today then shows
"Lunch · closes 12:30 pm")

Changed existing tests (agreed with the sketch): T26.5 (answer gains
`closes_at`, weights "0.50"), T29.1 → T33.2, T30.1 → T32.2, T31.1 (history
gains `closes_at`, weights "0.50"), T26.6 (body gains `closes_at`),
T28.3 → T33.4, T30.2 → T32.4.

### B32 — The owner or a manager manages meal sessions; a member sees text and is refused (403)

- [ ] T32.1 integration — `PUT /api/v1/meal-sessions` answers 200 for a manager _(the backend acceptance test is a manager's save)_
- [x] T32.2 integration — `PUT /api/v1/meal-sessions` answers 403 for a member, and nothing changes ✅ (`test_a_member_cant_save_meal_sessions`: T30.1 without its manager case; the red was the acceptance test, 403 for Hijam)
- [ ] T32.3 web integration — Home rules shows the controls to a manager _(the web acceptance test is a manager's change)_
- [x] T32.4 web integration — a member sees a line per session ("Lunch · on · counts as 1 meal · closes 12:00 pm"), no toggles and no Save ✅ (`a member sees a line per session, with no controls`, replacing T30.2)

### B33 — A weight is any number above 0 up to 10; a change covers the month

- [x] T33.1 unit — `test_breakfast_can_count_as_three_quarters_of_a_meal` ✅ (saved 0.75 is listed as 0.75, not rounded)
- [x] T33.2 integration — `PUT /api/v1/meal-sessions` answers 422 for weight 0, −1 or 10.5, a session missing, or one sent twice ✅ (`test_saving_meal_sessions_answers_422_for_a_wrong_weight_or_set`, replacing T29.1's cases)
- [x] T33.3 unit — `test_the_database_refuses_a_weight_of_0_or_above_10` ✅ (`meals/test_models.py`, replacing T1.6; 0, −1 and 10.01 inserted directly; passed at once, as the old CHECK also refused these)
- [x] T33.4 web integration — typing 0.75 in Breakfast's "counts as", then Save sessions, sends breakfast's weight 0.75 ✅ (`typing 0.75 in Breakfast counts as sends its weight 0.75`, replacing T28.3)
- [ ] T33.5 web integration — the card shows the 422 messages _(the input's min and max keep it in range; the one 422 test per endpoint is T33.2)_

### B34 — Every session has a closing time; homes start at 7:00 am, 12:00 pm, 6:00 pm; shown on Home

- [x] T34.1 unit — `test_a_new_home_gets_closing_times` ✅ (Breakfast 07:00, Lunch 12:00, Dinner 18:00)
- [x] T34.2 unit — `test_migration_gives_existing_homes_closing_times` ✅ (`meals/test_migration.py`; a home made before the migration gets the three times; passed at once, as the migration that T34.1 needed already filled them; with the fill removed it fails, NotNullViolation)
- [x] T34.3 unit — `test_a_closing_time_change_shows_in_todays_meals` ✅ (lunch saved at 12:30; today's meals send lunch `closes_at` 12:30)
- [ ] T34.4 unit — a closing time change is kept in history _(T31.1 now includes `closes_at`)_
- [x] T34.5 web unit — `timeOfDay` reads a plain time: "12:30:00" is "12:30 pm", "07:00:00" is "7:00 am" ✅
- [x] T34.6 web integration — My meals today labels each session with its closing time ("Lunch · closes 12:00 pm") ✅ (a locked session keeps "· confirmed, locked")
- [x] T34.7 web integration — Today's meals shows "closes 12:00 pm" under each session's heading ✅
- [x] T34.8 web integration — changing Lunch's "closes at" to 12:30 and saving sends lunch `closes_at` "12:30" ✅

## Group 7 — Own meals in any number

Backend acceptance: `backend/tests/meals/test_api.py::test_member_logs_two_own_lunches`
(Maruf saves own 2 at lunch today; the answer and today's meals give his
lunch own 2, and lunch's Cook for counts both)
Web acceptance: `web/tests/acceptance/todays-meals-test.ts` › member logs two own lunches
(on Home, + four times on lunch sends one save with own 2; Today's meals
shows his lunch 2 from its answer)

Changed existing tests (agreed with the sketch): T4.1 and T4.2 (their
"own over 1" case, 1.5, is now valid; it becomes "own over 10", 10.5).

### B35 — Own meals are 0 or more in half steps, up to 10; guests stay separate; anything else is 422

- [x] T35.1 unit — `test_member_logs_two_and_a_half_own_dinners` ✅ (own 2.5 and 1 guest: his total and Cook for count 3.5)
- [x] T35.2 integration — `PUT /api/v1/meal-entries` answers 422 for own 10.5, 2.3 or −0.5 ✅ (`test_saving_meals_answers_422_for_counts_off_their_steps`, its own cases changed; passed once T35.1's schema change was in)
- [x] T35.3 unit — `test_the_database_refuses_own_meals_above_10_or_off_half_steps` ✅ (`meals/test_models.py`; 10.5 and 2.3 inserted directly; T4.2's own cases moved here; passed at once, the CHECK came with T35.1's migration)
- [ ] T35.4 unit — the migration keeps existing own meals _(widening the type keeps every value; `alembic` up/down is in the automated checks)_
- [ ] T35.5 web unit — `stepped` goes past 1 with most 10 _(T2.5 already covers `stepped` with any most)_
- [x] T35.6 web integration — My meals today: + three times on lunch from 1 saves own 2.5 ✅
- [x] T35.7 web integration — the grid's cell popup: + on Own from 1 shows 1.5, and Save sends own 1.5 ✅
- [x] T35.8 web integration — My meals today: + on a lunch of 10 stays 10 and sends no save ✅ (red at first: a press that changed nothing was still saved; now no save unless the count changed)

## Group 8 — Confirming a range, undo, and the lock at closing time

Backend acceptance: `backend/tests/meals/test_api.py::test_manager_confirms_a_week_and_undoes_tonights_dinner`
(at 10:00 am on 21 Nov Hijam confirms 15–21 Nov: every lunch and dinner;
then undoes tonight's dinner; today's meals then give lunch confirmed by
Hijam and dinner waiting)
Web acceptance: `web/tests/acceptance/confirm-meals-test.ts` › manager confirms a range and undoes dinner
(on Meals, Confirm… → From – to, 15–21 Nov → Confirm sends one confirm;
the grid shows those days confirmed; Undo on dinner in the Today card
sends one undo, and dinner reads "Waiting · not counted yet")

Changed existing tests (agreed with the sketch): the meals tests' clock
moves to 10:00 am Dhaka (`tests/meals/conftest.py`), so asserted times
read 10:00; T5.1 → T36.3; T5.2 → T36.2; T19.6 gains the range's 422
cases; T19.12 calls the new `confirmMeals(fields)`; `web/e2e/meals.spec.ts`
also sets Breakfast and Lunch to close at 11:59 pm. While building: T21.4's sentence now ends "You can change dinner until it
closes or is confirmed." (the sketch's words for B36).

### B36 — A member changes their meals until the session closes or is confirmed, whichever is first

- [x] T36.1 unit — `test_member_cant_change_lunch_once_it_closes` ✅ (at 12:00 exactly: 400 "Lunch closed at 12:00 pm. Ask the owner or a manager to change it.")
- [x] T36.2 unit — `test_closing_time_is_in_the_homes_time_zone` ✅ (12:30 in Dhaka is 06:30 UTC: lunch is closed; replaces T5.2; passed at once after T36.1; checked it fails with the closing time read in UTC)
- [x] T36.3 unit — `test_member_cant_change_a_past_day` ✅ (yesterday's dinner: "Dinner closed at 6:00 pm. …"; replaces T5.1; passed at once after T36.1: a past date is a closed session)
- [ ] T36.4 unit — the owner and managers change meals after closing _(their path skips the lock, as on past days: B16's tests)_
- [x] T36.5 unit — `test_todays_meals_lock_a_closed_session_for_members_only` ✅ (at 12:30: Maruf's lunch locked, dinner not; Hijam's none)
- [x] T36.6 web integration — My meals today: a closed session reads "Lunch · closed, locked", its − and + are off, and the sentence reads "Lunch closed at 12:00 pm. Ask the owner or a manager to change it. You can change dinner until it closes or is confirmed. …" ✅
- [ ] T36.7 web integration — the grid popup shows the closed message _(T15's refused-save test shows any API message)_

### B37 — The owner or a manager confirms one date, a range or a month in one go, up to today

- [x] T37.1 unit — `test_manager_confirms_every_session_on_for_a_range` ✅ (15–17 Nov: lunch and dinner of each date, by Hijam; breakfast, off, not)
- [x] T37.2 unit — `test_confirming_a_range_keeps_earlier_confirmations` ✅ (16 Nov lunch confirmed by Rabbi stays Rabbi's; passed at once after T37.1, checked by removing the skip)
- [x] T37.3 unit — `test_a_range_past_today_is_refused` ✅ (until 22 Nov: 400 "Lunch on 22 Nov can't be confirmed yet.", nothing confirmed; passed at once after T37.1, checked by testing only the first date)
- [x] T37.4 integration — `POST /api/v1/meal-days/confirm` answers 422 when `until` is before `served_on` or in another month (cases added to T19.6) ✅ (passed at once after T37.1, checked by switching the validator off)
- [x] T37.5 web integration — Confirm… → From – to, 15–17 Nov, Confirm sends one confirm `{served_on: 2026-11-15, until: 2026-11-17}` and closes ✅
- [x] T37.6 web integration — Confirm… → The whole month sends the grid month's 1st to today ✅ (a past month: to its last day, a second case)
- [x] T37.7 web integration — Confirm… → One date sends that date only ✅ (passed at once after T37.5, checked by sending today instead)
- [ ] T37.8 web integration — members don't see Confirm… _(it sits in the same staff-only block as Confirm today's meals)_
- [ ] T37.9 web unit — the answer updates the grid and today _(T19.12, with the new call)_

### B38 — Undo before the session closes; after that the confirmation stays

- [x] T38.1 unit — `test_manager_undoes_lunch_before_it_closes` ✅ (back to waiting, out of billable meals, logged)
- [x] T38.2 unit — `test_undo_is_refused_once_the_session_closes` ✅ (at 12:00: 400 "Lunch closed at 12:00 pm, so its confirmation stays.", still confirmed)
- [x] T38.3 unit — `test_a_member_changes_an_undone_session_again` ✅ (passed at once after T38.1, checked by making undo leave the day confirmed)
- [x] T38.4 unit — `test_todays_meals_offer_undo_only_before_closing` ✅ (`can_undo` for Hijam at 10:00, not at 12:00, never for Maruf)
- [x] T38.5 integration — `POST /api/v1/meal-days/undo-confirm` answers 200 with the waiting day and the month's billable meals ✅ (`test_undoing_answers_200_with_the_waiting_day_and_billable_meals`)
- [x] T38.6 integration — … answers 404 for another home's session ✅ (`test_undoing_answers_404_for_another_homes_session`; checked by looking the session up in any home)
- [x] T38.7 integration — … answers 422 without a date ✅ (`test_undoing_answers_422_without_a_date`)
- [x] T38.8 web integration — the Today card shows Undo on a confirmed session that can be undone; pressing it sends one undo and shows "Waiting · not counted yet" ✅
- [x] T38.9 web integration — no Undo when `can_undo` is false ✅ (passed at once after T38.8, checked by showing Undo on any confirmed session)

### B39 — A member can't undo (403) and sees no Undo

- [x] T39.1 integration — `POST /api/v1/meal-days/undo-confirm` answers 403 for a member, and the session stays confirmed ✅ (`test_member_cant_undo_a_confirmation`)
- [ ] T39.2 web integration — a member sees no Undo _(the API sends `can_undo` false to members: T38.4; the web hides it: T38.9)_

## Group 9 — Change requests and "✓ I'm eating"

Backend acceptance: `backend/tests/meals/test_api.py::test_member_asks_to_change_a_locked_lunch_and_a_manager_approves`
(at 12:30 pm on 21 Nov Maruf's lunch (1) is closed; Maruf asks for 2 and
1 guest → 201 pending; Hijam's list has it; Hijam approves → 200; today's
meals then give Maruf lunch 2 + 1 guest and, for Maruf, `my_request`
approved)
Web acceptance: `web/tests/acceptance/meal-requests-test.ts` › member asks to change a locked lunch, and › manager approves a change request (split in two while building: the logged-in person comes from one mocked `/me`, so one test can't be both)
(as Maruf on Home, lunch locked: Ask to change → Own 2 → Send sends one
request and lunch reads "Asked · waiting"; as Hijam on Meals the Change
requests card lists it; Approve sends one approve, the row goes and the
grid cell reads 2)

Changed existing tests (agreed with the sketch): answers gain fields
(`sure` on meal counts and saved entries, `my_request` on today's
sessions), so tests that check exact keys and the web fixtures
(`todaySession`, `mealIn` data) gain them; the shared `newHomeSetup` handler also answers no open change requests, which Meals now reads for the owner and managers. While building (user's choice, 7 Dec): a meal entry's history values gain `"sure"`, so `test_every_meal_entry_change_is_kept_in_history` and `test_manager_changes_meals_in_a_confirmed_session_and_billable_follows` expect `"sure": False` too.

### B40 — After the lock a member asks for a change; one open request per meal

- [x] T40.1 unit — `test_member_asks_to_change_a_closed_lunch` ✅ (at 12:30: pending, the asked counts, logged)
- [x] T40.2 unit — `test_member_asks_to_change_a_confirmed_lunch` ✅ (at 10:00, confirmed by Hijam: the other way a meal locks)
- [x] T40.3 unit — `test_asking_while_the_meal_is_open_is_refused` ✅ (at 10:00, lunch open: 400 "Lunch is still open, so change it yourself.")
- [x] T40.4 unit — `test_a_second_open_request_for_one_meal_is_refused` ✅ (400 "You already asked to change lunch on 21 Nov 2026. Wait for the owner or a manager."; with the year, as every API message writes a date)
- [x] T40.5 unit — `test_member_asks_again_after_a_decline` ✅ (passed at once after T40.4; checked by counting decided requests as open)
- [x] T40.6 unit — `test_database_keeps_one_open_request_per_meal` ✅ (two pending rows for one meal: IntegrityError; a declined one beside a pending one is fine; passed at once, checked with the index not unique)
- [x] T40.7 unit — `test_database_refuses_a_request_it_cant_keep` ✅ (parameterised: own 10.5, guests 0.3, status "maybe", approved with no decider; passed at once, checked with the status not tied to the decider)
- [x] T40.8 unit — `test_asking_for_a_meal_that_cant_be_had_is_refused` ✅ (parameterised: lunch off, lunch on 31 Oct before Maruf's stay; selected while building: the Gate 2 reason was wrong, asking didn't run those checks, so such a request could never be approved)
- [x] T40.9 unit — `test_todays_meals_show_my_open_request` ✅ (`my_request` pending on Maruf's lunch, none on dinner; none for Rabbi)
- [x] T40.10 integration — `POST /api/v1/meal-change-requests` answers 201 with the request ✅ (`test_asking_answers_201_with_the_request`)
- [x] T40.11 integration — … answers 404 for another home's session ✅ (`test_asking_answers_404_for_another_homes_session`; passed at once, checked by looking the session up in any home)
- [x] T40.12 integration — … answers 422 for own 10.5 or no date ✅ (`test_asking_answers_422_for_counts_out_of_steps`)
- [x] T40.13 web integration — My meals today: a locked lunch shows "Ask to change" (open dinner doesn't); the popup's Own and Guests steppers and Send send one request `{meal_session_id, served_on, own, guests}`, and lunch reads "Asked · waiting" ✅
- [x] T40.14 web integration — the popup shows the API's refusal (400) and stays open ✅

### B41 — The owner or a manager approves or declines; the member sees the answer

- [x] T41.1 unit — `test_manager_approves_and_the_meal_changes` ✅ (entry 2 + 1, request approved by Hijam, both logged; a confirmed lunch's billable meals follow)
- [x] T41.2 unit — `test_manager_declines_and_the_meal_stays` ✅
- [x] T41.3 unit — `test_a_decided_request_cant_be_decided_again` ✅ (400 "This request was already approved.")
- [x] T41.4 unit — `test_a_refused_approval_leaves_the_request_open` ✅ (lunch turned off: 400, the request still pending, the meal unchanged: one transaction; passed at once after T41.2, checked by committing the decision before the meal)
- [x] T41.5 unit — `test_staff_see_every_open_request_and_a_member_only_theirs` ✅ (decided ones not listed)
- [x] T41.6 unit — `test_todays_meals_show_my_latest_answer` ✅ (approved, then declined after asking again; passed at once after T40.9, checked with the newest request first)
- [x] T41.7 integration — `POST …/{id}/approve` answers 200 with the request and the meal's new totals ✅ (`test_approving_answers_200_with_the_meal_totals`)
- [x] T41.8 integration — `POST …/{id}/decline` answers 200 with no entry ✅ (`test_declining_answers_200_without_an_entry`)
- [x] T41.9 integration — `GET /api/v1/meal-change-requests` answers 200 with the list ✅ (`test_listing_answers_200_with_open_requests`)
- [x] T41.10 web integration — the Change requests card lists "Maruf · Lunch, 21 Nov · 1 → 2 · +1 guest"; Approve sends one approve and the row goes ✅
- [x] T41.11 web integration — Decline sends one decline and the row goes ✅ (passed at once after T41.10, checked by sending approve from Decline)
- [x] T41.12 web integration — no card while there are no open requests ✅
- [x] T41.13 web integration — My meals today shows "Approved", or "Declined" with "Ask to change" again ✅
- [x] T41.14 web unit — an approval updates the grid and today's meals from its answer (no re-read) ✅

### B42 — A member can't decide (403); another home's request is 404

- [x] T42.1 integration — approve and decline answer 403 for a member; the request stays pending ✅ (`test_member_cant_decide_a_request`, parameterised; passed at once: the routes take the owner or a manager; checked by letting members in)
- [x] T42.2 integration — approving another home's request answers 404 ✅ (`test_deciding_answers_404_for_another_homes_request`; passed at once, checked by looking the request up in any home)
- [x] T42.3 unit — `test_another_homes_requests_are_never_listed` ✅ (passed at once, checked by listing every home's requests)
- [ ] T42.4 integration — a member asks for another member's meal → 403 _(the ask has no member: a request is always the asker's own; sketch choice 1)_
- [ ] T42.5 web integration — members see no Change requests card _(it sits in the staff-only block, like Confirm…: T37.8's reason; the route reads requests only for staff, shown by the acceptance test)_

### B43 — "✓ I'm eating" until the lock, seen by everyone, not billed

- [x] T43.1 unit — `test_member_ticks_im_eating_and_unticks_it` ✅ (sure set then cleared, in the answer and the history; billable meals unchanged)
- [x] T43.2 unit — `test_a_save_without_sure_keeps_the_tick` ✅ (Hijam changes Maruf's counts from the grid: the tick stays; passed at once after T43.1, checked by always applying `sure`)
- [ ] T43.3 unit — the tick can't change after the lock _(the same lock path as counts: T36.1, T21.x)_
- [x] T43.4 unit — `test_todays_meals_show_who_is_eating` ✅
- [x] T43.5 web integration — the "✓ I'm eating" toggle on an open session sends one save with `sure: true` and shows pressed; pressing again sends `sure: false`; a locked session has none ✅
- [x] T43.6 web integration — Today's meals shows "1 ✓" for a member who ticked ✅

## Group 10 — Default meals

Backend acceptance: `backend/tests/meals/test_api.py::test_home_default_lunch_counts_until_a_member_sets_0` ✅ (passed with B45)
(at 10:00 on 21 Nov Hijam sets the home's default lunch to 1 → 200; today's
meals give Rabbi, Hijam and Maruf lunch 1 marked default and lunch Cook for 3;
Maruf sets his lunch to 0 → his lunch is 0, not default, and Cook for is 2)
Web acceptance: `web/tests/acceptance/meal-defaults-test.ts` › member sets a default and it shows on Home ✅ (passed with B44)
(as Maruf on My profile, My default meals: lunch + twice (half steps) → Save my defaults sends one
`PUT /meal-defaults/me` `{uses_home_default: true, defaults: [{lunch, 1}]}`;
on Home, My meals today reads lunch "1 · default")

Changed existing tests (agreed with the sketch): meal counts and grid entries
gain `is_default`, so tests that check exact keys and the web fixtures gain it;
the setups for Home rules and My profile answer `GET /meal-defaults`. While building (user's choice, 7 Dec): My profile now reads the defaults, so `cache-test.ts` › My profile reads /me by its age and `profile-test.ts` › what you change on your own row on Members open My profile once in their GIVEN (the defaults are cached), and the cache test's 2-minute step expects `GET me` and `GET meal-defaults` (both past their minute, read in the background). Home rules now reads the defaults too, so `settings-nav-test.ts` answers `GET /meal-defaults` in its shared setup.

### B44 — My own default counts where I set nothing; a count for a date replaces it

- [x] T44.1 unit — `test_my_default_counts_where_i_set_nothing` ✅ (Maruf's own lunch 1: today's meals give him lunch 1, default; his total and lunch Cook for count it)
- [x] T44.2 unit — `test_a_count_set_for_a_date_replaces_the_default` ✅ (Maruf sets 0 on 21 Nov: 0, not default; 22 Nov still 1, default; passed at once after T44.1; checked by counting the default where a count was set)
- [x] T44.3 unit — `test_the_grid_shows_defaults_and_counts_them` ✅ (November: Maruf's lunch 1, default, on each day he lives here; day, column and month totals count them)
- [x] T44.4 unit — `test_a_saves_answer_counts_defaults_in_its_totals` ✅ (Rabbi saves dinner 1 while Maruf has a default lunch: `day_total`, `cook_for_total`, `month_total` count it; the web takes totals from this answer)
- [x] T44.5 unit — `test_home_guests_answer_counts_defaults_in_cook_for` ✅ (`meal_day_out`, the other answer with Cook for)
- [x] T44.6 unit — `test_a_change_request_shows_the_default_it_changes` ✅ (locked default lunch 1, Maruf asks for 2: `was_own` 1; sketch choice 6; `service.meal_on`)
- [x] T44.7 unit — `test_saving_my_defaults_replaces_my_whole_set` ✅ (own lunch and dinner, then a save with lunch only: dinner has no own default; sketch choice 5)
- [x] T44.8 unit — `test_database_keeps_one_default_per_member_and_session` ✅ (two home rows for lunch, or two of Maruf's: IntegrityError, nulls included; a home row beside Maruf's is fine; `meals/test_models.py`; passed at once, the rule came with T44.1's migration; checked with nulls distinct: the home's case fails)
- [x] T44.9 unit — `test_database_refuses_a_default_it_cant_keep` ✅ (parameterised: own 10.5, −1, 0.3; `meals/test_models.py`; passed at once; checked with the CHECK taken out)
- [x] T44.10 integration — `GET /api/v1/meal-defaults` answers 200 with each session's home and own default and the switch ✅ (`test_reading_defaults_answers_200_with_each_sessions_defaults`)
- [x] T44.11 integration — `PUT /api/v1/meal-defaults/me` answers 200 with the defaults ✅ (`test_saving_my_defaults_answers_200_with_the_defaults`)
- [x] T44.12 integration — … answers 404 for another home's session ✅ (`test_saving_my_defaults_answers_404_for_another_homes_session`)
- [x] T44.13 integration — … answers 422 for own 10.5 or one session twice (parameterised) ✅ (`test_saving_my_defaults_answers_422_for_counts_it_cant_keep`; 10.5 passed at once, Pydantic's; lunch twice was red)
- [x] T44.14 web integration — My default meals lists a stepper per session that is on, showing my default or the home's; + then Save my defaults sends one `PUT /meal-defaults/me` ✅
- [x] T44.15 web unit — the defaults to send: with "Use the home's default" on, a session at the home's value is left out; with it off, every session is sent ✅ (sketch question 1a)
- [x] T44.16 web integration — the card shows the API's refusal and keeps what was typed ✅
- [x] T44.17 web unit — saving defaults marks today's meals and the grid stale, so they're read again when next shown ✅
- [x] T44.18 web integration — My meals today shows "1 · default" for a default count, and nothing extra for a count that was set ✅
- [x] T44.19 web integration — Today's meals and the grid show a default count muted, labelled "1, default" ✅ (sketch question 2a)

### B45 — The home's default for everyone; my own beats it; a member can't change it

- [x] T45.1 unit — `test_manager_sets_the_homes_default_for_everyone` ✅ (Hijam saves lunch 1: everyone living here today has lunch 1, default)
- [x] T45.2 unit — `test_my_own_default_beats_the_homes` ✅ (parameterised: home lunch 1, Maruf's own 2 → 2; own 0 → 0; the others 1; passed at once after T45.1; checked with the home's default winning)
- [x] T45.3 integration — `PUT /api/v1/meal-defaults/home` answers 200 with the defaults ✅ (`test_saving_the_homes_defaults_answers_200_with_the_defaults`)
- [x] T45.4 integration — … answers 403 for a member, and nothing changes ✅ (passed at once: the route takes the owner or a manager; checked by letting members in; `test_member_cant_set_the_homes_defaults`)
- [x] T45.5 integration — … answers 404 for another home's session ✅ (passed at once; checked without the session check; `test_saving_the_homes_defaults_answers_404_for_another_homes_session`)
- [x] T45.6 integration — … answers 422 for own 10.5 ✅ (passed at once, Pydantic's; `test_saving_the_homes_defaults_answers_422_for_own_over_10`)
- [ ] T45.7 integration — a member changes another member's default → 403 _(`/me` takes no member id: a member's defaults are always their own, as T42.4)_
- [x] T45.8 web integration — Meal sessions: a Default for everyone stepper per session; changing only it, Save sessions sends one `PUT /meal-defaults/home` and no `PUT /meal-sessions` ✅ (only the changed defaults are sent: a session left out keeps its own)
- [ ] T45.9 web integration — changing only sessions sends no defaults _(the existing sessions tests show it: an unmocked defaults PUT would fail them)_
- [x] T45.10 web integration — members read "· default 1" in each session's line, with no stepper ✅

### B46 — Turning the home's default off leaves only my own

- [x] T46.1 unit — `test_turning_the_homes_default_off_leaves_only_mine` ✅ (home lunch 1 and dinner 1; Maruf off with his own dinner 1: lunch 0, not default; dinner 1, default)
- [x] T46.2 web integration — the "Use the home's default" switch shows its state; turning it off and saving sends `uses_home_default: false` ✅
- [ ] T46.3 unit — existing members use the home's default after the migration _(the column's server default is true; `alembic` up and down are in the automated checks)_

### B47 — A default counts only on dates I live here, and in sessions that are on

- [x] T47.1 unit — `test_a_default_counts_only_on_dates_the_member_lives_here` ✅ (a member who moves in on 15 Nov: November's grid has their default from the 15th only)
- [x] T47.2 unit — `test_a_default_counts_only_in_sessions_that_are_on` ✅ (home breakfast 1 while breakfast is off: no breakfast in today's meals or the grid; passed at once, defaults are read for sessions on; checked by reading every session)

### B48 — Confirming writes defaults as meals; later changes never move a confirmed date

- [x] T48.1 unit — `test_confirming_writes_defaults_as_meals` ✅ (home lunch 1, Rabbi has an entry of 2: confirming 21 Nov lunch writes Hijam 1 and Maruf 1, keeps Rabbi 2, billable lunch 4; each write logged, by Hijam)
- [x] T48.2 unit — `test_changing_a_default_later_never_moves_a_confirmed_day` ✅ (then home lunch 2: 21 Nov stays 1 each and billable is unchanged; 22 Nov shows 2; passed at once after T48.1; checked without writing the defaults)
- [x] T48.3 unit — `test_undoing_a_confirmation_keeps_the_written_meals` ✅ (passed at once: undo never touched entries; checked with an undo that deletes the day's meals)
- [x] T48.4 unit — `test_a_default_doesnt_count_on_a_day_confirmed_before_it_was_set` ✅ (20 Nov confirmed, then home lunch 1: 20 Nov lunch is 0; sketch choice 1)
- [ ] T48.5 unit — confirming writes no 0 defaults _(no entry and a 0 entry show and bill the same: nothing to see)_

### B49 — Every change to defaults, and to the switch, is kept in history

- [x] T49.1 unit — `test_every_default_change_is_kept_in_history` ✅ (home lunch created then changed; Maruf's dinner created then deleted by a save without it; values `{"own": "1.0"}`)
- [x] T49.2 unit — `test_turning_the_homes_default_off_is_kept_in_history` ✅ (`membership` UPDATE, `uses_home_meal_default` true → false)
- [x] T49.3 unit — `test_saving_unchanged_defaults_records_nothing` ✅ (it also showed the switch was logged true → true on a first save: fixed with it)

## Group 11 — The home's own sessions

Backend acceptance: `backend/tests/meals/test_api.py::test_manager_adds_an_evening_snack_at_half_a_meal` ✅ (passed with B50)
(at 10:00 on 21 Nov Hijam adds "Evening snack", 0.5, closing 17:00 → 201;
Maruf sets the evening snack to 1 for today; today's meals list it last with
Cook for 1; Hijam confirms it and Maruf's billable meals gain 0.5)
Web acceptance: `web/tests/acceptance/meal-sessions-test.ts` › manager adds a session and it appears on the grid ✅ (passed with B50)
(as Hijam on Home rules: + Add a session → "Evening snack", 0.5, 17:00 → Add
sends one `POST /meal-sessions`, the card shows the new row last; on Meals
the grid has an "Evening snack" column)

Changed existing tests (agreed with the sketch, choices 6–7): backend `kind`
becomes `name` in fixtures and answers; session messages use the name
("Lunch is off in this home.", "You already asked to change Lunch on …");
session history values gain `name` and `sort_order`; B1's starting-set tests
check names and order; T29's "wrong set" 422 case becomes "an id twice". Web
fixtures use `name`; data-test values use session ids (`LUNCH_ID`…), including
`MealStepper`'s; the card's toggle becomes a separate On button. B52 answers
409, as rooms do (sketch choice 3). While building: the web's switch to names came with the contract, as the new types broke it; mid-sentence names stay lowercase as the design writes them ("Confirm lunch", `inSentence`); the Meals note names only the grid's sessions, so its "Breakfast not in the grid" case reads "Lunch, Dinner" (with fixed kinds it could name Breakfast off).

### B50 — The owner or a manager adds a session; it is on, last, and shows wherever sessions do

- [x] T50.1 unit — `test_manager_adds_a_session_on_and_last` ✅ (Evening snack, 0.5, 17:00: on, `sort_order` 4, listed last; its weight starts from the home's first month, not this month: a meal can be set on an earlier date, and `weight_for` needs a row there)
- [ ] T50.2 unit — an added session shows in today's meals and the grid _(the acceptance test shows it in today's meals and billable meals; the grid reads the same sessions)_
- [x] T50.3 unit — `test_adding_a_session_is_kept_in_history` ✅ (CREATE with name, order, on, weight, time)
- [x] T50.4 unit — `test_database_refuses_a_session_it_cant_keep` ✅ (parameterised: blank name, 31 characters, `sort_order` 0; `meals/test_models.py`; passed at once, the CHECKs came with T50.5's migration; checked with them taken out)
- [x] T50.5 unit — `test_migration_names_and_orders_the_starting_sessions` ✅ (an existing home: Breakfast 1, Lunch 2, Dinner 3, none removed; `meals/test_migration.py`)
- [x] T50.6 integration — `POST /api/v1/meal-sessions` answers 201 with the sessions in order (`test_adding_a_session_answers_201_with_the_sessions`) ✅
- [x] T50.7 integration — a member can't add or remove sessions: 403 (parameterised POST and DELETE; `test_a_member_cant_add_or_remove_sessions`) ✅ (POST, then DELETE with B53)
- [x] T50.8 integration — … answers 422 for a blank name, a 31-character name or weight 0 (parameterised; `test_adding_a_session_answers_422_for_values_it_cant_keep`) ✅
- [x] T50.9 web integration — Meal sessions: + Add a session opens a popup; Add sends one `POST /meal-sessions` with the name, weight and time, and the new row shows last ✅ (the popup is `settings/new-session-dialog.gts`; changes not saved yet stay)
- [x] T50.10 web unit — adding or removing a session marks today's meals, the month and the defaults stale (`services/meals-test.ts`) ✅ (adding; passed at once, `addSession` was written for T50.9; checked with its marks taken out; removing: its own test, passed at once, `removeSession` was written for T53.8; checked with its marks taken out)

### B51 — Renaming and reordering; every screen follows the order

- [x] T51.1 unit — `test_manager_renames_and_reorders_sessions` ✅ (Dinner sent first, Lunch renamed "Midday meal": the list comes back in that order; history keeps the old and new name and order)
- [x] T51.2 unit — `test_todays_meals_the_grid_and_defaults_follow_the_order` ✅ (after Dinner moves first: today's sessions, the grid's sessions and the defaults list Dinner first; passed at once, every list reads `home_sessions`; checked by ordering by creation)
- [x] T51.3 unit — `test_saving_sessions_must_send_each_current_session_once` ✅ (parameterised: one left out, or a removed one sent → 400 "The meal sessions changed. Reload the page.")
- [x] T51.4 integration — `PUT /api/v1/meal-sessions` answers 404 for another home's session (`test_saving_meal_sessions_answers_404_for_another_homes_session`) ✅ (passed at once, the check came with the id rewrite in B50; checked with it taken out)
- [x] T51.5 integration — … answers 422 for one session twice (the changed T29 case) ✅ (checked with the validator taken out)
- [x] T51.6 web integration — Meal sessions: rename Lunch and move Dinner ↑, Save sessions sends one `PUT /meal-sessions` in the new order with the new name ✅
- [ ] T51.7 web — screens list sessions by name in the API's order _(the existing Home, Meals and My profile tests read names from the rewritten fixtures; the order is the backend's, T51.2)_

### B52 — Two sessions can't share a name, ignoring case

- [x] T52.1 unit — `test_two_sessions_cant_share_a_name` ✅ (parameterised: add "lunch", or rename Dinner "LUNCH" → 409 "There's already a session called Lunch.")
- [x] T52.2 unit — `test_database_keeps_session_names_unique_ignoring_case` ✅ (two "Lunch"/"lunch" → IntegrityError; one removed beside a new one is fine; `meals/test_models.py`; replaces `test_database_allows_each_meal_session_once_per_home`; passed at once, the index came with T50.5's migration; checked with it case-sensitive and without its WHERE)
- [x] T52.3 web integration — a refused add shows the API's message in the popup and keeps what was typed ✅ (passed at once: the popup was built showing refusals in B50; checked with the message taken out)

### B53 — Removing a session: no meals from today, past meals kept, the name free again, never the last one on

- [x] T53.1 unit — `test_manager_removes_a_session_from_today` ✅ (Dinner removed: gone from the sessions and today's meals; a member's save for it today → 400 off)
- [x] T53.2 unit — `test_a_removed_sessions_past_meals_stay_in_the_grid_and_billable` (dinner confirmed on 20 Nov, removed on 21 Nov: November's grid keeps the Dinner column and billable meals keep it) ✅ (passed at once, the grid shows sessions with meals that month; checked by hiding removed ones)
- [x] T53.3 unit — `test_a_removed_sessions_name_can_be_used_again` ✅ (remove Dinner, add "Dinner"; passed at once, `check_names` skips removed ones; checked with them counted)
- [x] T53.4 unit — `test_the_last_session_on_cant_be_removed` ✅ (only Lunch on → 400 "Keep at least one meal session on."; removing an off Breakfast is fine)
- [x] T53.5 unit — `test_removing_a_session_is_kept_in_history` ✅ (DELETE with its last values)
- [x] T53.6 integration — `DELETE /api/v1/meal-sessions/{id}` answers 200 with the sessions left (`test_removing_a_session_answers_200_with_the_sessions_left`) ✅
- [x] T53.7 integration — … answers 404 for another home's session (`test_removing_answers_404_for_another_homes_session`) ✅ (checked by finding the session by id alone)
- [x] T53.8 web integration — Meal sessions: Remove on a row asks first, then sends one `DELETE` and the row goes ✅
- [x] T53.9 web integration — a refused removal (last one on) shows the API's message ✅ (passed at once: `ConfirmDialog` shows refusals; checked with the refusal swallowed)

End-to-end (step 7): `web/e2e/meals.spec.ts` gains the from-use journey: a
manager sets a closing time and the home's default lunch, a member asks to
change a locked meal and the manager approves, a week is confirmed, and
billable meals match.

## Group 12 — Eating, not eating and undo

Backend acceptance: `backend/tests/meals/test_api.py::test_member_is_not_eating_today_then_eats_lunch_after_all` ✅ (passed with B57)
(at 10:00 on 21 Nov, "Our Flat" with its starting defaults of 1: Maruf plans
not eating in lunch and dinner → 200, 2 saved; plans eating in lunch → lunch
1, marked; undoes dinner → 200, dinner 1, default, unmarked; today's meals
give lunch Cook for 3 and dinner Cook for 3)
Web acceptance: `web/tests/acceptance/eating-test.ts` › member is not eating today, then eats lunch after all ✅ (passed with B57)
(as Maruf on Home at 10:00, lunch and dinner "1 · default": Not eating today
sends one plan and both read 0 with ✗ pressed; ✓ I'm eating on lunch sends
one plan and lunch reads 1 with ✓ pressed; ✓ again sends one undo and lunch
reads "1 · default")

Changed existing tests (agreed with the sketch): `MealEntryOut` gains
`is_default` and grid entries gain `sure`, so the web fixtures
(`tests/helpers/meals.ts`, the grid and service fixtures) gain them;
`withSaved`/`gridWithSaved` take both from the answer, so
`services/meals-test.ts`'s save fixture sends `is_default: false`.
`test_manager_adds_an_evening_snack_at_half_a_meal`: an added session gets
the home default of 1, so the snack's Cook for is 3 (was 1). While building
(B54): `test_member_logs_todays_meals_and_sees_cook_for` signs up, so Rabbi's
starting default lunch of 1 counts: lunch's Cook for is 2 (was 1);
`put_default` and `default_values` moved from `defaults.py` to `service.py`,
so adding a session can write its default without a circular import. My meals
today's "the I'm eating toggle saves the tick, and untick" (T43.5) is
replaced by T55.10 and T57.8: the toggle now plans and undoes.
`web/e2e/meals.spec.ts`: a signed-up home starts with defaults of 1, so
both journeys' Cook for and billable numbers grow by Rabbi's and Hijam's
defaults, and journey 2 sets the default lunch to 2 (1 is now the start).
Plan and undo live in `app/modules/meals/eating.py`, their unit tests in
`backend/tests/meals/test_eating.py`; the plan's dates are `served_on` and
`until`, as `ConfirmIn` (sketch choice 2).

### B54 — Every session has a home default of 1 from the start

- [x] T54.1 unit — `test_sign_up_gives_every_session_a_home_default_of_1` (Breakfast, Lunch, Dinner: home 1 each; `meals/test_service.py`, beside T1.1) ✅
- [x] T54.2 unit — `test_an_added_session_gets_a_home_default_of_1` (Evening snack: home 1; history has a `meal_default` CREATE by Hijam) ✅
- [x] T54.3 unit — `test_migration_gives_existing_homes_a_default_of_1` (a home with none gets 1 in each session; a home lunch of 2 stays 2; a removed session gets none; `meals/test_migration.py`) ✅
- [ ] T54.4 unit — a default breakfast is billed as half a meal _(plates × weight is T23.x and confirming writes defaults is T48.1; manual check 8 shows it end to end)_
- [ ] T54.5 web — Home rules shows Default for everyone 1 _(the web shows what the API sends: T45.10)_

### B55 — "✓ I'm eating" saves the count shown, else my default, else 1, with the mark

- [x] T55.1 unit — `test_im_eating_saves_the_count_sent_and_marks_it` ✅ (Maruf eating in lunch with own 2 → 2, marked; billable unchanged until confirmed)
- [x] T55.2 unit — `test_im_eating_with_no_count_uses_my_default_else_1` ✅ (parameterised: own default 1.5 → 1.5; own default 0 → 1; no default → 1)
- [x] T55.3 unit — `test_each_planned_meal_is_kept_in_history` ✅ (CREATE, then UPDATE on a second plan, by Maruf, with `sure`; passed at once, `put_entry` records it; checked without the record)
- [x] T55.4 integration — `POST /api/v1/meal-entries/plan` answers 200 with `saved`, `skipped` and today's meals (`test_planning_answers_200_with_todays_meals`) ✅
- [x] T55.5 integration — … answers 404 for another home's session (`test_planning_answers_404_for_another_homes_session`) ✅
- [x] T55.6 integration — … answers 422 for a plan it can't keep (parameterised: no session, a session twice, own with not eating, own 0 with eating; `test_planning_answers_422_for_a_plan_it_cant_keep`) ✅
- [ ] T55.7 integration — a member plans another member's meals → 403 _(the plan has no member: always the asker's own, as T42.4)_
- [x] T55.8 web unit — `planMeals` puts the answer's today's meals on Home and in the cache, marks the month stale, and reads nothing (`services/meals-test.ts`) ✅
- [x] T55.9 web unit — `answerOf`: marked with own above 0 is eating, marked 0 is not eating, unmarked is none (`utils/meals-test.ts`) ✅
- [x] T55.10 web integration — ✓ on an open lunch showing 0 sends one plan `{served_on, eating: true, sessions: [{lunch}]}` with no own, and shows the answer's 1 with ✓ pressed ✅
- [x] T55.11 web integration — ✓ on a lunch showing 2 sends own 2 ✅
- [x] T55.12 web integration — a refused plan shows the API's message ✅

### B56 — "✗ Not eating" and "Not eating today": own 0 with the mark, guests kept, locked ones left

- [x] T56.1 unit — `test_not_eating_today_sets_each_open_session_to_0_and_marks_it` ✅ (lunch 1 and dinner 1 → 0 each, marked)
- [x] T56.2 unit — `test_not_eating_keeps_guest_meals` ✅ (lunch 1 + 1 guest → 0 + 1; passed at once, `put_entry` keeps guests when none are sent; checked by sending 0)
- [x] T56.3 unit — `test_a_meal_that_cant_change_is_skipped_with_why` ✅ (parameterised: breakfast on and closed at 7:00 → locked; lunch confirmed → locked; breakfast off → off; a date after Maruf's stay ends → outside_stay; nothing saved for it, the rest saved)
- [x] T56.4 web integration — ✗ on lunch sends one plan with `eating: false` and shows 0 with ✗ pressed ✅
- [x] T56.5 web integration — Not eating today sends one plan with every open session (not the closed breakfast); none open → no button ✅
- [x] T56.6 web integration — Today's meals shows ✗ for a member not eating ✅
- [ ] T56.7 unit — Cook for counts a member not eating as 0 _(Cook for adds the counts: T9.x; a 0 is a count)_

### B57 — Pressing the pressed ✓ or ✗ again is Undo, back to the default, until the lock

- [x] T57.1 unit — `test_undo_puts_the_meal_back_to_the_default` ✅ (Maruf's lunch 0 ✗, home default 1 → lunch 1, default, unmarked; the entry is gone; history DELETE by Maruf)
- [x] T57.2 unit — `test_undo_keeps_guest_meals` ✅ (lunch 0 + 1 guest ✗ → 1 + 1, unmarked, not removed; history UPDATE)
- [x] T57.3 unit — `test_undo_after_the_lock_is_refused` ✅ (parameterised: lunch after 12:00 → 400 "Lunch closed at 12:00 pm…"; lunch confirmed → 400 "Lunch was confirmed by Hijam…"; the entry unchanged)
- [x] T57.4 unit — `test_undo_with_nothing_set_changes_nothing` ✅ (answers the default; no history row: a retried undo is safe, NFR-08; passed at once, undo touches only an entry it finds; checked without that guard)
- [x] T57.5 integration — `POST /api/v1/meal-entries/undo` answers 200 with the meal (`is_default` true) and its totals (`test_undoing_a_meal_answers_200_with_the_meal_and_totals`) ✅
- [x] T57.6 integration — … answers 404 for another home's session (`test_undoing_a_meal_answers_404_for_another_homes_session`) ✅ (passed at once, written with T57.3's lookup; checked by finding the session in any home)
- [x] T57.7 integration — … answers 422 with no date (`test_undoing_a_meal_answers_422_without_a_date`) ✅ (Pydantic's, passed at once)
- [x] T57.8 web integration — pressing the pressed ✓, then the pressed ✗, sends one undo each and shows "1 · default", nothing pressed ✅
- [x] T57.9 web unit — `undoMeal` shows the answer's default on Home and in the grid, nothing read again (`is_default` from the answer) ✅

### B58 — The meal grid shows ✓ or ✗ where its member answered

- [x] T58.1 unit — `test_the_grid_marks_the_meals_their_member_answered` ✅ (Maruf ✓ lunch and ✗ dinner: `sure` true; Rabbi's count set by hand and the defaults: false)
- [ ] T58.2 unit — an owner or manager change keeps the mark _(T43.2 shows it)_
- [x] T58.3 web integration — a cell shows ✓ after "1" for eating, ✗ after "0" for not eating, nothing when unanswered, labelled "eating" / "not eating" for screen readers, as Today's meals' ✓ (the shared `AnswerMark`) ✅
- [x] T58.4 web unit — a saved meal's mark shows in its grid cell at once (`gridWithSaved` takes `sure`) ✅

## Group 13 — Guest meals on Home

No backend acceptance and no backend tests: `PUT /meal-entries` already
takes `own` and `guests` (B3), and a save of counts keeps the mark
(`put_entry`). Web half only.

Changed existing tests (agreed after the group): My meals today's lock note
ends "Bringing a guest? Ask to change." (was a link to the meal grid), so
"a session locked for me shows confirmed…" and "a closed session reads
closed…" expect the new sentence, and the first no longer checks the link.

Web acceptance: `web/tests/acceptance/todays-meals-test.ts` › member adds a guest to dinner on Home ✅ (passed with B59; its GIVEN gained Rabbi, as Today's meals shows only in a shared home)
(as Maruf on Home at 10:00, living with Rabbi, dinner 1, guests 0: Guests + twice on
dinner sends one save with own 1 and guests 1, and dinner's Guests reads 1;
Today's meals shows Maruf's dinner as 1+1)

### B59 — Guests − / + on My meals today, saved with own meals

- [ ] T59.1 integration — tapping Guests + twice on dinner saves once, with own kept and guests 1 _(the acceptance test covers it: same press, pause and save, one level up; one behaviour, one test)_
- [x] T59.2 integration — `tapping own + and Guests + on one lunch saves once, with both counts` ✅ (lunch own 1, guests 0: + own, + Guests within the pause → one PUT with own 1.5 and guests 0.5)
- [x] T59.3 integration — `a locked session has no Guests stepper` ✅ (lunch confirmed, dinner open: Guests stepper on dinner only; passed at once, the stepper came inside the open block with T59.2; checked by showing it on locked sessions)
- [ ] T59.4 integration — Guests − at 0 stays 0 and sends nothing _(the floor is `stepped`, T2.5; "nothing changed sends nothing" is T35.8, the same `saveAll` check)_
- [ ] T59.5 integration — a refused guest save shows the API's message _(the same refusal path as own: "a refused save shows the API's message and puts the old count back")_
- [ ] T59.6 backend — a member's guest save keeps the ✓ mark _(`put_entry` keeps `sure` when none is sent: T55.x and T58.x)_

## Group 14 — Plan days

Backend acceptance: `backend/tests/meals/test_api.py::test_member_plans_not_eating_friday_to_sunday` ✅ (passed with B61; times are Dhaka's, the test home's zone)
(on Thu 26 Nov at 10:00 Maruf plans not eating 27–29 Nov in lunch and
dinner → 200, 6 saved, 0 skipped; the grid shows those 0, marked; at 19:00
he plans eating from 26 Nov to 30 Nov with lunch 2 and dinner default →
today's lunch and dinner skipped (closed), 8 saved; 27 Nov reads lunch 2 and
dinner 1, marked; a plan to 1 Jan 2027 → 400 "Plan from today up to 31 Dec
2026." — added so the test is red: group 12 already plans a range)
Web acceptance: `web/tests/acceptance/plan-days-test.ts` › member plans three days away ✅ (passed with B60)
(as Maruf on Home on 21 Nov: Plan days…, Not eating, both sessions, From 21
Nov, Next 3 days, Save → one plan `{served_on 21 Nov, until 23 Nov, eating
false, sessions lunch and dinner}`; nothing skipped, the popup closes and
lunch and dinner read 0 with ✗ pressed, from its answer)

Choices from the sketch: For reads One day / Next N days / Rest of month;
the 400 message is "Plan from today up to {last}."; plan.md's acceptance at
19:00 skips today's lunch too (it closed at 12:00).

### B60 — Plan days over a range: each date and session saved with the mark; skips listed

- [x] T60.1 unit — `test_planning_a_range_saves_every_date_and_session` ✅ (not eating 27–29 Nov in lunch and dinner → 6 entries, own 0, marked; `test_eating.py`) _(expected to pass at once: group 12's loop; checked by saving only the first date)_
- [ ] T60.2 unit — a range replaces what was set and keeps guests _(T56.2 keeps guests, `put_entry` replaces; per date the same code)_
- [ ] T60.3 unit — a range's skipped meals are listed with why _(T56.3, the same `skip_reason` per date)_
- [x] T60.4 web unit — `planUntil`: one day → the From date; Next 3 days from 30 Nov → 2 Dec; rest of month from 21 Nov → 30 Nov (`utils/dates-test.ts`) ✅
- [x] T60.5 web integration — Plan days, Eating, lunch + to 2, dinner left at "default", rest of month → one plan with `[{lunch, own 2}, {dinner}]` and `until` 30 Nov (`plan-days-dialog-test.gts`) ✅
- [x] T60.6 web integration — an unticked session isn't sent; with none ticked Save is off ✅
- [x] T60.7 web integration — "default" sits where 0 would be: + gives 0.5, − at 0.5 gives "default" again ✅ (passed at once, `steppedPlan` came with T60.5; checked without its "default" at 0)
- [x] T60.8 web integration — a plan with skips keeps the popup open with "Saved 6. Skipped: Lunch, 26 Nov, closed · Dinner, 26 Nov, closed"; the reasons read closed / off / not living here ✅
- [x] T60.9 web integration — Not eating hides the steppers and sends no counts ✅
- [ ] T60.10 web — the answer's today shows on Home _(`planMeals` service: T55.8)_

### B61 — Plan days refuses a range it can't keep

- [x] T61.1 integration — `POST /meal-entries/plan` answers 400 for dates outside today to next month's end (parameterised: from 25 Nov on 26 Nov; until 1 Jan 2027 on 26 Nov; message "Plan from today up to 31 Dec 2026."; `test_planning_answers_400_out_of_range`) ✅
- [x] T61.2 integration — … answers 422 when the last date is before the first (`test_planning_answers_422_when_until_is_before_served_on`) ✅
- [ ] T61.3 integration — 422 for no session, a session twice, a count with not eating, 0 with eating _(T55.6)_
- [ ] T61.4 integration — 404 for another home's session _(T55.5)_
- [x] T61.5 web integration — a refused plan shows the API's message in the popup, which stays open ✅
- [ ] T61.6 web — the From date is limited to today … next month's end _(the `min`/`max` attributes are the browser's; the API's 400 is T61.1 and its message T61.5)_

End-to-end (phase step 7): `web/e2e/meals.spec.ts` gains a journey: a member
is not eating today, plans three days away, and the manager sees ✗ on the
grid. Journeys 1 and 2 change for the starting defaults of 1 (agreed in
group 12). Run after backing up the dev DB and migrating it to head.

## Group 15 — Today toggles and small answers

Backend acceptance: `backend/tests/meals/test_api.py::test_member_is_eating_all_today_then_undoes_it` ✅ (passed with B63)
(at 10:00 on 21 Nov, "Our Flat" with its starting defaults of 1, so Rabbi,
Hijam and Maruf each count 1 in lunch and dinner: Maruf plans eating in
lunch and dinner → 200, 2 saved; `today` has only Maruf's lunch and dinner
(1 each, marked), his total 2, lunch and dinner Cook for 3 each, the day's
Cook for 6, and no other member; one undo for lunch and dinner → 200,
2 saved, both 1, default, unmarked; a plan for 23 Nov alone → `today` null)
Web acceptance: `web/tests/acceptance/eating-test.ts` › member is eating all day, then undoes it ✅ (passed with B64; its first plan corrected to send the 1 shown, as B55 says)
(as Maruf on Home at 10:00, lunch and dinner "1 · default": ✓ Eating today
sends one plan with lunch and dinner at the 1 shown (B55: the count shown when above 0); both read 1 with ✓, and
the button is pressed; pressed again sends one undo
`{served_on, meal_session_ids: [lunch, dinner]}` and both read "1 · default";
✗ on lunch, then Not eating today sends one plan with dinner only; no GET
follows any of them)

Changed existing tests (agreed with the sketch): `MealPlanOut.today` is now
`TodayChangeOut`, so `test_eating.py`'s `meal_in` reads `today.meals`, and
the group 12 and 14 acceptance tests and T55.4 read `today.meals`. Undo is
now `undo_meals` with a `MealUndoIn` answering `MealPlanOut`: T57.1, T57.2
and T57.4 call it and read the meal from `today.meals`; **T57.3 is
rewritten**: a locked lunch is skipped with `locked` and left unchanged (was
400); the T57.5–T57.7 bodies send `meal_session_ids`, and T57.5 expects the
plan answer. Web: `planMealsApi` and `undoMealApi` answer a `TodayChange`;
the group 12 acceptance test's undo body is `{served_on, meal_session_ids}`;
T55.8 expects only the touched month stale; T57.9 expects the month stale
instead of the grid changed in place.

### B62 — A plan or an undo answers only what changed today

- [x] T62.1 unit — `test_a_plan_answers_only_my_changed_meals_today` ✅ (Maruf eating lunch → `today.meals` is lunch only, 1 marked; `member_total` 2; `sessions` [lunch, Cook for 3]; `cook_for_total` 6)
- [x] T62.2 unit — `test_a_plan_with_no_meal_today_answers_no_today` ✅ (not eating 23–24 Nov → `today` None, 4 saved; passed at once with T62.1's empty-set guard; checked without it)
- [x] T62.3 unit — `test_a_plan_whose_today_was_skipped_answers_no_today` ✅ (at 19:00 lunch and dinner today are closed: eating today and tomorrow → today's two skipped, `today` None; passed at once, as T62.2)
- [ ] T62.4 integration — `POST /meal-entries/plan` answers the today change _(the backend acceptance test covers it at the API, and T55.4 checks the 200 shape)_
- [x] T62.5 web unit — `withChange`: my meals in the changed sessions, my total, those sessions' Cook for and the day's Cook for replaced; other members and sessions untouched (`services/meals-test.ts`, through `planMeals`) ✅
- [x] T62.6 web unit — `planMeals` with `today` null leaves Home's today as it was and reads nothing ✅ (passed at once, the guard came with T62.5; checked without it)
- [x] T62.7 web unit — `planMeals` over 30 Nov – 2 Dec marks the November and December grids stale (both its keys for this month), not October's: reading each again sends a GET only for those ✅
- [ ] T62.8 web — Cook for and totals are right _(the API's calculation, tested in the backend; the web shows what it sends)_

### B63 — Undo takes several sessions and dates in one request; locked ones are skipped

- [x] T63.1 unit — `test_undo_puts_every_meal_asked_back_to_the_default` ✅ (Maruf not eating lunch and dinner 21–22 Nov → one undo of both sessions over both days: 4 saved, every meal 1, default, unmarked)
- [x] T63.2 unit — T57.3 rewritten: `test_undo_skips_a_meal_that_cant_change` ✅ (parameterised: lunch after 12:00 → skipped `locked`; lunch confirmed → skipped `locked`; dinner still undone; lunch unchanged)
- [x] T63.3 integration — `POST /api/v1/meal-entries/undo` answers 400 for dates outside today to next month's end (`test_undoing_answers_400_out_of_range`) ✅ (passed at once, `check_plan_dates` came with T63.1; checked without it)
- [x] T63.4 integration — … answers 422 for an undo it can't read (parameterised: no session, a session twice, `until` before `served_on`, no date; `test_undoing_answers_422_for_an_undo_it_cant_read`, replaces T57.7) ✅ (passed at once, `MealUndoIn` came with T63.1; checked without its `until` check)
- [ ] T63.5 integration — 404 for another home's session _(T57.6, body updated)_
- [ ] T63.6 unit — each undo is kept in history _(T57.1 and T57.2, the same code per meal)_
- [x] T63.7 web unit — `undoMeals` puts the answer's today change on Home and in the cache and marks the month stale, reading nothing (T57.9 updated) ✅

### B64 — ✓ Eating today and Not eating today: toggles that send only what changes

- [x] T64.1 web integration — `Eating today on lunch 2 and dinner 0 sends lunch with own 2 and dinner with no count` (`my-meals-today-test.gts`) ✅
- [x] T64.2 web integration — `a today button shows pressed only when every open session has its answer` ✅ (lunch ✓ and dinner default → neither pressed; both ✓ → Eating today pressed; both ✗ → Not eating today pressed)
- [x] T64.3 web integration — `<button> with lunch already so sends only dinner` ✅ (a loop over both buttons: Eating today with lunch ✓, Not eating today with lunch ✗)
- [x] T64.4 web integration — `pressing the pressed <button> sends one undo for every open session` ✅ (both buttons; the closed breakfast not included)
- [ ] T64.5 web integration — nothing to change sends nothing _(can't happen: a button whose every open session already has its answer is pressed, so pressing it is an undo (T64.4); with no open session there is no button (T56.5))_
- [x] T64.6 web integration — `skips from a today button show under the sessions` ✅ ("Saved 1. Skipped: Lunch, 21 Nov, closed")
- [x] T64.7 web integration — ✓ or ✗ pressed again sends `undoMeals` with that one session (T57.8 updated to the new body) ✅ (switched with B63's `undoMeals`, as the old `undoMeal` went)
- [ ] T64.8 web — a refused today button shows the API's message _(the same `send` path as T55.12)_

## Group 16 — Planned days

Backend acceptance: `backend/tests/meals/test_api.py::test_member_sees_and_clears_planned_days` ✅ (passed with B65)
(on Thu 26 Nov at 10:00, the home's default 1 for lunch and dinner: Maruf
plans not eating 27–29 Nov in lunch and dinner, and eating 1–3 Dec with
lunch 2 and dinner default → `GET /meal-entries/planned` answers two runs:
`2026-11-27:not-eating` 27–29 Nov lunch 0, dinner 0; `2026-12-01:eating`
1–3 Dec lunch 2, dinner 1; one undo of lunch and dinner 27–29 Nov → only the
December run is left)
Web acceptance: `web/tests/acceptance/plan-days-test.ts` › member changes a planned run ✅ (passed with B67)
(as Maruf on Home on 21 Nov with "✗ Not eating · 27–29 Nov · Lunch, Dinner"
planned: Plan days… sends one GET and lists it; Edit fills Not eating, lunch
and dinner ticked, From 27 Nov, Next 3 days with 3; untick dinner, Eating,
Save sends one plan `{served_on 27 Nov, until 29 Nov, eating, [lunch]}` and
closes; Plan days… again reads the list again (one GET) and lists
"✓ Eating · 27–29 Nov · Lunch" and "✗ Not eating · 27–29 Nov · Dinner";
Clear on the second sends one undo `{27 Nov, 29 Nov, [dinner]}` and one GET)

Choices from the sketch: the run's dates are `served_on` and `until`, as a
plan's (requirements.md's API row said `from`); only sessions that are on;
a count shows when it isn't 1. The Plan days dialog tests answer
`GET /meal-entries/planned` with an empty list by default (an added mock).

Changed existing tests (while building B66): group 14's web acceptance
test (member plans three days away) now answers `GET /meal-entries/planned`
and expects that GET before the plan, as opening Plan days reads the list.

### B65 — My answered meals from today to next month's end, as runs

- [x] T65.1 unit — `test_runs_join_consecutive_days_with_the_same_answer` ✅ (parameterised over `runs_of`: 27–29 Nov not eating lunch and dinner → one run; 27 and 29 Nov → two runs; lunch 2 on 27 Nov and 1 on 28 Nov → two runs; eating lunch and not eating dinner 27–28 Nov → two runs, eating first)
- [x] T65.2 unit — `test_planned_meals_are_mine_answered_from_today` ✅ (Maruf ✗ on 20, 21 and 22 Nov, lunch 1 set without a mark on 23 Nov, Rabbi ✓ on 22 Nov → one run, 21–22 Nov, Maruf's)
- [x] T65.3 unit — `test_planned_meals_leave_out_sessions_that_are_off` ✅ (Maruf ✗ in breakfast and lunch on 22 Nov, breakfast off → the run has lunch only; passed at once, the filter came with T65.2; checked without it)
- [ ] T65.4 integration — `GET /meal-entries/planned` answers 200 with the runs _(the backend acceptance test does it at the API)_
- [ ] T65.5 integration — 403, 404 and 422 _(none apply: no input and no member; always the asker's own meals, as T55.7)_
- [ ] T65.6 unit — someone not living here gets an empty list _(they have no meals: T65.2's "mine" covers it)_

### B66 — Plan days opens with the Planned list, read once and kept

- [x] T66.1 web unit — `plannedText` ✅ (parameterised: not eating 27–29 Nov → "✗ Not eating · 27–29 Nov · Lunch, Dinner"; eating 1–5 Dec, lunch 2, dinner 1 → "✓ Eating · 1–5 Dec · Lunch 2, Dinner"; 30 Nov – 2 Dec → "… · 30 Nov – 2 Dec · …"; one day → "… · 27 Nov · …"; `utils/meals-test.ts`)
- [x] T66.2 web integration — `Plan days lists each planned run with Edit and Clear, or Nothing planned yet` (`plan-days-dialog-test.gts`) ✅
- [x] T66.3 web unit — `readPlanned` reads once while fresh, and again after a plan, an undo or a save (loop over the three; `services/meals-test.ts`) ✅
- [ ] T66.4 web — the runs are grouped right _(the API's work, T65.1; the web shows what it sends)_

### B67 — Edit fills the form with a run; Clear puts it back to the default

- [x] T67.1 web integration — `Edit fills the form with the run` ✅ (loop: not eating 27–29 Nov lunch and dinner → Not eating, both ticked, From 27 Nov, Next N days 3; eating 1 Dec lunch 2 only → Eating, lunch ticked at 2, dinner unticked, From 1 Dec, One day)
- [x] T67.2 web integration — `Clear sends one undo for the run and reads the list again` ✅
- [x] T67.3 web integration — `Clear's skips show as Save's do` ✅ ("Saved 4. Skipped: Lunch, 26 Nov, closed · Dinner, 26 Nov, closed")
- [x] T67.4 web integration — `a refused Clear shows the API's message` ✅ (written with T67.3, both red, then one `send` for Save and Clear)
- [x] T67.5 web integration — `after a Save that keeps the popup open, the list is read again` ✅
- [ ] T67.6 web — Save after Edit replaces those days _(the plan's rule: T60.x and B60 in the backend)_

End-to-end: `web/e2e/meals.spec.ts`'s plan-days journey also opens Plan
days again, sees the run and clears it (run in group 23 with
`docker compose up`).

## Group 17 — Confirm on Home

Backend acceptance: none (web only in plan.md; the `written` list is an API
change made while building, with its own backend test).
Web acceptance: `web/tests/acceptance/confirm-meals-test.ts` › manager confirms today from Home ✅ (passed with B68)
(as Hijam on Home on 21 Nov at 14:35, lunch closed and dinner open, both
waiting, Maruf's dinner showing "1, default": Confirm today's meals sends one
`POST meal-days/confirm` {21 Nov, [lunch, dinner]}; the status line reads
"Lunch confirmed by Hijam · Dinner confirmed by Hijam", the button is gone,
Maruf's dinner reads "1" without "default", and nothing is read again)

Choices from the sketch: Home reuses `meals/confirm-today.gts` (the same
words as Meals); the confirm answer gains `written` (member, session, date
of each default it wrote, B48) so Home and the grid show them as set (2B);
the button is off while its request is out and shows a refusal.

Changed existing tests (approved at the sketch):
`todays-meals-test.gts` (the "Confirm dinner ›" link → the button) and
`home-page-meals-test.gts` (a member sees no `[data-test-confirm-all]`).
While building: `confirmMealsApi` and `undoConfirmApi` answer `written: []`
unless a test gives it, so earlier tests' answers stay as they were.

### B68 — Confirm today's meals on Home; the defaults it wrote show as set

- [x] T68.1 unit — `test_confirming_answers_the_defaults_it_wrote` ✅ (Maruf has nothing set for lunch on 21 Nov, home default 1; Rabbi set lunch 2 → confirming lunch answers `written` = [Maruf, lunch, 21 Nov] only)
- [x] T68.2 web integration — `the owner and managers confirm today in Today's meals; members see only the status line` (`todays-meals-test.gts`, the changed test) ✅
- [x] T68.3 web unit — `a confirm shows the meals it wrote as set, on Home and in the grid` (`services/meals-test.ts`) ✅
- [x] T68.4 web integration — `Confirm today's meals is off while its request is out` (two clicks → one POST; `confirm-today-test.gts`) ✅
- [x] T68.5 web integration — `a refused confirm shows the API's message` (400 session off; `confirm-today-test.gts`) ✅
- [ ] T68.6 unit — confirming again writes nothing _(a confirmed day is skipped before any default is written; B20 and B48's tests)_
- [ ] T68.7 integration — 403, 404, 422 for the confirm _(the endpoint is unchanged: test_member_cant_set_home_guests_or_confirm, test_confirming_answers_404_…, test_confirming_answers_200_or_422_…)_
- [ ] T68.8 web — closed and open sessions are both confirmed _(the button sends every waiting session, as confirm-today-test already checks; the rule is the API's, B37)_

## Group 18 — Edit today's meals on Home

Backend acceptance: none (web only: saving a cell and home guests is built,
groups 3 and 4; no API change).
Web acceptance: `web/tests/acceptance/todays-meals-test.ts` › manager changes Maruf's lunch and the home guests from Home ✅ (passed with B70)
(as Hijam on Home on 21 Nov, click Maruf's lunch: the popup shows Own 0 and
Guests 0; Own's plus, then Save, sends one `PUT meal-entries` {Maruf, lunch,
21 Nov, own 0.5, guests 0}; Maruf's lunch, his total and lunch's Cook for
show the answer; click dinner's Home guests, plus, Save: one `PUT meal-days`
{dinner, 21 Nov, 1}, and dinner's Cook for rises by 1; no GET follows
either)

Choices from the sketch: `meals/todays-meals.gts` becomes a class (it keeps
which popup is open); `MealCellDialog` takes `{membership_id, name}` and
`{id, name}`, so both pages use it; a cell keeps its look, as a button with
a focus ring and a 44px target; any session's Home guests opens the whole
day's popup; the owner's and managers' own row opens too; new selectors
`data-test-meal-open` and `data-test-home-guests-open`. The home guests
popup still shows no refusal (as on the grid; left as it is).

### B69 — The owner and managers change today's member meals on Home

- [x] T69.1 web integration — `a manager's member cell opens the meal popup for today with its counts` (Maruf's dinner 1+1 → "Maruf · Dinner · 21 Nov", Own 1, Guests 1; `todays-meals-test.gts`) ✅
- [x] T69.2 web integration — `a member's Today's meals opens nothing` (no `data-test-meal-open`, no `data-test-home-guests-open`; `todays-meals-test.gts`) ✅ (passed at once, the guard came with T69.1; seen failing without it)
- [ ] T69.3 web — Save sends one PUT and Home shows the answer _(the acceptance test; and "a save from the grid changes Home's meals only for today" in services/meals-test)_
- [ ] T69.4 web — a refused save shows the API's message _(the same popup: meal-grid-test's "a refused save shows the API's message in the popup")_
- [ ] T69.5 backend — the owner and managers may change any meal today, closed or confirmed _(unchanged rules, B21, B36 and their tests)_

### B70 — The owner and managers change today's home guests on Home

- [x] T70.1 web integration — `a manager's Home guests cell opens today's home guests popup with each session's count` (lunch 0, dinner 1; `todays-meals-test.gts`) ✅
- [ ] T70.2 web — Save sends one PUT per changed session and Home shows it _(the acceptance test; "saving home guests changes Home's Cook for only for today" in services/meals-test)_

## Group 19 — Home guests in one request

Backend acceptance: `backend/tests/meals/test_api.py` › `test_manager_sets_lunch_and_dinner_home_guests_in_one_request` ✅ (passed with B71)
(as Hijam on 21 Nov, one `PUT meal-days` with lunch 1 and dinner 2 → 200,
both days in the answer in the order sent, the day's Cook for up by 3 and
the month's home guests 3; then dinner turned off, lunch 2 and dinner 1 →
400, and the grid still shows lunch 1)
Web acceptance: `web/tests/acceptance/meal-grid-test.ts` › manager sets two sessions' home guests in one save ✅ (passed with T72.3)
(as Hijam on Meals, 21 Nov's Home guests cell, plus on lunch and dinner,
Save: one `PUT meal-days` {21 Nov, [lunch 1, dinner 1]}; the grid's Home
guests cell and Month row show the answer; no GET follows)

Choices from the sketch: the answer is `list[MealDayOut]` (as confirm's
`days`), each with the day's totals after the save; every session is
checked before any is saved, one commit; `MealDayIn` is removed; the answer
keeps the order sent; nothing changed sends nothing. At Gate 2 the user
also chose T72.4: a refused save shows the API's message.

Changed existing tests (approved 9 Dec 2026): the backend helpers
`home_guests_body` (test_api.py) and `home_guests(flat, n)` (test_service.py)
build `HomeGuestsIn` with one session, and each test takes its one day from
the answer (T17.1–T17.6, T17.8, T17.9, T22.1); T17.11 (the popup) becomes
T72.1; "saving home guests changes Home's Cook for only for today"
(services/meals-test) becomes T72.3; `saveHomeGuestsApi` takes the new body
and answers a list, so the `sent` checks in todays-meals-test.ts and
confirm-meals-test.ts change shape. While building: the contract commit
adapted the web without a behaviour change (one save per session, in the
new body) so the types stayed green; `refuseHomeGuestsApi` is new in
`tests/helpers/meals.ts`.

### B71 — Several sessions' home guests in one request, all or nothing

- [x] T71.1 unit — `test_manager_sets_home_guests_in_several_sessions_in_one_save` (21 Nov, lunch 1 and dinner 2 → both saved; two days in the order sent, each with `cook_for_total` up by 3, `day_home_guests` 3, `home_guests_total` 3) ✅
- [x] T71.2 unit — `test_a_refused_session_saves_no_home_guests` (lunch already 1; lunch 2 with dinner off → 400 `session_off`, lunch still 1, no new `change_log` row) ✅ (passed at once: the checks before any save came with T71.1; seen failing with the check moved into the save loop; breakfast (off) stands in for dinner off)
- [x] T71.3 integration — `test_setting_home_guests_answers_422_for_bad_sessions` (the existing 422 test, parametrised: guests −1 or 1.5, no session, a session twice) ✅
- [ ] T71.4 unit — each session changed gets its own `change_log` row _(the loop saves each with the same code T17.2 tests)_
- [ ] T71.5 integration — 403 for a member, 404 for another home's session _(the existing T22.1 and T17.9, changed to the new body)_

### B72 — The home guests popup sends one request with the changed sessions

- [x] T72.1 web integration — `the home guests popup sends one save with only the sessions changed, and closes` (Breakfast, Lunch, Dinner; + on lunch and dinner → one save with lunch 1 and dinner 2, breakfast not sent; `meal-grid-test.gts`, was T17.11) ✅ (changing one session already passed with the contract's adapter, so the test changes two)
- [x] T72.2 web integration — `Save with nothing changed sends nothing and closes` (`meal-grid-test.gts`) ✅
- [x] T72.3 web unit — `saving home guests shows every answered session in the grid, and on Home only for today` (`services/meals-test.ts`, the changed test) ✅
- [x] T72.4 web integration — `a refused home guests save shows the API's message and stays open` (400 session off; `meal-grid-test.gts`) ✅

## Group 20 — This month is the last

Backend acceptance: `backend/tests/meals/test_api.py` › `test_nothing_is_set_or_planned_after_this_month` ✅ (passed with T74.5)
(on 26 Nov: the grid's `months` is [Nov] and December is 400; Hijam's save
for Maruf on 1 Dec is 400 "Meals can be set up to 30 Nov 2026."; Maruf's
plan to 1 Dec is 400 "Plan from today up to 30 Nov 2026."; a plan to 30 Nov
is 200; the planned list ends at 30 Nov; `GET /meals/today` has `last_day`
30 Nov)
Web acceptance: `web/tests/acceptance/plan-days-test.ts` › a plan stops at the month's end ✅ (passed with T74.8)
(as Maruf on Home on 26 Nov with `last_day` 30 Nov, Plan days: From can't
pass 30 Nov; Next N days at 10 shows 5; Save sends one plan 26–30 Nov)

Choices from the sketch: `last_day` on `GET /meals/today`, the API's limit,
so the rule lives once in `service.py`; Number of days is capped quietly;
the month refusal keeps its message ("from November 2026 to November
2026"); on a month's last day nobody plans the next 1st. At Gate 2 the web
acceptance leaves out the month choice: the grid renders the API's
`months`, so a check would test the mock.

Changed existing tests (approved 9 Dec 2026, "this month is the last"):
backend: the member's meals limit (T74.1), `months_offered` (T73.1), the
grid 400 (T73.2), plan and undo 400 (T74.2, T74.3), the home guests refusal
"after December" (now 1 Dec), December's grid members and the grid 200
(clock at 1 Dec), planned days (the eating run moves to 29–30 Nov); web:
"choosing December" becomes "choosing October", the `mealMonth` default
`months` is `['2026-11-01']`, the services/meals cache test no longer
plans into December, the Plan days dialog fixtures use November runs, and
the `todaysMeals` fixture has `last_day`.

### B73 — The month choice ends at this month

- [x] T73.1 unit — `test_months_offered_run_from_the_first_month_to_this_month` (first month Oct, 21 Nov → [Oct, Nov]; changed) ✅
- [x] T73.2 integration — `test_meal_grid_answers_400_for_a_month_not_offered` (December, October or 15 Nov → 400 "Choose a month from November 2026 to November 2026."; changed) ✅
- [ ] T73.3 web — the month choice shows only this month _(the grid renders the API's `months`, tested in T14; a check here tests the mock)_

### B74 — Meals are set, planned, undone and listed only up to the end of this month

- [x] T74.1 unit — `test_meals_are_set_up_to_the_end_of_this_month_and_no_later` (30 Nov saved; 1 Dec → 400 "Meals can be set up to 30 Nov 2026."; changed) ✅
- [x] T74.2 integration — `test_planning_answers_400_out_of_range` (from 25 Nov, or until 1 Dec → 400 "Plan from today up to 30 Nov 2026."; changed) ✅
- [x] T74.3 integration — `test_undoing_answers_400_out_of_range` (the same for undo; changed) ✅
- [x] T74.4 unit — `test_planned_days_stop_at_the_end_of_this_month` (Maruf's eating lunch on 2 Dec, saved before the change, stays and isn't listed; his 30 Nov lunch is) ✅
- [x] T74.5 unit — `test_todays_meals_have_the_last_day_meals_can_be_set` (21 Nov → `last_day` 30 Nov) ✅
- [ ] T74.6 unit — the grid closes cells after the last day _(an offered month has no day after it; the save refusal is T74.1)_
- [x] T74.7 web integration — `Plan days' From stops at the last day` (`max` is `@lastDay`; `plan-days-dialog-test.gts`) ✅
- [x] T74.8 web integration — `Next N days stop at the last day` (From 28 Nov, last day 30 Nov: 5 typed shows 3, the plan is sent until 30 Nov) ✅
- [ ] T74.9 web — Home passes `last_day` to Plan days _(the web acceptance covers the wiring)_

## Group 21 — A member changes today only

Backend acceptance: `backend/tests/meals/test_api.py` › `test_member_changes_only_todays_meals_directly` ✅ (passed with T76.2)
(Thu 26 Nov at 12:30 in Dhaka, lunch closes at 12:00, as Maruf: today's
dinner 200; today's lunch 400 "Lunch closed at 12:00 pm. Ask the owner or a
manager to change it."; tomorrow's lunch 400 "Plan later days with Plan
days."; November's grid: his `open_days` [26 Nov], Lunch `closed_today`
true, Dinner false; a plan for tomorrow's lunch 200)
Web acceptance: `web/tests/acceptance/meal-grid-test.ts` › member opens only today's open cells ✅ (passed with T76.3)
(as Maruf on Meals, his open day 26 Nov and Lunch closed today: his 26 Nov
dinner cell opens the popup; his 26 Nov lunch and 27 Nov cells are text)

Choices from the sketch: "Plan later days with Plan days." only for a day
after today, before the closing-time and range checks; a past day keeps the
closed message; `GridSessionOut.closed_today` from `is_closed` (never for
the owner and managers); `open_between(viewer, home, today)` replaces
`first_open_day`, a member's is (today, today).

Changed existing tests (approved 9 Dec 2026): Hijam (manager) saves
Maruf's later day in "lives in the home" (before joining, from leaving),
the meal month's entries and totals (tomorrow's dinner), and the save's
column and month totals (tomorrow's lunch); the month-end limit (T74.1) is
Hijam saving for Maruf (renamed `test_meals_are_set_up_to_the_end_of_this_month_and_no_later`); "a member's open days are their own from today"
becomes T76.1; web `GridSession` fixtures get `closed_today: false`.

### B75 — A member's save for any day but today is refused

- [x] T75.1 unit — `test_member_cant_set_meals_for_a_later_day` (21 Nov: Maruf's lunch on 22 Nov → 400 "Plan later days with Plan days.") ✅
- [x] T75.2 unit — `test_a_members_past_day_still_says_the_session_closed` (Maruf's lunch on 20 Nov → 400 "Lunch closed at 12:00 pm. Ask the owner or a manager to change it.") ✅ (passed at once: it pins a past day's message; seen failing with the rule as "any day but today")
- [ ] T75.3 unit — the owner and managers still set later days _(the changed tests save Maruf's later days as Hijam, T74.1 too)_
- [ ] T75.4 integration — `PUT /meal-entries` 400 for tomorrow _(the acceptance test covers it through the API)_

### B76 — On the grid a member's own cells open only for today, in a session not closed or confirmed for them

- [x] T76.1 unit — `test_a_members_open_days_are_their_own_today_only` (21 Nov: Maruf's open days [21 Nov], nobody else's open to him; changed) ✅
- [x] T76.2 unit — `test_grid_sessions_say_which_have_closed_today_for_the_viewer` (12:30: Maruf sees Lunch closed, Dinner not; Hijam neither) ✅
- [x] T76.3 web integration — `a session closed today for the viewer doesn't open` (`meal-grid-test.gts`: open day today, Lunch `closed_today` → the Lunch cell is text, Dinner opens) ✅
- [ ] T76.4 web — a member's other days stay shut _(from `open_days`, covered by T15's tests)_

## Group 22 — Plan days on Meals, for others too

Backend acceptance: `backend/tests/meals/test_api.py` › `test_manager_plans_not_eating_for_chosen_members` ✅ (passed with T79.1)
(Thu 26 Nov 10:00 in Dhaka, today's lunch confirmed by Hijam: Hijam plans
not eating 26–28 Nov, lunch and dinner, for Maruf and Rabbi → 200, 10
saved, today's lunch skipped twice as `confirmed` with each member's id;
`today` has both members' dinner 0 and totals, dinner's Cook for and the
day's; then Maruf with `membership_ids` [Rabbi] → 403)
Web acceptance: `web/tests/acceptance/plan-days-test.ts` › manager plans for chosen members from Meals ✅ (passed with T80.2 and the Planned re-read only with Me)
(as Hijam on Meals on 26 Nov: Plan days, Chosen members, tick Maruf and
Rabbi, Not eating, Next 3 days, Save → one plan with both ids; the popup
stays open with "Skipped: Maruf, Lunch, 26 Nov, confirmed · Rabbi Hasan,
Lunch, 26 Nov, confirmed"; no Planned list; the grid shows ✗ for both,
read again once; no GET of today)

Choices from the sketch: the `confirmed` reason for everyone (`locked` now
means closed for the planner); Chosen members are the members living there
today (today's meals), not "today to the month's end"; the grid on screen
is read again once after a plan (B80's "nothing read again" is reworded in
group 23); members are locked in sorted id order; `TodayChangeOut` holds
`members` and the day's Cook for once; Home's popup gets Whose meals too.

Changed existing tests (approved 9 Dec 2026 and at the sketch): Confirm…
goes: `confirm-range-test.gts` deleted, `confirm-meals-test.ts` › "manager
confirms a range and undoes dinner" deleted (the Today card's Undo stays
tested in `today-card-test.gts`), the e2e journey's Confirm… step becomes
Confirm today's meals plus the grid's per-session Confirm (run in group
23); the plan answer's `today` shape: backend tests reading `today.meals`
or `member_total`, and the web `todayChange` helper behind `planMealsApi`
and `undoMealsApi`; `LOCKED` → `CONFIRMED` in
`test_a_meal_that_cant_change_is_skipped_with_why[confirmed]` and the undo
twin's confirmed case. While building: "a plan marks stale only its months' grids"
expects the grid on screen read at once (choice 3), and the plan test
helper `todayChange` answers each named member.

### B77 — Meals has Plan days at the top right; Confirm… is gone

- [x] T77.1 web acceptance level — `Meals shows Plan days to everyone and Confirm today's meals to the owner and managers, with no Confirm…` (`meal-grid-test.ts`; as a member and as a manager) ✅
- [ ] T77.2 web — Plan days on Meals opens Home's popup _(the web acceptance opens it and plans from Meals)_

### B78 — The owner or a manager plans for themselves, everyone or chosen members; skips listed with the member

- [x] T78.1 unit — `test_manager_plans_for_chosen_members_as_their_own_plans` (21 Nov: Hijam plans eating lunch 22 Nov for Maruf and Rabbi → each a marked entry of their own default; history's editor is Hijam) ✅
- [x] T78.2 unit — `test_the_closing_time_never_stops_the_owner_and_managers_plans` (12:30: Hijam plans today's lunch for Maruf → saved) ✅
- [x] T78.3 unit — `test_a_plan_skips_a_confirmed_session_for_everyone` (lunch confirmed; Hijam plans today's lunch for himself and Maruf → both skipped `confirmed`, each with its member) ✅
- [x] T78.4 unit — `test_a_plan_for_others_skips_days_the_member_doesnt_live_there` (Maruf's stay ends 22 Nov; Hijam plans 21–22 Nov lunch for him → 22 Nov skipped `outside_stay` with Maruf's id) ✅ (passed at once: the stay was already the member's; seen failing with the planner's stay)
- [x] T78.5 unit — `test_a_plan_for_others_answers_each_changed_members_today` (Hijam plans today's dinner for Maruf and Rabbi → `today.members` both, each with dinner and total; Cook for once) ✅
- [ ] T78.6 unit — no `membership_ids` plans mine _(every existing plan test sends none)_
- [ ] T78.7 — two plans lock members in the same order _(concurrency isn't reliably testable in a rolled-back transaction; noted in code)_
- [x] T78.8 web integration — `Whose meals shows only for the owner and managers` (`plan-days-dialog-test.gts`) ✅
- [x] T78.9 web integration — `Everyone sends every member's id; Chosen members sends the ticked ones, Save off until one is ticked` ✅
- [x] T78.10 web unit — `planDoneText names the member of a plan for others, and a confirmed skip reads "confirmed"` (`utils/meals-test.ts`) ✅

### B79 — A member naming anyone but themselves is 403; another home's member 404; an empty or repeated list 422

- [x] T79.1 integration — `test_planning_for_another_member_answers_403_for_a_member` (Maruf names [Rabbi] or [Maruf, Rabbi] → 403; [Maruf] → 200) ✅
- [x] T79.2 integration — `test_planning_answers_404_for_another_homes_member` ✅ (passed at once: `get_member` is home-scoped; seen failing with an unscoped lookup)
- [x] T79.3 integration — `test_planning_answers_422_for_an_empty_or_repeated_member_list` ✅

### B80 — With Everyone or Chosen members the Planned list hides; the answer updates Home for every member changed

- [x] T80.1 web integration — `with Everyone or Chosen members the Planned list hides` (`plan-days-dialog-test.gts`) ✅
- [x] T80.2 web unit — `a plan for others shows each changed member's today on Home, and reads only the grid on screen again` (`services/meals-test.ts`) ✅

## Group 23 — Later days count only what was planned

Backend acceptance: `backend/tests/meals/test_api.py` › `test_later_days_count_only_planned_meals` ✅ (passed with T81.5)
(home default lunch 1; at 10:00 on 21 Nov the grid has Maruf's 20 and 21 Nov
lunch as 1 · default and no entry for 22 Nov; Maruf plans eating 23 Nov → 1;
day totals 22 Nov 0 and 23 Nov 1; the next day, 22 Nov, the grid has 22 Nov
lunch as 1 · default)
Web acceptance: none (the grid already shows a cell with no entry as 0).

Dates follow the meals tests' clock (21 Nov), not the 26 Nov of `plan.md`.

Choices from the sketch: `meals_between`, `meals_on` and `meal_on` take the
home's `today` (required, no default); `entry_out`, `pending_requests` and
`request_out` take `now`; undo on a later day with guest meals puts own back
to 0, not the default.

Changed existing tests (approved 9 Dec 2026):

- `test_defaults.py` › `test_the_grid_shows_defaults_and_counts_them`: 30
  default lunches → 21 (1–21 Nov); column and month 21.
- `test_defaults.py` › `test_a_saves_answer_counts_defaults_in_its_totals`:
  November total 31 → 22.
- `test_defaults.py` › `test_a_default_counts_only_on_dates_the_member_lives_here`:
  Nadia's defaults 15–21 Nov, not 15–30.
- `test_defaults.py` › `test_changing_a_default_later_never_moves_a_confirmed_day`:
  the clock moves to 22 Nov before the grid is read (today's confirmed 1
  stays, 22 Nov is 2).
- `test_eating.py` › `test_undo_puts_every_meal_asked_back_to_the_default`:
  21 Nov's two meals back to the default 1; 22 Nov's two have no meal (0).
- Signature only: `test_eating.py` (`meal_on` gets today), `test_service.py`
  › `test_staff_see_every_open_request_and_a_member_only_theirs` and
  `test_another_homes_requests_are_never_listed` (`pending_requests` gets now).

### B81 — A default counts only on today and earlier unconfirmed days

- [x] T81.1 unit — `test_the_grid_counts_no_default_on_a_later_day` ✅ (21 Nov,
  home default lunch 1: no entry on 22–30 Nov; 22 Nov's day total 0; Maruf's
  lunch column and the month count 1–21 only)
- [x] T81.2 unit — `test_a_later_days_save_counts_only_planned_meals` ✅ (Hijam,
  a manager, sets his dinner 1 on 25 Nov → the answer's day total 1, month total counts no
  default after 21 Nov)
- [x] T81.3 unit — `test_a_later_days_default_counts_once_it_is_today` ✅
  (clock moved to 22 Nov → 22 Nov lunch 1 · default, in the totals)
- [x] T81.4 unit — `test_home_guests_on_a_later_day_cook_for_counts_no_default` ✅
  (Hijam sets 2 home guests for lunch on 25 Nov → Cook for 2, not 2 + defaults)
- [x] T81.5 unit — `test_undo_on_a_later_day_with_guest_meals_puts_own_to_0` ✅
  (Maruf has own 1 + 1 guest on 23 Nov, undoes it → own 0, guests 1)
- [ ] T81.6 unit — clearing a later day's plan leaves 0 _(the changed undo
  test above shows 22 Nov with no meal)_
- [ ] T81.7 unit — change requests and confirm _(never for a later day: they
  only get the argument)_
- [ ] T81.8 web — _(no web change; the grid already shows a missing cell as 0;
  no calculation is tested on the web)_
- [ ] 403 / 404 / 422 — _(no new endpoint or input)_

## Group 24 — The grid after a plan, with nothing read again

Backend acceptance: `backend/tests/meals/test_api.py` › `test_plan_and_undo_answer_the_grid_change` ✅ (passed with T82.2)
(home default lunch 1; at 10:00 on 21 Nov Hijam plans Maruf eating 2 at
lunch on 22–23 Nov → `month` is November with both cells 2, marked; day
totals 22 and 23 Nov 2; Maruf's lunch column 25; the month's total 67; then
Maruf undoes 23 Nov → that cell 0, unmarked, not a default; 23 Nov's total
0, his column 23, the month 65)
Web acceptance: `web/tests/acceptance/plan-days-test.ts` › a plan updates the grid with nothing read again ✅ (passed with T82.5)
(as Hijam on Meals: Plan days, Chosen members, Maruf, Not eating, Next 2
days, Save → Maruf's lunch cells show ✗ and the answer's day totals and
Month row; the requests after the grid's read are the one POST)

Dates follow the meals tests' clock (21 Nov), not the 26 Nov of `plan.md`;
the acceptance plans eating 2, not "not eating", so the totals are not all 0.

Choices from the sketch: a cell left with nothing to count is sent as a zero
cell (own 0, not marked, not a default); only the changed day and column
totals are sent, and the month's total; `gridWithSaved` is built on
`gridWithChange`.

Changed existing tests (approved 9 Dec 2026 and at the sketch), each now
expecting no GET of the grid after a plan or an undo:

- `meals-test.ts` › "a plan marks stale only its months' grids" → T82.5.
- `meals-test.ts` › "a plan shows its answer on Home, and the grid is read
  again".
- `meals-test.ts` › "a plan for others shows each changed member's today on
  Home, and reads only the grid on screen again".
- `meals-test.ts` › "an undo shows the default on Home, and only its month's
  grid is read again" → T82.6.
- `plan-days-test.ts` › "manager plans for chosen members from Meals" (no
  read again).
- MSW `planMealsApi` / `undoMealsApi` answer `month` (null unless given).

### B82 — A plan's and an undo's answer give the grid change; the web applies it

- [x] T82.1 unit — `test_a_plans_answer_gives_the_grid_cells_it_changed_with_totals` ✅
  (home default lunch 1; Maruf says not eating lunch on 21 and 22 Nov →
  cells 0 marked on both; day totals 21 Nov 2 and 22 Nov 0; his lunch column
  20; the month 62)
- [x] T82.2 unit — `test_an_undos_answer_gives_each_cell_as_it_now_counts` ✅
  (then he undoes both → 21 Nov 1, a default; 22 Nov 0, not a default; day
  totals 3 and 0; column 21; the month 63)
- [x] T82.3 unit — `test_a_plan_that_saves_nothing_answers_no_grid_change` ✅
  (lunch confirmed today, Maruf plans not eating today → skipped, `month`
  None)
- [ ] T82.4 unit — skipped meals are not among the cells _(T82.3 has no
  cells at all when every meal is skipped)_
- [x] T82.5 web unit — `a plan's answer shows in the cached grid, with nothing read again` ✅
  (`meals-test.ts`; November read as this month and by name, October too;
  a plan for 28–30 Nov → re-showing every month sends only the POST; the
  cells, day totals, Month row and total are the answer's)
- [x] T82.6 web unit — `an undo shows the default on Home and in its grid, with nothing read again` ✅
  (`meals-test.ts`)
- [ ] T82.7 web — an answer with no `month` leaves the grid _("a plan that
  changed nothing today leaves Home's meals and reads nothing" answers
  `month` null)_
- [ ] 403 / 404 / 422 — _(no new input; plan and undo keep their errors)_

## Group 25 — Plans of others in Plan days

Backend acceptance: `backend/tests/meals/test_api.py` › `test_manager_sees_and_clears_a_members_plan` ✅ (passed with the undo 403 in the router)
(at 10:00 on 21 Nov Maruf plans not eating lunch 22–23 Nov and Hijam plans
eating lunch 22 Nov; Hijam's `GET /meal-entries/planned` has both runs, each
with its `membership_id` and an id starting with it; Hijam undoes Maruf's
run with `membership_ids` [Maruf] → 2 saved; Maruf's list is then empty and
never had Hijam's run; Maruf undoing with [Rabbi] → 403)
Web acceptance: `web/tests/acceptance/plan-days-test.ts` › manager clears a member's plan from Meals ✅ (passed with T84.7)
(as Hijam on Meals: Plan days, Everyone → "Maruf" heads his ✗ run; Clear →
one undo with `membership_ids` [Maruf], and the run leaves the list)

Dates follow the meals tests' clock (21 Nov), not the 27 Nov of `plan.md`.

Choices from the sketch: staff read the home's answered entries (not only
members living there today); the web groups runs under members in
`@members`; `members_of` locks members in sorted order for plan and undo;
Clear sends ids only for another member's run; Edit on another member's run
picks Chosen members with only them ticked.

Changed existing tests (approved 9 Dec 2026 and at the sketch):

- `test_api.py` › `test_member_sees_and_clears_planned_days`: run ids start
  with Maruf's id.
- `test_eating.py` › `test_runs_join_consecutive_days_with_the_same_answer`
  and the other planned tests: `runs_of` takes the member.
- `plan-days-dialog-test.gts` › "with Everyone or Chosen members the Planned
  list hides" → T83.4.
- `plan-days-test.ts` › "manager plans for chosen members from Meals": the
  Planned list now shows with Chosen members, and is read again after the
  plan with skips (T83.5).
- `plannedRun(...)` and the run ids in web tests gain the member.

### B83 — Staff get every member's planned runs; Plan days lists them by Whose meals

- [x] T83.1 unit — `test_staff_get_every_members_planned_runs_with_their_member` ✅
  (Maruf not eating lunch 22–23 Nov, Rabbi eating 22 Nov → Hijam's list
  has both runs, Maruf's and Rabbi's ids, each run id starting with it)
- [ ] T83.2 unit — a member gets only their own _(the existing
  `test_planned_meals_are_mine_answered_from_today` has Rabbi's answer and
  keeps checking Maruf's list holds only his)_
- [x] T83.3 unit — `test_staff_never_see_another_homes_plans` ✅ (Karim in
  "Old Fort" planned 22 Nov → not in Hijam's list)
- [x] T83.4 web integration — `the Planned list follows Whose meals: mine, everyone's under their names, or the chosen members'` ✅
  (`plan-days-dialog-test.gts`)
- [x] T83.5 web integration — `after a plan for others that keeps the popup open, the list is read again` ✅
  (`plan-days-dialog-test.gts`)

### B84 — The owner or a manager edits and clears a member's run; undo names members

- [x] T84.1 unit — `test_manager_undoes_a_members_meals_with_history` ✅
  (Maruf not eating lunch 22 Nov; Hijam undoes it for Maruf → no entry;
  the history's delete is by Hijam)
- [ ] T84.2 api — a member naming another → 403 _(in the backend
  acceptance)_
- [x] T84.3 api — `test_undoing_answers_404_for_another_homes_member` ✅
- [x] T84.4 api — `test_undoing_answers_422_for_a_bad_member_list` ✅
  (parametrised: empty list, a member twice)
- [ ] T84.5 unit — a confirmed session is skipped when staff undo for a
  member _(`skip_reason` is shared with plan; B78's tests cover it)_
- [x] T84.6 web integration — `Edit on a member's run picks Chosen members with only them ticked and fills the form` ✅
- [x] T84.7 web integration — `Clear on a member's run sends one undo naming them` ✅

## Group 26 — Smaller answers

Backend acceptance: `backend/tests/meals/test_api.py` › `test_large_answers_are_compressed` ✅ (passed with GZipMiddleware)
(Maruf logged in reads November's grid with `Accept-Encoding: gzip` →
`Content-Encoding: gzip`; `GET /api/v1/health` with the same header → no
`Content-Encoding`)
Web acceptance: none (the browser decompresses it; no web change).

Choices from the sketch: `GZipMiddleware` with `minimum_size=1000` and the
default level, added last in `create_app()` so it wraps every answer.

### B85 — Answers over about 1 KB are compressed for a client that accepts it

- [ ] T85.1 api — an answer over 1 KB is compressed, one under isn't _(the
  backend acceptance has both)_
- [ ] T85.2 api — a client that doesn't accept gzip gets it plain
  _(Starlette's own behaviour, not Colivo's)_
- [ ] 403 / 404 / 422 — _(no endpoint or input)_

## Group 27 — Earlier days and a wider grid

Backend acceptance: none (the API already takes a request for any locked
date, B40).
Web acceptance: `web/tests/acceptance/meal-requests-test.ts` › member asks
to change an earlier day from the grid (as Maruf on 21 Nov, Meals: his
20 Nov lunch cell opens Ask to change; own 0 → 1, Send → one
`POST /meal-change-requests` for 20 Nov lunch; the cell reads "Asked" and
doesn't open; no GET follows).

Choices from the sketch: Meals passes `@askerId` (today's
`my_membership_id`) to the grid only for a member; earlier months ask too
(no month close until Phase 6); the grid shows only "Asked" (Approved and
Declined stay on Home, today only); the shell finds Meals by its route
name.

Tests that change: none. The shared MSW setup (`newHomeSetup`) already
answers `GET /meal-change-requests`, so no member test needed a handler.

### B86 — A member asks to change an earlier day from its grid cell

- [x] T86.1 unit — `test_member_asks_to_change_an_earlier_day` ✅ (at 10:00
  on 21 Nov, Maruf's request for 20 Nov lunch is pending; passed at once,
  checked by refusing dates before today)
- [x] T86.2 web integration — Maruf's own 20 Nov lunch and today's closed
  lunch open Ask to change for that date; Send sends one request
  `{meal_session_id, served_on, own, guests}` ✅
- [x] T86.3 web integration — Rabbi's earlier cell, Maruf's 22 Nov cell, a
  day before his stay, a dinner that is off and every cell for the owner
  or a manager don't ask ✅ (passed at once after T86.2;
  checked by dropping each of the four conditions in turn)
- [x] T86.4 web integration — a cell with Maruf's open request reads
  "Asked" and doesn't open ✅
- [ ] T86.5 web unit — after Send the cell reads "Asked" with no GET _(the
  web acceptance shows it)_
- [ ] T86.6 web integration — a refusal shows in the popup _(T40.14 tests
  the popup)_
- [ ] 403 / 404 / 422 — _(no new endpoint or input; B42's tests stand)_

### B87 — Meals uses the whole width beside the sidebar

- [x] T87.1 web application — on Meals the page frame has no width cap;
  Home keeps 1180 px ✅

## Group 28 — Requests reach the owner and managers

Backend acceptance: none (no API change).
Web acceptance: `web/tests/acceptance/meal-requests-test.ts` › manager
sees a new request on Home (a manager opens Home: "All caught up"; Maruf
asks meanwhile; the manager opens Meals and comes back to Home → a fresh
`GET /meal-change-requests` each time; Needs you reads 1 with "Maruf ·
Lunch, 20 Nov · 0 → 1"; Approve → one approve, and "All caught up"
again).

Choices from the sketch: the list read uses WarpDrive's `reload` (still
cached, so a decision or an ask updates it); `change-requests.gts` takes
its title (Change requests on Meals, Needs you on Home) and shows the
number waiting; the side cards wrap from the grid's own width (its basis
is its table's width).

Tests that change (B88's fresh read, approved with the plan on 10 Dec
2026): "after changing my lunch on Home, the grid shows it" and "owner
turns breakfast on and it appears on the grid" list one more
`GET meal-change-requests` when Meals opens again; "each screen reads
its data once" (cache) lists Home's `meal-change-requests` read.

Answer to the user's second report: a day outside a member's stay ("—")
stays unaskable; the server refuses a meal there (B13, T40.8).

### B88 — The open change requests are read fresh every time

- [x] T88.1 web unit — reading the requests twice within a minute sends
  two `GET /meal-change-requests`, and the second answer is shown ✅
- [ ] T88.2 web — Home and Meals each read them _(the web acceptance shows
  both)_

### B89 — Needs you on Home for the owner and managers

- [x] T89.1 web integration — the owner's Home with two open requests shows
  Needs you, "2", both requests, and no "All caught up" ✅
- [x] T89.2 web integration — the owner's Home with none, and a member's
  Home, show "All caught up" and no Needs you ✅ (passed at once: today's
  behaviour, kept as the guard for B89's condition; checked by showing
  Needs you for members too)
- [x] T89.3 web integration — the Change requests card shows the number
  waiting beside its title ✅
- [ ] T89.4 web — Approve and Decline from Needs you _(T41.10 and T41.11
  test the card; the web acceptance approves from Home)_

### B90 — The side cards go under the grid when it doesn't fit beside them

- [x] T90.1 web integration — Meals with a grid wider than the row puts
  the side cards under it; with a narrow grid they stay beside it ✅

## Group 29 — A day outside the stay says why

Backend acceptance: none (no API change).
Web acceptance: none of its own; T91.1 covers the whole behaviour (one
press on one cell).

Choices from the sketch: the "—" cell is a button with a native popover
(`popovertarget`), so a tap on a phone shows it too, with no script.

### B91 — Pressing a "—" cell says why it can't change

- [x] T91.1 web integration — pressing Maruf's "—" on 2 Dec shows "Maruf
  didn't live here on 2 Dec", and no meal or request popup opens ✅ (tested
  on 9 Nov, the fixture's day before Maruf moved in)
- [ ] T91.2 web — the same for the owner, a manager and a member _(the
  note doesn't depend on who looks; T86.3 and T15.2 show the cell never
  opens for anyone)_

## Group 30 — Ask again after any answer

Backend acceptance: none (no API change). Web acceptance: none of its
own; T92.1 and T92.2 cover it.

Tests that change (asked for by the user on 10 Dec 2026): T41.13, "a
decided request shows Approved, or Declined with Ask to change", now shows
Ask to change after Approved too.

### B92 — After an approval or a decline the member can ask again

- [x] T92.1 unit — `test_member_asks_again_after_an_approval` (Maruf's
  lunch request approved; he asks again → pending) ✅ (passed at once:
  the API already allowed it; checked by counting approved requests as
  open)
- [x] T92.2 web integration — T41.13 changed: "Approved" and "Declined"
  both show Ask to change ✅
