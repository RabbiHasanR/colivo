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

- [x] T5.1 unit — `test_member_cant_change_a_day_that_has_ended` ✅
- [x] T5.2 unit — `test_the_day_ends_at_midnight_in_the_homes_time_zone` ✅ (passed at once after T5.1; checked it fails on the UTC date)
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
