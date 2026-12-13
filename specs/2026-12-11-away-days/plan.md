# Phase 3c — Away Days: Plan

Branch: `phase-3c-away-days`, from `main` after Phase 3b's merge, pushed
early with a draft pull request.

Each group is built with `/tdd` as in
[testing-workflow.md → Build time](../testing-workflow.md#build-time-tdd-one-planmd-group-per-run):
Gate 2 on `tests.md`, then backend → contract → web, one test at a time.
Group 1 is groundwork (no **Behaviours:** line): no tests, one commit, then
stop for review.

Per-behaviour gate: `make test-fast`, `make lint` and `make format-check`
green, then a conventional commit (e.g. `feat(meals): a member adds away
days`, `feat(web): show who is away today on Home`) with no Co-Authored-By
or AI attribution lines.

## 1. Groundwork

Docs, constants and an empty file. Commit: `chore: add phase 3c groundwork`.

- Fetch current docs with `ctx7`, at the installed versions: SQLModel and
  SQLAlchemy (partial indexes with `postgresql_where`, `with_for_update`),
  Alembic (`op.create_table`, replacing a CHECK), Pydantic
  (`model_validator` for "at least one of" and "last on or after first"),
  FastAPI (nested path parameters), Ember and WarpDrive (request builders,
  updating cached records from a response), Tailwind CSS (a shaded cell),
  MSW, Playwright.
- `backend/app/modules/meals/away.py`, empty but for its docstring: away
  days live here, beside `eating.py` and `requests.py`.
- `backend/app/modules/meals/constants.py`: `AWAY_MOST_DAYS = 92` and the
  messages ("You're away on {day}. Shorten your away days first.",
  "{name} is already away {days}.").
- No new setting, env var, dependency, router or Compose change: the
  endpoints join the `meals` router.
- Check: `make test-fast`, `make lint`, `make format-check` still green.

## 2. I'm away: a member's own, today and later (slice 1)

- **Behaviours:** B1–B10.
- **Acceptance:** backend
  `backend/tests/meals/test_api.py::test_a_member_goes_away_and_their_meals_are_not_eating`;
  web `web/tests/acceptance/away-days-test.ts` › a member says they're
  away and Home shows it.
- **Tables:** `absence` (new; `status` in `approved`, `cancelled`) and the
  `change_log.entity` value `absence`, in
  `backend/alembic/versions/<rev>_away_days.py`.

### Backend

- `meals/models.py`: `AbsenceStatus` (`approved`, `cancelled`) and
  `Absence`, with its CHECKs and indexes; `history/models.py`:
  `ChangeEntity.ABSENCE`; the group's migration (the model is already
  imported in `backend/alembic/env.py` through `meals.models`).
- `meals/schemas.py`: `AwayIn` (`membership_id?`, `first_day`,
  `last_day`, `note?`), `AwayChangeIn` (at least one field), `AwayOut`,
  `AwayChangedOut` (`away`, `skipped`, `today`, `month`, reusing Plan
  days' `SkippedOut`, `TodayChangeOut`, `MonthChangeOut`);
  `TodayMemberOut.away_until`; `SkipReason.AWAY`.
- `meals/away.py`: list my away days; add, change and cancel them under a
  lock on the member's row; the rules (today and later for a member, 92
  days, inside a stay, no overlap); writing own 0 with the mark on every
  day and session that is on, skipping today's closed or confirmed ones
  (`eating.skip_reason`); putting days taken out back (`eating.put_back`);
  history.
- `meals/service.py`: the guard: `meals_between` fills no default on an
  approved away day (so confirming writes none either); `check_can_change`
  refuses a member's own change on an away day; `todays_meals` fills
  `away_until`.
- `meals/eating.py`: `skip_reason` gives `away` for Plan days.
- `meals/router.py`: `GET /away-days`, `POST /away-days`,
  `PATCH /away-days/{away_id}`, `POST /away-days/{away_id}/cancel`; a
  member naming another member is 403 here.
- Tests in `backend/tests/meals/{test_away,test_api,test_service,test_eating,test_models}.py`.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `data/builders/meals.ts`: the four requests; `data/schemas.ts`: an
  `away-day` resource.
