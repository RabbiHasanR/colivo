# Phase 3 — Meals and Cost per Meal: Plan

Branch: `phase-3-meals`, from `main` after Phase 2's merge, pushed early
with a draft pull request.

Each group is built with `/tdd` as in
[testing.md → Build time](../testing.md#build-time-tdd-one-planmd-group-per-run):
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

## 6. Verify and document

- Run [validation.md](validation.md) in full: automated checks, the Phase 2
  data migration check, then the manual checks with the user.
- `specs/data-model.md`: this phase's tables from _planned_ to _built_,
  matched to the real migrations; the change log row.
- `specs/tech-stack.md`: **Decided in Phase 3** (sessions as kinds,
  weights by month, the meal lock, billable meals and cost per meal, totals
  from PostgreSQL); **Known limitations** (no bulk day edit; cost per meal
  waits for Phase 4; no month close yet, so any month can be changed).
- `colivo-design/requirements.md`: a change line on FR-106 (fixed order,
  breakfast-only weight choice).
- `README.md` if setup changed; `specs/roadmap.md`: Phase 3 `✅ Complete`.
- Tell the user to run `/changelog` before merging.
