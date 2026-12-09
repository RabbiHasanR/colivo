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
- **Acceptance:** web `web/tests/acceptance/todays-meals-test.ts` ›
  manager changes Maruf's lunch and the home guests from Home (as Hijam
  on Home, click Maruf's lunch cell: the popup shows Own 0 and Guests 0;
  pressing Own's plus, then Save, sends one `PUT meal-entries` for today;
  Maruf's lunch, his total and lunch's Cook for show the answer; click
  dinner's Home guests cell, plus, Save: one `PUT meal-days`, and Cook
  for rises by 1; no GET follows either).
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
  on Home, click Maruf's lunch cell: the popup shows Own 0, Guests 0; Own
  - then Save sends one `PUT meal-entries` for today; Maruf's lunch, his
    total and lunch's Cook for show the answer; click dinner's Home guests
    cell, + then Save sends one `PUT meal-days`; Cook for rises by 1; no GET
    follows either).
- **Tables:** none.
- **Web:** `meals/todays-meals.gts`: for `canManage`, each member's cell
  and each Home guests cell is a button opening `meals/meal-cell-dialog.gts`
  or `meals/home-guests-dialog.gts` for today; their arguments are widened
  from the grid's types to what both pages have (a member's id and name, a
  session's id and name), not copied. Refusals (a session off) show in the
  popup, as on Meals.
- **Requests:** each Save is one PUT; Home and the cached grid show the
  answer (`showSaved`, `saveHomeGuests`); no GET.

## 19. Verify and document

- Run [validation.md](validation.md) in full: automated checks, the Phase 2
  data migration check, then the manual checks with the user.
- `specs/data-model.md`: this phase's tables from _planned_ to _built_,
  matched to the real migrations; the change log row; the home default of
  1 from the start and a member's undo removing an entry (group 12).
- `specs/tech-stack.md`: **Decided in Phase 3** (the home's own sessions,
  weights by month, the lock at the closing time, undo before it, change
  requests, defaults read live and written at confirm, the eating mark
  read from the counts, Plan days as one entry per date and session,
  small plan and undo answers, planned runs grouped by the API, the
  closing time as a member's lock only, confirming and changing today on
  Home,
  billable meals and cost per meal, totals from PostgreSQL); **Known
  limitations** (no bulk day edit for the owner and managers; Plan days
  is for one's own meals, not guests; no defaults by day of the week;
  cost per meal waits for Phase 4; no month close yet, so any month can
  be changed).
- `colivo-design/requirements.md`: change lines on FR-08 (own meals to
  10, the lock at the closing time, change requests, eating or not
  eating, undo, Plan days), FR-106 (owner and managers, closing times,
  any weight, own sessions, a default of 1 plate) and FR-108 (undo before
  the closing time, confirming a range); the Default meal pattern row
  moves from P2 to built.
- `README.md` if setup changed; `specs/roadmap.md`: Phase 3 `✅ Complete`.
- Tell the user to run `/changelog` before merging.