- `services/meals.ts`: read my away days when the dialog opens; save,
  change and cancel, applying the answer's `today` and `month` to the
  cached reads (as `showPlanned`), with no second read.
- `components/meals/away-dialog.gts`: From, To, note, the list of my
  current and coming away days with Change and Cancel, the skipped list
  and refusals; an **I'm away…** button on `my-meals-today.gts` beside
  Plan days.
- `components/meals/away-today.gts` on `todays-meals.gts`: "Away today:
  Maruf, until 15 Dec"; `utils/away.ts` for the words (`awayUntilText`,
  `awayDaysText`).
- `components/meals/my-meals-today.gts`: an away session shows the
  refusal, not the steppers.
- Tests in `web/tests/unit/utils/away-test.ts`,
  `web/tests/integration/components/meals/…` and the acceptance test.

## 3. The owner and managers manage anyone's (slice 2)

- **Behaviours:** B11–B14.
- **Acceptance:** backend
  `backend/tests/meals/test_api.py::test_owner_adds_past_away_days_and_confirmed_meals_become_not_eating`;
  web `web/tests/acceptance/away-days-test.ts` › the owner adds away days
  on a member's page.
- **Tables:** none. No migration.

### Backend

- `meals/away.py`: the owner and managers name any member of the home,
  for any days inside a stay, past included; confirmed sessions are
  written too; days taken out on a confirmed day get the member's default
  written (`service.write_default`), on other days `put_back`.
- `meals/router.py`: `membership_id` for the owner and managers on the
  four endpoints; `GET /away-days?membership_id=` lists that member's.
- Tests in `backend/tests/meals/{test_away,test_api}.py`.

### Contract

- Export `api/openapi.json`, `make api-types`.

### Web

- `components/members/away-days-card.gts` on `member-page.gts`, below the
  Stays card, for the owner and managers: the member's away days (who
  added them, the note), Add, Change, Cancel, through the same
  `meals/away-dialog.gts` with past days allowed.
- The members route reads the member's away days when the card shows,
  not before (the cache rule).
- Tests in `web/tests/integration/components/members/…` and the
  acceptance test.

## 4. Past days by request (slice 3)

- **Behaviours:** B15–B17.
- **Acceptance:** backend
  `backend/tests/meals/test_api.py::test_a_member_asks_for_past_away_days_and_a_manager_approves`;
  web `web/tests/acceptance/away-days-test.ts` › a manager approves an
  away request on Home.
- **Tables:** `absence` gains `pending` and `declined` in its status
  CHECK, and `decided_by`, `decided_at`, in
  `backend/alembic/versions/<rev>_away_requests.py`.

### Backend

- `meals/models.py`: the two statuses and columns, their CHECKs, the
  pending index; the group's migration.
- `meals/away.py`: a member's days starting before today are saved as
  `pending` with nothing written; cancel a pending request; list the
  home's pending requests; approve (the same meal writing as group 3, in
  the same save, the overlap checked again) and decline.
- `meals/router.py`: `GET /away-days/requests`,
  `POST /away-days/{away_id}/approve`, `POST /away-days/{away_id}/decline`,
  owner and manager only.
- Tests in `backend/tests/meals/{test_away,test_api,test_models}.py`.

### Contract

- Export `api/openapi.json`, `make api-types`.

### Web

- `components/meals/away-dialog.gts`: "Waiting for the owner or a
  manager" and "Declined" on the member's list; past days allowed, with
  the note that they wait.
- `components/meals/change-requests.gts`: away requests beside meal
  change requests, with Approve and Decline, on Home's Needs you and
  Meals' Change requests; the routes read the away requests for the
  owner and managers, fresh on every visit (as meal requests).
- Tests in `web/tests/integration/components/meals/…` and the acceptance
  test.

## 5. Guests over the range, Members tag and grid shading (slice 4)

- **Behaviours:** B18–B20.
- **Acceptance:** backend
  `backend/tests/meals/test_api.py::test_away_days_show_on_members_and_the_grid`;
  web `web/tests/acceptance/away-days-test.ts` › everyone sees who is away
  on Members and the meal grid.
- **Tables:** none. No migration.

### Backend

- `meals/schemas.py`: `AwayIn.guests` and `AwayChangeIn.guests`
  (`meal_session_id`, `guests`); `GridMemberOut.away`.
