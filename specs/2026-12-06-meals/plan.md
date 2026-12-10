# Phase 3 — Meals and Cost per Meal: Plan

Branch: `phase-3-meals`, from `main` after Phase 2's merge, pushed early
with a draft pull request.

Each group is built with `/tdd` as in
[testing-workflow.md → Build time](../testing-workflow.md#build-time-tdd-one-planmd-group-per-run):
Gate 2 on `tests.md`, then backend → contract → web, one test at a time.
Group 1 is groundwork (no **Behaviours:** line): no tests, one commit, then
stop for review.

Per-behaviour gate: `make test-fast`, `make lint` and `make format-check`
green, then a conventional commit (e.g. `feat(meals): log my own meals for
today`, `feat(web): change my meals from Home`) with no Co-Authored-By or
AI attribution lines.

## 1. Groundwork

Docs and an empty module. Commit: `chore: add phase 3 groundwork`.

- Fetch current docs with `ctx7`, at the installed versions: SQLAlchemy and
  SQLModel (`insert … on_conflict_do_update` on PostgreSQL, `Numeric(2, 1)`),
  Pydantic (`Decimal` with `multiple_of` and `ge`), Alembic (recreating a
  CHECK, inserting rows in a migration), Python `zoneinfo`, Ember (query
  params on a route), WarpDrive (request builders, cache), MSW, Playwright.
- `backend/app/modules/meals/` with empty `models.py`, `schemas.py`,
  `service.py`, `router.py`, registered in `backend/app/api/api_v1.py`
  (tag "Meals").
- `specs/tech-stack.md` Project conventions: add `meals` to the module list.
- No new setting, env var, dependency or Compose change.
- Check: `make test-fast`, `make lint`, `make format-check` still green.

## 2. Log my meals today (slice 1)

- **Behaviours:** B1–B11 (B1's weights come with group 4's table).
- **Acceptance:**
  - Backend: `backend/tests/meals/test_api.py::test_member_logs_todays_meals_and_sees_cook_for`.
  - Web: `web/tests/acceptance/todays-meals-test.ts` › member sets their
    lunch on Home and sees Cook for.
- **Tables:** `meal_session`, `meal_entry`; `change_log` entity values
  `meal_session`, `meal_entry`, as in
  [data-model.md](../data-model.md#meal_session-phase-3-planned); migration
  `backend/alembic/versions/<rev>_meal_entries.py`, which adds the three
  sessions to every home.

### Backend

- `backend/app/modules/meals/models.py`: `MealSession`, `MealEntry`,
  `MealSessionKind` `StrEnum`; model imports in `backend/alembic/env.py`;
  the group's migration. `backend/app/modules/history/models.py`: the new
  `ChangeEntity` values.
- `backend/app/modules/meals/service.py`:
  - `add_meal_sessions(session, home)`, called from `sign_up` in
    `backend/app/modules/accounts/service.py` next to `add_starting_bills`;
  - `today_for(home)` from `home.time_zone`;
  - `save_meal_entry(...)`: the stay check (`membership_period` on the
    date), the date limits, the session on, the member lock (today or
    later); one upsert and its `record_change`;
  - `todays_meals(home, me)`: members living there today, their meals per
    session, Cook for, and `me` with `can_change`.
  - Constants: `MEAL_LOCKED`, `OUTSIDE_STAY`, `OUT_OF_RANGE`, `SESSION_OFF`.
- `backend/app/modules/meals/schemas.py`: `MealEntryIn` (`own` in 0, 0.5,
  1; `guests` ≥ 0, `multiple_of=0.5`), `MealEntryOut`, `TodaysMealsOut`.
- `backend/app/modules/meals/router.py`: `GET /meals/today`,
  `PUT /meal-entries` (a member only for themselves: 403 in the router).
- Tests: `backend/tests/meals/{test_service,test_api}.py`;
  `backend/tests/conftest.py` gains a home with sessions and three members
  living there; `backend/tests/accounts/test_service.py` (sign-up adds the
  sessions).

### Contract

- `make api-export` → `api/openapi.json`; `make api-types`. Commit
  `chore(api): add today's meals`.

### Web

- `web/app/data/builders/meals.ts`; `web/app/data/schemas.ts` (today's
  meals); `web/app/services/meals.ts`; `web/app/utils/meals.ts` (steps,
  "1+1", totals shown).
- `web/app/routes/authenticated/index.ts` reads today's meals;
  `web/app/templates/authenticated/index.gts` replaces the Today's meals
  empty state once two people live there.
- `web/app/components/meals/`: `meal-stepper.gts` (− value +, half steps,
  saves after a short pause), `my-meals-today.gts`, `todays-meals.gts`
  (the table with Cook for).
- Tests: `web/tests/unit/utils/meals-test.ts`,
  `web/tests/integration/components/meals/{meal-stepper,my-meals-today,todays-meals}-test.gts`,
  the acceptance test; MSW handlers in `web/tests/helpers/`.

## 3. Meal grid (slice 2)

- **Behaviours:** B12–B16.
- **Acceptance:**
  - Backend: `backend/tests/meals/test_api.py::test_manager_changes_a_members_meals_on_the_grid`.
  - Web: `web/tests/acceptance/meal-grid-test.ts` › manager changes a
    member's past meals from the grid.
- **Tables:** none; no migration.

### Backend

- `backend/app/modules/meals/service.py`: `meal_month(home, month)` (members
  with a stay that month, sessions on or with meals, entries, day totals,
  member totals, `months`, `last_day`); the owner and manager limits in
  `save_meal_entry`.
- `backend/app/modules/meals/schemas.py`: `MealMonthOut`.
- `backend/app/modules/meals/router.py`: `GET /meals?month=YYYY-MM`.
- Tests: `backend/tests/meals/{test_service,test_api}.py`.

### Contract

- `make api-export api-types`. Commit `chore(api): add the meal grid`.

### Web

- `web/app/router.ts`: `meals` under `authenticated`, with a `month` query
  param; `web/app/routes/authenticated/meals.ts`;
  `web/app/templates/authenticated/meals.gts`.
- `web/app/components/meals/`: `meal-grid.gts` (the table, scrolling in its
  own box), `meal-cell-dialog.gts` (Own and Guests steppers, Save),
  `month-choice.gts`.
- `web/app/components/layout/app-shell.gts`: **Meals** in the sidebar.
- Tests: `web/tests/integration/components/meals/{meal-grid,meal-cell-dialog}-test.gts`,
  the acceptance test.

## 4. Home guests, confirmation and billable meals (slice 3)

- **Behaviours:** B17–B25 (and B1's weights).
- **Acceptance:**
  - Backend: `backend/tests/meals/test_api.py::test_manager_confirms_a_session_and_its_meals_count`.
  - Web: `web/tests/acceptance/confirm-meals-test.ts` › manager adds a home
    guest, confirms dinner, and members can't change it.
- **Tables:** `meal_session_day`, `meal_session_weight`; `change_log`
  entity value `meal_session_day`; migration
  `backend/alembic/versions/<rev>_meal_confirmation.py`, which adds the
  weights from each home's first month.

### Backend

- `backend/app/modules/meals/models.py`: `MealSessionDay`,
  `MealSessionWeight`; the migration; `add_meal_sessions` adds the weights.
- `backend/app/modules/meals/service.py`:
  - `save_home_guests(...)`, `confirm_days(...)` (not before the date; a
    confirmed one is left as it is), each with `record_change`;
  - the member lock in `save_meal_entry` gains "session confirmed";
  - `weight_for(session, month)`; `billable_meals(home, month)` per member
    and in total; `cost_per_meal(groceries, meals)` (0 with no meals, full
    precision); `todays_meals` and `meal_month` gain home guests,
    confirmation and billable meals; `cost_per_meal` is `None` until
    Phase 4 passes groceries.
  - Constant: `TOO_EARLY`.
- `backend/app/modules/meals/schemas.py`: `MealDayIn`, `MealDayOut`,
  `ConfirmDaysIn`.
- `backend/app/modules/meals/router.py`: `PUT /meal-days`,
  `POST /meal-days/confirm` (owner and managers).
- Tests: `backend/tests/meals/{test_service,test_api}.py`, the October 2026
  check (B24) in `test_service.py` with the grocery total passed in.

### Contract

- `make api-export api-types`. Commit
  `chore(api): add home guests and meal confirmation`.

### Web

- `web/app/data/builders/meals.ts` and `web/app/services/meals.ts`: home
  guests and confirm.
- `web/app/components/meals/`: `home-guests-dialog.gts`,
  `confirm-button.gts`; `meal-grid.gts` gains the Home guests and
  Confirmed columns and **Confirm today's meals**; a `today-card.gts` (the
  sessions with their status, Confirm, + Add a home guest); `by-member.gts`;
  `cost-card.gts` ("—" until Phase 4); `todays-meals.gts` gains Home guests
  and the status line; `my-meals-today.gts` shows the locked sentence.
- Tests: `web/tests/integration/components/meals/{home-guests-dialog,confirm-button,by-member,my-meals-today}-test.gts`,
  the acceptance test.

## 5. Meal sessions on Home rules (slice 4)

- **Behaviours:** B26–B31.
- **Acceptance:**
  - Backend: `backend/tests/meals/test_api.py::test_owner_turns_breakfast_on_at_half_a_meal`.
  - Web: `web/tests/acceptance/meal-sessions-test.ts` › owner turns
    breakfast on and it appears on the grid.
- **Tables:** none; no migration.
- **End-to-end:** `web/e2e/meals.spec.ts`, the phase's journey against the
  real backend: the owner turns breakfast on, a member logs meals and a
  guest, a manager adds a home guest and confirms today, the member can't
  change a confirmed session, and the grid's billable meals match.

### Backend

- `backend/app/modules/meals/service.py`: `list_meal_sessions(home)`,
  `save_meal_sessions(...)` (at least one on; a weight change writes or
  updates this month's `meal_session_weight` row; `record_change`).
  Constant: `NO_SESSION_ON`.
- `backend/app/modules/meals/schemas.py`: `MealSessionIn` (`weight` in 0.5,
  1), `MealSessionOut`.
- `backend/app/modules/meals/router.py`: `GET /meal-sessions`,
  `PUT /meal-sessions` (owner, `OwnerDep`).
- Tests: `backend/tests/meals/{test_service,test_api}.py`.

### Contract

- `make api-export api-types`. Commit `chore(api): add meal sessions`.

### Web

- `web/app/data/builders/meals.ts`, `web/app/services/meals.ts`: sessions.
- `web/app/components/settings/meal-sessions-card.gts` (toggles, Breakfast
  counts as, Save sessions; text for managers and members), on
  `web/app/components/settings/home-rules-page.gts`. A save marks today's
  meals and the grid stale.
- Tests: `web/tests/integration/components/settings/meal-sessions-card-test.gts`,
  the acceptance test, `web/e2e/meals.spec.ts`; `make web-screens` gains
  the meal grid and Home with meals.

## 6. Sessions by the owner or a manager, with closing times (from use)

Groups 6–11 were agreed on 7 Dec 2026 after using groups 1–5 (second Gate
0 in [requirements.md](requirements.md#data-model-changes)). Each follows
the same build order; each web half keeps the screens agreed at Gate 1.

- **Behaviours:** B32–B34 (changes B26, B28–B30).
- **Acceptance:**
  - Backend: `backend/tests/meals/test_api.py::test_manager_sets_lunch_to_close_at_noon_thirty`.
  - Web: `web/tests/acceptance/meal-sessions-test.ts` › manager changes a
    closing time and a weight.
- **Tables:** `meal_session.closes_at`; `meal_session_weight.weight`
  above 0 to 10. Migration `<rev>_session_closing_times.py`.

- **Backend:** `service.py`: `save_meal_sessions` takes the owner or a
  manager, `closes_at` and any weight; `STARTING_SESSIONS` gains closing
  times. `schemas.py`: `MealSessionIn`/`Out` with `closes_at`; today's
  meals send each session's `closes_at`. `router.py`: `PUT /meal-sessions`
  uses `OwnerOrManagerDep`.
- **Contract:** `make api-export api-types`.
- **Web:** `settings/meal-sessions-card.gts`: a row per session with On,
  counts as and closes at; managers change it. My meals today and Today's
  meals show "closes 12:00 pm".

## 7. Own meals in any number

- **Behaviours:** B35 (changes B2, B4).
- **Acceptance:** backend `test_member_logs_two_own_lunches`; web
  `web/tests/acceptance/todays-meals-test.ts` › member logs two own lunches.
- **Tables:** `meal_entry.own` numeric(3,1), 0 to 10. Migration
  `<rev>_own_meals.py`.

- **Backend:** `MealEntryIn.own` 0 to 10 in half steps.
- **Web:** `utils/meals.ts` `stepped(…, most)` with 10 for own meals; My
  meals today and the cell popup.

## 8. Confirming a range, undo, and the lock at closing time

- **Behaviours:** B36–B39 (changes B5, B20).
- **Acceptance:** backend `test_manager_confirms_a_week_and_undoes_tonights_dinner`;
  web `web/tests/acceptance/confirm-meals-test.ts` › manager confirms a
  range and undoes dinner.
- **Tables:** none.

- **Backend:** `check_open` locks a member at `closes_at` on the date (home
  time zone) instead of midnight; `confirm_days` takes `until` and no ids
  (every session on); `undo_confirm(...)` before the closing time, with
  `record_change`. Constant `SESSION_CLOSED`. `POST /meal-days/undo-confirm`.
- **Web:** `meals/confirm-range-dialog.gts` (one date, from–to, the month);
  Undo on a confirmed session before its closing time; the new lock
  message. `MealsService` applies the answers (no re-read).

## 9. Change requests and "✓ I'm eating"

- **Behaviours:** B40–B43 (changes B21).
- **Acceptance:** backend `test_member_asks_to_change_a_locked_lunch_and_a_manager_approves`;
  web `web/tests/acceptance/meal-requests-test.ts` › member asks, manager
  approves.
- **Tables:** new `meal_change_request`; `meal_entry.sure_at`;
  `change_log` gains `meal_change_request`. Migration
  `<rev>_meal_change_requests.py`.

- **Backend:** `meals/requests.py` (or in `service.py` while small):
  `ask_change`, `decide_request` (approve changes the entry in the same
  transaction); `MealEntryIn.sure`. Endpoints as in requirements.md → API.
- **Web:** "Ask to change" popup and "Asked · waiting" on My meals today;
  `meals/change-requests.gts` card on Meals with Approve / Decline; the ✓
  toggle and Today's meals ticks.

## 10. Default meals

- **Behaviours:** B44–B49.
- **Acceptance:** backend `test_home_default_lunch_counts_until_a_member_sets_0`;
  web `web/tests/acceptance/meal-defaults-test.ts` › member sets a default
  and it shows on Home.
- **Tables:** new `meal_default`; `membership.uses_home_meal_default`;
  `change_log` gains `meal_default`. Migration `<rev>_meal_defaults.py`.

- **Backend:** `meal_count`/totals read the default where no entry exists
  (one function, `counts_for(...)`, used by today's meals, Cook for and
  the grid); `confirm_days` writes defaults as entries; defaults endpoints.
- **Web:** Default for everyone on the sessions card; `profile/my-meal-defaults.gts`
  on My profile; "1 · default" on My meals today and the grid.

## 11. The home's own sessions

- **Behaviours:** B50–B53 (changes B1).
- **Acceptance:** backend `test_manager_adds_an_evening_snack_at_half_a_meal`;
  web `web/tests/acceptance/meal-sessions-test.ts` › manager adds a
  session and it appears on the grid.
- **Tables:** `meal_session.name`, `sort_order`, `removed_at` replace
  `kind`. Migration `<rev>_own_sessions.py` (names and order from `kind`).
- **End-to-end:** `web/e2e/meals.spec.ts` gains the from-use journey: a
  manager sets a closing time and the home's default lunch, a member asks
  to change a locked meal and the manager approves, a week is confirmed,
  and billable meals match.

- **Backend:** `MealSessionKind` goes; sessions ordered by `sort_order`;
  `POST` and `DELETE /meal-sessions`; `session_name_taken`. Every `kind`
  in schemas becomes `name`.
- **Web:** names instead of kinds everywhere (`sessionName` goes, data-test
  values use the id); add, rename, reorder and remove on the sessions card.

## 12. Eating, not eating and undo

Added on 8 Dec 2026 after a manual check of groups 6–11 (see
requirements.md → From use (groups 12–14)).

- **Behaviours:** B54–B58 (changes B43, B45).
- **Acceptance:** backend `test_member_is_not_eating_today_then_eats_lunch_after_all`
  (at 10:00 on 21 Nov, the home's default 1 for lunch and dinner from the
  start: Maruf says not eating today → lunch and dinner 0, marked; ✓ lunch
  → 1, marked; undo dinner → 1, default; lunch Cook for counts him);
  web `web/tests/acceptance/eating-test.ts` › member is not eating today,
  then eats lunch after all.
- **Tables:** no column change. Data migration `<rev>_home_default_one.py`:
  a home default of 1 for every session of every home that has none.
- **Backend:** `service.py`: `add_meal_sessions` and `add_meal_session`
  write the home's default of 1; `plan_meals(session, member, data, now)`
  saves the member's own meals with the mark for every date and session
  asked (one date here, ranges in group 14), skipping locked, off and
  outside-stay ones, each with `record_change`; `undo_meal(...)` removes
  the entry (or, with guest meals, keeps them and puts own back to the
  default), logged as DELETE or UPDATE. `schemas.py`: `MealPlanIn`
  (`from`, `until`, `eating`, `sessions` [`meal_session_id`, `own?`]),
  `MealPlanOut` (`saved`, `skipped`, `today`). `router.py`:
  `POST /meal-entries/plan`, `POST /meal-entries/undo`.
- **Contract:** `make api-export api-types`.
- **Web:** My meals today: **✗ Not eating** beside ✓ I'm eating; ✓ sends
  the count shown if above 0, else no count (the backend fills the
  default); the pressed one again is Undo; **Not eating today** under the
  sessions. `MealsService.planMeals` and `undoMeal` apply today's answer
  and mark the month stale. Today's meals and the grid cells show ✓ or ✗.

## 13. Guest meals on Home

- **Behaviours:** B59.
- **Acceptance:** web `web/tests/acceptance/todays-meals-test.ts` › member
  adds a guest to dinner on Home. No backend acceptance: `PUT
/meal-entries` already takes guests (B3).
- **Tables:** none.
- **Web:** My meals today gains a **Guests** − / + per open session,
  saved with own meals after the same pause (one save per session, both
  counts). Web half only.

## 14. Plan days

- **Behaviours:** B60–B61.
- **Acceptance:** backend `test_member_plans_not_eating_friday_to_sunday`
  (on Thu 26 Nov at 10:00 Maruf plans not eating 27–29 Nov in every
  session → 6 saved, 0 skipped; the grid shows them 0, marked; at 19:00 he
  plans eating from today to the end of the month with lunch 2 and dinner
  default → today's lunch and dinner skipped (closed), the rest saved);
  web `web/tests/acceptance/plan-days-test.ts` › member plans three days
  away.
- **Tables:** none.
- **End-to-end:** `web/e2e/meals.spec.ts` gains: a member is not eating
  today, plans three days away, and the manager sees ✗ on the grid.
- **Backend:** `plan_meals` over a range: `until` up to the end of next
  month (400 `out_of_range`), from today; validation in `MealPlanIn`.
- **Web:** `meals/plan-days-dialog.gts` (Eating or Not eating; a checkbox
  and stepper per session; For: Today, Next N days, Rest of month); the
  answer's skipped list shown in the popup.

## 15. Today toggles and small answers

Added on 9 Dec 2026 after a manual check of groups 12–14 (see
requirements.md → From use (groups 15–16)).

- **Behaviours:** B62–B64 (changes B56, B57).
- **Acceptance:** backend `test_member_is_eating_all_today_then_undoes_it`
  (at 10:00 on 21 Nov, lunch and dinner "1 · default", Rabbi eating lunch
  too: Maruf plans eating in lunch and dinner → `today` has only his lunch
  and dinner, his total 2 and their Cook for, no other member; one undo
  for both → 2 saved, both default; a plan for 23 Nov alone → `today`
  null); web `web/tests/acceptance/eating-test.ts` › member is eating all
  day, then undoes it (Eating today sends one plan and shows both ✓ with
  the button pressed; pressed again sends one undo for both; a third
  press after Not eating today on one already-✗ session sends only the
  other).
- **Tables:** none.
- **Backend:** `schemas.py`: `TodayChangeOut` (`meals`, `member_total`,
  `sessions` [`id`, `cook_for`], `cook_for_total`), `MealPlanOut.today`
  becomes `TodayChangeOut | None`; `MealUndoIn` (`served_on`, `until?`,
  `meal_session_ids`, the plan's checks). `eating.py`: `plan_meals` builds
  the today change from the meals it saved today, not `todays_meals`;
  `undo_meal` becomes `undo_meals` over the dates and sessions, skipping
  with `skip_reason` as a plan does, answering `MealPlanOut`. `router.py`:
  `POST /meal-entries/undo` takes `MealUndoIn`.
- **Contract:** `make api-export api-types`.
- **Web:** `MealsService.planMeals` and `undoMeals` put the today change
  into `meals.today` and the cache, and mark stale only the cached grid
  months the plan's dates fall in (no other read). My meals today:
  **✓ Eating today** before **Not eating today**, both pressed when every
  open session has their answer, sending only the sessions that change;
  pressed again, one undo for every open session. Skips from either show
  as the refusal line does ("Skipped: Lunch, 21 Nov, closed").
- **Requests:** ✓, ✗, Eating today, Not eating today and Undo are one POST
  each, none when nothing changes; no GET follows.

## 16. Planned days

- **Behaviours:** B65–B67.
- **Acceptance:** backend `test_member_sees_and_clears_planned_days`
  (on Thu 26 Nov at 10:00 Maruf plans not eating 27–29 Nov in lunch and
  dinner and eating 1–3 Dec with lunch 2 → planned is two runs, 27–29 Nov
  not eating and 1–3 Dec eating lunch 2, dinner 1; one undo of 27–29 Nov
  → planned is the December run only); web
  `web/tests/acceptance/plan-days-test.ts` › member changes a planned run
  (Plan days… lists "✗ Not eating · 27–29 Nov · Lunch, Dinner"; Edit fills
  Not eating, both sessions, From 27 Nov, Next 3 days; untick dinner,
  Eating, Save sends one plan; Clear on the run sends one undo and the
  list reads "Nothing planned yet.").
- **Tables:** none: the unique (`membership_id`, `served_on`,
  `meal_session_id`) index finds a member's meals by date.
- **Backend:** `schemas.py`: `PlannedOut`. `eating.py`:
  `planned_meals(session, member, now)`: my marked entries from today to
  the end of next month, grouped into runs. `router.py`:
  `GET /meal-entries/planned`.
- **Contract:** `make api-export api-types`.
- **Web:** `getPlannedMeals()` a cached read of `meal-plan` records (by
  their `id`); read when Plan days opens, not with Home. Plan, undo and a
  save on Home mark `meal-plan` stale; the open popup reads it again after
  its own Save or Clear. `meals/plan-days-dialog.gts`: the Planned list,
  Edit (fills the form) and Clear.
- **Requests:** opening Plan days is one GET (none while fresh); Clear is
  one POST and one GET; Save one POST, and one GET while the popup stays
  open.
- **End-to-end:** `web/e2e/meals.spec.ts`: the plan-days journey also
  opens Plan days again, sees the run and clears it.

## 17. Confirm on Home

- **Behaviours:** B68. Web only: confirming is built (groups 4 and 8).
- **Acceptance:** web `web/tests/acceptance/confirm-meals-test.ts` ›
  manager confirms today from Home (on Home at 14:35, after lunch closed
  and before dinner closes, Today's meals reads "Lunch waiting · Dinner
  waiting"; Confirm today's meals sends one confirm of today with both
  sessions; the line reads "Lunch confirmed by Hijam · Dinner confirmed by
  Hijam", the button is gone and nothing is read again).
- **Tables:** none.
- **Web:** `meals/todays-meals.gts`: the footer's link becomes the
  `meals/confirm-today.gts` button already on Meals (reused, not copied),
  for `canManage`. The confirm answer already updates Home's sessions and
  the cached grid (`showConfirmed`). Check at the sketch: a cell showing
  the default keeps its "default" look after confirming, as the confirm
  answer has no meals; decide then whether that needs an API change.
- **Requests:** one POST; no GET.

## 18. Edit today's meals on Home

- **Behaviours:** B69–B70. Web only: saving a cell and home guests is
  built (groups 3 and 4).
- **Acceptance:** web `web/tests/acceptance/todays-meals-test.ts` ›
  manager changes Maruf's lunch and the home guests from Home (as Hijam
  on Home, click Maruf's lunch cell: the popup shows Own 0 and Guests 0;
  pressing Own's plus, then Save, sends one `PUT meal-entries` for today;
  Maruf's lunch, his total and lunch's Cook for show the answer; click
  dinner's Home guests cell, plus, Save: one `PUT meal-days`, and Cook
  for rises by 1; no GET follows either).
- **Tables:** none.
- **Web:** `meals/todays-meals.gts`: for `canManage`, each member's cell
  and each Home guests cell is a button opening `meals/meal-cell-dialog.gts`
  or `meals/home-guests-dialog.gts` for today; their arguments are widened
  from the grid's types to what both pages have (a member's id and name, a
  session's id and name), not copied. Refusals (a session off) show in the
  popup, as on Meals.
- **Requests:** each Save is one PUT; Home and the cached grid show the
  answer (`showSaved`, `saveHomeGuests`); no GET.

## 19. Home guests in one request

Added on 9 Dec 2026 after using groups 17–18 (see requirements.md → From
use (groups 19–22)). Groups 19–22 change no tables.

- **Behaviours:** B71–B72 (changes B17).
- **Acceptance:** backend
  `test_manager_sets_lunch_and_dinner_home_guests_in_one_request` (as Hijam
  on 21 Nov, lunch 1 and dinner 2 in one PUT → both saved, the day's Cook
  for rises by 3 and the month's home guests are 3; with dinner turned
  off, lunch 2 and dinner 1 → 400 and lunch stays 1); web
  `web/tests/acceptance/meal-grid-test.ts` › manager sets two sessions'
  home guests in one save (on Meals, 21 Nov's Home guests cell, plus on
  lunch and dinner, Save: one `PUT meal-days` with both; the grid's Home
  guests and Month row show them; no GET follows).
- **Backend:** `schemas.py`: `HomeGuestsIn` (`served_on`, `sessions`
  [`meal_session_id`, `home_guests`], at least one, each once) and
  `HomeGuestsOut`. `service.py`: `save_home_guests` checks every session
  before saving any, saves each with its history, one commit. `router.py`:
  `PUT /meal-days` takes `HomeGuestsIn`.
- **Contract:** `make api-export api-types`.
- **Web:** `meals/home-guests-dialog.gts` sends the changed sessions in
  one save; `MealsService.saveHomeGuests` puts the answer into the cached
  grid and Home's today.
- **Requests:** one PUT per Save, none when nothing changed; no GET.
- **Tests that change** (approved 9 Dec 2026): the `PUT /meal-days` API
  tests (the request's shape) and the popup's one-save-per-session test.

## 20. This month is the last

- **Behaviours:** B73–B74 (changes B5, B14, B16, B36, B61, B65).
- **Acceptance:** backend `test_nothing_is_set_or_planned_after_this_month`
  (on 26 Nov: the grid offers the home's first month to November and
  refuses December; Hijam's save for Maruf on 1 Dec and Maruf's plan to
  1 Dec are 400 `out_of_range`; a plan to 30 Nov saves; planned lists
  nothing after 30 Nov); web `web/tests/acceptance/plan-days-test.ts` ›
  a plan stops at the month's end (on 26 Nov the month choice ends at
  November, and Plan days' From and Next days can't pass 30 Nov).
- **Backend:** `service.py`: `last_meal_day` is the end of this month and
  `months_offered` ends at this month; the save, plan, undo, planned list
  and the grid's `last_day` follow from them.
- **Contract:** `make api-export api-types` (docstrings only, if any).
- **Web:** the month choice already reads `months`. Plan days caps From
  and Next days at the month's end. The limit is the API's: check at the
  sketch whether Home's `GET /meals/today` needs a `last_day` for it.
- **Tests that change** (approved 9 Dec 2026 with "this month is the
  last"): those that expect next month in the month choice, a save or
  plan up to the end of next month, or a planned run in next month.

## 21. A member changes today only

- **Behaviours:** B75–B76 (changes B5, B15, B36).
- **Acceptance:** backend `test_member_changes_only_todays_meals_directly`
  (on 26 Nov at 12:30 Maruf saves today's dinner: saved; today's lunch:
  400, closed; tomorrow's lunch: 400; the grid gives Maruf today as his
  only open day, with lunch closed for him; a plan for tomorrow still
  saves); web `web/tests/acceptance/meal-grid-test.ts` › member opens only
  today's open cells (at 12:30 Maruf's 26 Nov dinner cell opens; his
  26 Nov lunch and 27 Nov cells don't).
- **Backend:** `service.py`: a member's save for another day is refused
  with its own message ("Plan later days with Plan days."), before the
  closing-time check; a member's open days are today alone; the grid says
  which of today's sessions have closed for the one looking. Plans, undo
  and change requests are unchanged.
- **Contract:** `make api-export api-types`.
- **Web:** `opens()` in `meals/meal-grid.gts` leaves closed sessions
  shut, as it does confirmed ones.
- **Tests that change** (approved 9 Dec 2026): those where a member
  changes a later day from the grid or through `PUT /meal-entries`.

## 22. Plan days on Meals, for others too

- **Behaviours:** B77–B80 (changes B37 on the web, B60).
- **Acceptance:** backend `test_manager_plans_not_eating_for_chosen_members`
  (on 26 Nov at 10:00, lunch confirmed by Hijam: Hijam plans not eating
  26–28 Nov in lunch and dinner for Maruf and Rabbi → 10 saved, today's
  lunch skipped for both as confirmed; `today` has both members' dinner
  and day totals; Maruf naming Rabbi → 403); web
  `web/tests/acceptance/plan-days-test.ts` › manager plans for chosen
  members from Meals (Plan days on Meals, Chosen members, tick Maruf and
  Rabbi, Not eating, Next 3 days, Save: one plan with both ids; "Skipped:
  Maruf, Lunch, 26 Nov, confirmed"; no Planned list; the grid shows ✗ for
  both, with no GET of today).
- **Backend:** `schemas.py`: `MealPlanIn.membership_ids` (optional, at
  least one, each once); `SkippedOut.membership_id` and the `confirmed`
  reason; `TodayChangeOut` per changed member. `router.py`: a member
  naming anyone but themselves → 403. `eating.py`: `plan_meals` finds
  each member in the home (404 otherwise, locked as now) and plans each;
  the closing time is the planner's, the stay the member's; a confirmed
  session is skipped for everyone.
- **Contract:** `make api-export api-types`.
- **Web:** `templates/authenticated/meals.gts`: **Plan days** at the top
  right; `meals/confirm-range.gts` and its tests removed.
  `meals/plan-days-dialog.gts`: **Whose meals** for `canManage`, the
  checkboxes from this month's grid members still living there; the
  Planned list only with Me. `MealsService.planMeals` puts each changed
  member's today into Home and the cache.
- **Requests:** Save is one POST; Planned is read with Me only, as before.
- **Tests that change** (approved 9 Dec 2026): the Confirm… tests go with
  the popup; the plan answer's `today` tests follow its new shape.

## 23. Later days count only what was planned

- **Behaviours:** B81 (changes B44, B47, B67).
- **Acceptance:** backend `test_later_days_count_only_planned_meals` (home
  default lunch 1; on 26 Nov the grid has Maruf's 25 and 26 Nov lunch as
  1 · default and no entry for 27 Nov; Maruf plans eating 28 Nov → 1; day
  totals 27 Nov 0 and 28 Nov 1; on 27 Nov the grid has 27 Nov lunch as
  1 · default). No web acceptance: the grid already shows a cell with no
  entry as 0.
- **Backend:** `service.meals_between` takes the home's today and fills
  defaults only up to it; every caller passes it (the grid, today's meals,
  confirm, a cell save's column totals). The answers' shape is unchanged.
- **Contract:** none.
- **Web:** none.
- **Tests that change:** those that expect a default on a later day; each
  is listed at Gate 2 for the user's OK.

## 24. The grid after a plan, with nothing read again

- **Behaviours:** B82 (changes B80).
- **Acceptance:** backend `test_plan_and_undo_answer_the_grid_change` (on
  26 Nov Hijam plans not eating 27–28 Nov lunch for Maruf → `month` has
  both cells at 0 marked as answers, the two day totals, Maruf's lunch
  column total and the month's total; undo of 28 Nov → that cell with no
  entry and the totals again); web `web/tests/acceptance/plan-days-test.ts`
  › a plan updates the grid with nothing read again (plan from Meals → the
  grid shows ✗ and the new totals; the requests are the one POST).
- **Backend:** `schemas.py`: `MonthChangeOut` (`month`, `cells` as
  `GridEntryOut`, `day_totals`, `column_totals`, `total`);
  `MealPlanOut.month`, null when nothing changed. `eating.py`: plan and
  undo build it from the cells they changed, reading the month's meals
  once (`meals_between`), as a cell save does for its column.
- **Contract:** `make api-export api-types`.
- **Web:** `MealsService`: plan and undo apply `month` to the cached grid
  of that month (both of its cache keys), as a cell save does; the re-read
  after a plan (group 22) is removed.
- **Tests that change** (approved 9 Dec 2026): "a plan marks stale only
  its months' grids" and group 22's web acceptance, which expect a GET of
  the grid after a plan.

## 25. Plans of others in Plan days

- **Behaviours:** B83–B84 (changes B65, B66, B80).
- **Acceptance:** backend `test_manager_sees_and_clears_a_members_plan`
  (Maruf plans not eating 27–28 Nov; Hijam's `GET /meal-entries/planned`
  has the run with Maruf's `membership_id`; Hijam undoes it with
  `membership_ids` [Maruf] → both days back to no entry; Maruf's own list
  has only his runs; Maruf undoing Rabbi's → 403); web
  `web/tests/acceptance/plan-days-test.ts` › manager clears a member's plan
  from Meals (Plan days, Everyone: "Maruf" heads his ✗ run; Clear → one
  undo naming Maruf, and the run leaves the list).
- **Backend:** `PlannedOut.membership_id`, with the run's `id` starting with
  it (two members' runs never share an id); `planned_meals` gives the
  owner and managers every member living there, a member their own.
  `MealUndoIn.membership_ids` with plan's rules (403 in the router, 404,
  422); `undo_meals` loops the members as `plan_meals` does.
- **Contract:** `make api-export api-types`.
- **Web:** `meals/plan-days-dialog.gts`: the Planned list shows with every
  Whose choice, filtered by it, under each member's name with Everyone and
  Chosen members; Edit on a member's run picks Chosen members with that
  member ticked; Clear sends their id. Still one read of Planned per
  opening, kept in the cache.
- **Tests that change** (approved 9 Dec 2026): the planned list tests
  whose run ids now start with the member; group 22's "no Planned list"
  for Chosen members.

## 26. Smaller answers

- **Behaviours:** B85.
- **Acceptance:** backend `test_large_answers_are_compressed` (the grid of
  a month asked with `Accept-Encoding: gzip` answers
  `Content-Encoding: gzip`; `GET /health` doesn't).
- **Backend:** FastAPI's `GZipMiddleware` (minimum size about 1 KB) in the
  app setup.
- **Contract:** none. **Web:** none: the browser unpacks it.

## 27. Earlier days and a wider grid

Added on 10 Dec 2026 after using groups 23–26 (see requirements.md → From
use (group 27)).

- **Behaviours:** B86–B87 (changes B15, B40).
- **Acceptance:** web `web/tests/acceptance/meal-requests-test.ts` ›
  member asks to change an earlier day from the grid (as Maruf on 21 Nov,
  Meals: his 20 Nov lunch cell opens Ask to change; own 0 → 1, Send → one
  `POST /meal-change-requests` for 20 Nov lunch; the cell reads "Asked"
  and doesn't open; no GET follows). No backend acceptance: the API
  already takes a request for any locked date (B40).
- **Tables:** none. **Contract:** none.
- **Backend:** none; one unit test shows a request for an earlier day.
- **Web:** `meals/meal-grid.gts`: a cell of the viewer's own column
  (`meals.today.my_membership_id`) asks when it doesn't open, the member
  lived there that day, the day is up to today and the session is on;
  `meals/ask-change-dialog.gts` takes the session's id and name, not a
  today session. The Meals route reads the open requests for everyone (a
  member gets their own); `MealsService.askChange` adds the new request to
  `requests` and the cached list. `layout/app-shell.gts`: no width cap on
  Meals.

## 28. Requests reach the owner and managers

Added on 10 Dec 2026 after using group 27 (see requirements.md → From use
(group 28)).

- **Behaviours:** B88–B90 (changes B41).
- **Acceptance:** web `web/tests/acceptance/meal-requests-test.ts` ›
  manager sees a new request on Home (a manager opens Home: "All caught
  up"; Maruf asks meanwhile; the manager opens Meals and comes back to
  Home → a fresh `GET /meal-change-requests` each time; Needs you reads 1
  with "Maruf · Lunch, 20 Nov · 0 → 1"; Approve → one approve, and "All
  caught up" again). No backend acceptance: no API change.
- **Tables:** none. **Contract:** none. **Backend:** none.
- **Web:** `getChangeRequests` reads with `reload` (cached for
  `addToList`/`removeFromList`, never answered from it). Home's route
  reads the requests for the owner and managers; Home shows
  `meals/change-requests.gts` titled Needs you, with the number waiting,
  in place of "All caught up". Meals: the grid's column takes its
  table's width as its basis, so the side cards wrap under it when it
  doesn't fit.

## 29. A day outside the stay says why

Added on 10 Dec 2026 (see requirements.md → From use (group 29)).

- **Behaviours:** B91 (changes B13).
- **Acceptance:** none of its own: one web integration test covers the
  whole behaviour (a press on one cell). No backend change.
- **Tables:** none. **Contract:** none. **Backend:** none.
- **Web:** `meals/meal-grid.gts`: a "—" cell is a button that opens a
  native popover (`popovertarget`) with "{name} didn't live here on
  {day}".

## 30. Ask again after any answer

Added on 10 Dec 2026 (see requirements.md → From use (group 30)).

- **Behaviours:** B92 (changes B41).
- **Acceptance:** none of its own: one backend unit test and one changed
  web test cover it. No API change.
- **Backend:** none; a unit test shows a new request after an approval.
- **Web:** `meals/my-meals-today.gts`: `canAsk` is true unless a request
  waits. **Tests that change:** T41.13 (approved now shows Ask to change).

## 31. Verify and document

- Run [validation.md](validation.md) in full: automated checks, the Phase 2
  data migration check, then the manual checks with the user.
- Record what group 22 built in the spec: Chosen members lists the members
  living there today (not to the month's end), and the `GET /meals` API
  row loses `last_day` (it is on `/meals/today`).
- `specs/data-model.md`: this phase's tables from _planned_ to _built_,
  matched to the real migrations; the change log row; the home default of
  1 from the start and a member's undo removing an entry (group 12).
- `specs/tech-stack.md`: **Decided in Phase 3** (the home's own sessions,
  weights by month, the lock at the closing time, undo before it, change
  requests, defaults read live and written at confirm, the eating mark
  read from the counts, Plan days as one entry per date and session,
  small plan and undo answers, planned runs grouped by the API, the
  closing time as a member's lock only, confirming and changing today on
  Home, home guests per day in one request, this month as the last, a
  member's direct changes today only (kept by the API), plans for others,
  defaults only up to today, plan and undo answers carrying the grid
  change, everyone's planned runs for the owner and managers, gzip,
  billable meals and cost per meal, totals from PostgreSQL); **Known
  limitations** (no bulk day edit for the owner and managers; Plan days
  sets own meals, not guests, so a member logs a guest on the day;
  planning stops at the end of this month; past days are confirmed per
  session on the web, a range only through the API; no defaults by day of the week; cost per
  meal waits for Phase 4; no month close yet, so any month can be
  changed; a member asks about an earlier day from the grid, not from
  Home).
- `colivo-design/requirements.md`: change lines on FR-09 (a member
  changes today directly and later days through Plan days, to the end of
  this month), FR-08 (own meals to 10, the lock at the closing time,
  change requests, eating or not eating, undo, Plan days), FR-106 (owner and managers, closing times,
  any weight, own sessions, a default of 1 plate) and FR-108 (undo before
  the closing time, confirming a range); the Default meal pattern row
  moves from P2 to built.
- `README.md` if setup changed; `specs/roadmap.md`: Phase 3 `✅ Complete`.
- Tell the user to run `/changelog` before merging.
