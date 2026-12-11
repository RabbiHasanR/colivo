# Phase 3b — Member Details: Phones, Emails and Stays: Plan

Branch: `phase-3b-member-details`, from `main` after Phase 3's merge,
pushed early with a draft pull request.

Each group is built with `/tdd` as in
[testing-workflow.md → Build time](../testing-workflow.md#build-time-tdd-one-planmd-group-per-run):
Gate 2 on `tests.md`, then backend → contract → web, one test at a time.
Group 1 is groundwork (no **Behaviours:** line): no tests, one commit, then
stop for review.

Per-behaviour gate: `make test-fast`, `make lint` and `make format-check`
green, then a conventional commit (e.g. `feat(accounts): undo a leaving`,
`feat(web): show phones on Members`) with no Co-Authored-By or AI
attribution lines.

## 1. Groundwork

Docs and an empty file. Commit: `chore: add phase 3b groundwork`.

- Fetch current docs with `ctx7`, at the installed versions: SQLModel and
  SQLAlchemy (`with_for_update`, `session.delete`), Pydantic
  (`model_validator` for "at least one of"), Alembic (`op.create_index`),
  FastAPI (path parameters on nested routes), Ember and WarpDrive (request
  builders, updating the cache from a response), MSW, Playwright.
- `backend/app/modules/accounts/stays.py`, empty but for its docstring:
  stay corrections live here, not in `accounts/service.py`.
- No new setting, env var, dependency, router or Compose change: the
  endpoints join the `accounts` router.
- Check: `make test-fast`, `make lint`, `make format-check` still green.

## 2. Phones and emails for everyone (slice 1)

- **Behaviours:** B1–B3 (changes Phase 2's B80).
- **Acceptance:** backend
  `backend/tests/accounts/test_api.py::test_a_member_sees_current_members_phones_and_emails`;
  web `web/tests/acceptance/members-test.ts` › a member sees a housemate's
  phone on Members and their email on the member's page.
- **Tables:** none. No migration.

### Backend

- `accounts/schemas.py`: `MemberPublicOut` gains `phone` and `email`.
- `accounts/service.py`: `member_public_out` fills them from `person`;
  `list_members` still gives members the current members only.
- Tests in `backend/tests/accounts/{test_service,test_api}.py`.
  **Tests that change:** T80.2 (the exact field list gains `phone` and
  `email`).

### Contract

- Export `api/openapi.json`, `make api-types`; commit
  `chore(api): …`.

### Web

- `components/members/member-directory.gts` and `member-list.gts`: a
  Phone column after Name, "—" for none.
- `components/members/member-public-page.gts`: Phone and Email facts, as
  `member-card.gts` shows them to the staff.
- Tests in `web/tests/integration/components/members/…` and the
  acceptance test. **Tests that change:** T80.3 (the directory's columns).

## 3. Stays and changed dates (slice 2)

- **Behaviours:** B4–B14.
- **Acceptance:** backend
  `backend/tests/accounts/test_api.py::test_owner_moves_a_stay_start_and_the_member_gets_the_meals_of_the_days_added`;
  web `web/tests/acceptance/member-stays-test.ts` › owner changes a stay's
  dates and sees the meals written.
- **Tables:** `membership_period` (index only), in
  `backend/alembic/versions/<rev>_stay_corrections.py`.

### Backend

- `accounts/models.py`: the `(home_id, membership_id, starts_on)` index on
  `MembershipPeriod`; the group's migration.
- `accounts/schemas.py`: `StayOut`, `StaysOut`, `StayChangeIn` (at least
  one date), `StaysChangedOut`.
- `accounts/stays.py`: list a member's stays; change a stay's dates under a
  lock on the member's row; the overlap, order and today rules; the days
  added and removed, handed to meals; moving the room stay and shares
  that ended with it (through `homes/service.py`); history.
  `service.move_join_date` becomes a call to the same rule.
- `meals/service.py`: two functions the stay change calls: write the
  member's defaults on confirmed sessions of the added days (reusing
  `write_default`), and remove their entries and decline their pending
  requests on the removed days, each in `change_log`.
- `accounts/router.py`: `GET /members/{member_id}/stays` and
  `PATCH /members/{member_id}/stays/{stay_id}`; roles checked here.
- Tests in `backend/tests/accounts/{test_service,test_api}.py` and
  `backend/tests/meals/test_service.py`.

### Contract

- Export `api/openapi.json`, `make api-types`.

### Web

- `data/builders/members.ts`: the two requests.
- `services/members.ts`: load a member's stays; save a change and keep the
  answer (no second request).
- `components/members/stays-card.gts` on `member-page.gts`, below the
  Member card, for the owner and managers; `change-stay-dialog.gts` with
  the removed-meals warning and the "written / removed" answer.
- Tests in `web/tests/integration/components/members/…` and the
  acceptance test.

## 4. Undo a leaving (slice 3)

- **Behaviours:** B15–B19.
- **Acceptance:** backend
  `backend/tests/accounts/test_api.py::test_owner_undoes_a_mistaken_leaving_and_the_two_stays_become_one`;
  web `web/tests/acceptance/member-stays-test.ts` › owner undoes a
  leaving and sees one stay.
- **Tables:** none. No migration.

### Backend

- `accounts/stays.py`: undo a leaving: join with the next stay (the later
  row deleted, kept in `change_log`), or reopen the last one with the
  member active again, their room stay and shares reopened (the beds
  check, the name check as Reactivate); the days added go through the
  group 3 meals function.
- `accounts/router.py`: `POST /members/{member_id}/stays/{stay_id}/undo-leaving`.
- Tests in `backend/tests/accounts/{test_service,test_api}.py`.

### Contract

- Export `api/openapi.json`, `make api-types`.

### Web

- `data/builders/members.ts` and `services/members.ts`: the request; the
  member's status from the answer.
- `components/members/stays-card.gts`: Undo leaving on the Moved out
  line, in the shared confirm dialog (no `undo-leaving-dialog.gts`).
- Tests in `web/tests/integration/components/members/…` and the
  acceptance test.
- **End-to-end:** `web/e2e/member-details.spec.ts`: the owner deactivates
  a member from yesterday, reactivates them from today, undoes the
  leaving and sees one stay; the member logs in and sees the owner's phone
  on Members.

### After the manual check (11 Dec 2026)

Agreed with the user, built test-first on this branch (see `tests.md` →
group 4 and `requirements.md → Decisions`):

- The Stays card: Living here / Lived here / Moved out lines, each stay to
  its last day here, Undo leaving on the Moved out line, a help line;
  Change dates asks for "Last day here" (`utils/stays.ts`
  `stayRows`, `stays-card.gts`, `change-stay-dialog.gts`).
- Days a correction adds take the meals entered: a table of own and guest
  meals per day before today and session (`stay-meals.gts`;
  `meals/service.py` `write_stay_meals`; `StayMealIn`, `StayMealsIn`).
- The change and undo answers carry the member (no members read); the
  overlap message points to Undo leaving.
- Deactivate from a past day removes the meals from that day
  (`accounts/service.py` `deactivate`).
- A refused save no longer empties a cached read (`data/builders/request.ts`
  `saveRequest`, `services/store.ts` `request`); the stays saves no longer
  replace the stays read.

## 5. Verify and document

- Run [validation.md](validation.md) in full: automated checks, the
  Phase 3 data migration check, then the manual checks with the user.
- `specs/data-model.md`: the index from _planned_ to _built_, matched to
  the real migration; the change log row.
- `specs/tech-stack.md`: **Decided in Phase 3b** (phones and emails for
  current members, stays corrected in place, undo a leaving joins stays,
  meals follow a corrected stay, `accounts/stays.py`); **Known
  limitations** (no stay added in the middle of the past; a member doesn't
  see their own stays; the member isn't told of a correction until
  Phase 8; corrections to closed months wait for Phase 6).
- `colivo-design/requirements.md`: change lines on FR-92 (a stay's dates
  are corrected, and a leaving undone) and the Balance visibility rule
  (members see current members' phones and emails).
- `README.md` if setup changed; `specs/roadmap.md`: Phase 3b
  `✅ Complete`.
- Tell the user to run `/changelog` before merging.