- `meals/away.py`: guest meals written on every away day in each session
  named (a member: today and later only).
- `meals/service.py`: `meal_month` fills each member's away days in the
  month.
- `accounts/schemas.py` and `accounts/service.py`: `MemberOut.away_until`
  and `MemberPublicOut.away_until`, read from `meals/away.py` (one query
  for the home).
- Tests in `backend/tests/meals/{test_away,test_api}.py` and
  `backend/tests/accounts/test_api.py`. **Tests that change:** Phase 3b's
  T3.1 (the exact field list of a member's `GET /members` gains
  `away_until`).

### Contract

- Export `api/openapi.json`, `make api-types`.

### Web

- `components/meals/away-dialog.gts`: a guest count per session that is
  on.
- `components/members/member-directory.gts` and `member-list.gts`: the
  "Away until 15 Dec" tag (`ui/` Tag).
- `components/meals/meal-grid.gts`: away cells shaded, with sr-only
  "away"; the answer's month change updates them.
- Tests in `web/tests/integration/components/{members,meals}/…` and the
  acceptance test. **Tests that change:** Phase 3b's T1.2 (the
  directory's exact columns) if the tag sits in the Name cell's text.
- **End-to-end:** `web/e2e/away-days.spec.ts`: Maruf says he is away from
  today for three days; the owner sees "Away today: Maruf, until …" on
  Home and the tag on Members; the owner adds yesterday too, after
  confirming yesterday's lunch, and the grid shows Maruf's lunch 0 and
  shaded; Maruf cancels, and today's default counts again.

## 6. Home shows away days and plans (slice 5)

_Added on 13 Dec 2026, after the manual checks of groups 2–5._

- **Behaviours:** B21–B23.
- **Acceptance:** backend
  `backend/tests/meals/test_api.py::test_today_lists_coming_away_days_and_my_last_planned_day`;
  web `web/tests/acceptance/away-days-test.ts` › Home shows coming away
  days and my away days and plans on the buttons.
- **Tables:** none. No migration.

### Backend

- `meals/schemas.py`: `TodayAwayOut` (`membership_id`, `name`,
  `first_day`, `last_day`); `TodaysMealsOut.away` and
  `TodaysMealsOut.my_planned_until`.
- `meals/service.py` (`todays_meals`): the home's approved away days
  touching today to the end of this month, from `meals/away.py` (one
  query); my last answered day after today, away days left out.
- Tests in `backend/tests/meals/{test_away,test_api}.py`. **Tests that
  change:** any test pinning the exact fields of `GET /meals/today`.

### Contract

- Export `api/openapi.json`, `make api-types`.

### Web

- `utils/away.ts`: the line's words from `today.away` (replaces
  `awayTodayText`'s "Away today: …, until …").
- `components/meals/todays-meals.gts`: the line.
- `components/meals/my-meals-today.gts`: I'm away… and Plan days…
  pressed (`aria-pressed`), with their last day.
- Tests in `web/tests/{unit/utils,integration/components/meals}/…` and
  the acceptance test. **Tests that change:** group 2's "Away today" tests
  (B4) in `todays-meals-test.gts` and `away-test.ts`, and the line's check
  in `web/e2e/away-days.spec.ts`.

## 7. Verify and document

- Run [validation.md](validation.md) in full: automated checks, the
  Phase 3b data migration check, then the manual checks with the user.
- `specs/data-model.md`: `absence` from _planned_ to _built_, matched to
  the real migrations; the change log row.
- `specs/tech-stack.md`: **Decided in Phase 3c** (away days written as
  entries with a guard on defaults, requests as pending rows,
  `meals/away.py`, inclusive dates); **Known limitations** (no away days
  without a last day; no guests on requests; nobody is told until the
  Inbox, Phase 8; away days in a closed month wait for Phase 6); remove
  the Phase 3b line that says a member out for some days has only Plan
  days.
- `colivo-design/requirements.md`: a change line on FR-08 and FR-09
  (away days set Not eating; a member's own change on an away day is
  refused).
- `README.md` if setup changed; `specs/roadmap.md`: Phase 3c
  `✅ Complete` with an "as built" note.
- Tell the user to run `/changelog` before merging.
