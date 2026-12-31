# Phase 6 — Statement and Month Close: Plan

Branch: `phase-6-statement-and-month-close`, from `main` after Phase 5's
merge, pushed early with a draft pull request.

Each group is built with `/tdd` as in
[testing-workflow.md → Build time](../testing-workflow.md#build-time-tdd-one-planmd-group-per-run):
Gate 2 on `tests.md`, then backend → contract → web, one test at a time.
Group 1 is groundwork (no **Behaviours:** line): no tests, one commit, then
stop for review.

Per-behaviour gate: `make test-fast`, `make lint` and `make format-check`
green, then a conventional commit (e.g. `feat(statements): a bill is shared
by who had a room that month`, `feat(web): show the statement`) with no
Co-Authored-By or AI attribution lines.

The order proves the maths first: nothing can be closed (group 7) before
October 2026 matches the spreadsheet (groups 3 and 6).

## 1. Groundwork

Docs, the new module and the time budgets. Commit: `chore: add phase 6
statement and month close groundwork`.

- Fetch current docs with `ctx7`, at the installed versions: SQLAlchemy
  (`with_for_update(read=True)`, `aggregate_order_by`, CHECK constraints over
  several columns), Alembic (replacing CHECK constraints, new tables with
  foreign keys to each other), Pydantic (`model_validator`), FastAPI (date path
  parameters), Ember and WarpDrive (marking several cached types stale after
  one save), Tailwind CSS (wide tables in a scroll box), MSW, Playwright.
- `backend/app/modules/statements/{__init__,constants,models,schemas,service,router}.py`,
  registered in `backend/app/api/api_v1.py` as "Statements".
- `backend/app/utils/shares.py` is **not** made here: group 3's first test asks
  for it.
- Measure `make backend-test-fast` and `make web-test-fast` on an idle machine.
  Phase 5 ended at the edge of both budgets, so agree a new budget or a
  speed-up with the user before group 2.
- No new setting, env var, dependency or Compose change.
- Check: `make test-fast`, `make lint`, `make format-check` still green.

## 2. Unpaid bills stay until paid (slice 1)

- **Behaviours:** B1–B6.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_last_months_rent_nobody_entered_is_paid_from_the_new_month`;
  web `web/tests/acceptance/carried-bills-test.ts` › the owner pays last
  month's Estimated rent from this month's To pay.
- **Tables:** none.

### Backend

- `ledger/service.py`: `worked_out` answers for several months at once (the
  home's first to the one asked for) with a fixed number of queries;
  `still_owed` puts the earlier months' lines under their month, after the
  bills entered; `to_pay_summary` follows.
- The payment of an earlier Estimated line: the bill is added in its own month,
  then paid (`add_bill`, `record_bill_payment`, unchanged).
- Tests in `backend/tests/ledger/{test_service,test_api}.py`. **Tests that
  change:** Phase 5's that pin `earlier` as entered bills only.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `components/expenses/to-pay-tab.gts`: Estimated lines under From \<month>,
  with Mark paid for the owner and managers, and the design's note.
- `components/expenses/bill-form.gts`: a line of an earlier month keeps its
  month when its bill is added.
- `components/expenses/expenses-page.gts`: "December's bill" on a payment's row.
- `services/bills.ts`, `utils/bills.ts`.
- Tests in `web/tests/{unit,integration/components/expenses}/…` and the
  acceptance test.

## 3. The statement (slice 2)

- **Behaviours:** B7–B18.
- **Acceptance:** backend
  `backend/tests/statements/test_api.py::test_everyone_reads_october_as_the_spreadsheet_has_it`;
  web `web/tests/acceptance/statement-test.ts` › a member opens Statement and
  changes the month.
- **Tables:** none.

### Backend

- `utils/shares.py`: split an amount equally to the paisa, the left-over to a
  named person (BR-10).
- `statements/service.py`: `work_out(home, month)`, the one function that gives
  a month's lines: who shares, meals, bills by type, rent, paid, refunds, the
  rent gap and the books' check. It reads `meals.month_cost`,
  `ledger` (the month's bills and each member's paid) and `homes` (rent, rooms,
  who shares).
- `homes/service.py`: a room's rent and its people **for a month** (today's
  functions answer for today); who shares a bill type in a month.
- `ledger/service.py`: the month's charges by bill type; `paid_by` for every
  member in one query.
- `statements/{schemas,router}.py`: `GET /statements`.
- Tests in `backend/tests/statements/{conftest,test_service,test_api,test_october}.py`
  and `backend/tests/utils/test_shares.py`.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `router.ts`: `authenticated/statement` (`?month=`); menu item **Statement** in
  `components/layout/app-shell.gts`.
- `data/builders/statements.ts`, `data/schemas.ts`, `services/statements.ts`:
  kept in the cache, and marked stale by every save that changes money, meals,
  rooms or bills.
- `components/statement/statement-page.gts`, `statement-table.gts`,
  `rent-gap.gts`.
- Tests in `web/tests/integration/components/statement/…` and the acceptance
  test.

## 4. My bill and balances (slice 3)

- **Behaviours:** B19–B23.
- **Acceptance:** backend
  `backend/tests/statements/test_api.py::test_a_members_bill_adds_up_to_their_statement_line`;
  web `web/tests/acceptance/my-bill-test.ts` › a member opens My bill from Home
  and an entry from it.
- **Tables:** none.

### Backend

- `statements/service.py`: a member's bill from `work_out`'s line and their
  entries; who may read whose.
- `statements/router.py`: `GET /statements/members/{membership_id}`.
- `meals/service.py` → `home_summary`: `my_balance`, and `balances`,
  `utilities` and `rent` for the owner and managers.
- Tests in `backend/tests/statements/…` and `backend/tests/meals/test_api.py`.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `router.ts`: `authenticated/my-bill` (`?month=`); menu item **My bill**.
- `components/statement/my-bill-page.gts`, `costs-table.gts`, `paid-table.gts`,
  the last two shared with `components/members/member-page.gts`.
- `components/home/home-stats.gts` and a new `member-balances.gts`.
- `components/funds/refund-form.gts`: the warning.
- Tests in `web/tests/integration/components/{statement,members,home,funds}/…`
  and the acceptance test.

## 5. One month's estimate (slice 4)

- **Behaviours:** B24–B28.
- **Acceptance:** backend
  `backend/tests/bills/test_api.py::test_one_months_estimate_changes_only_that_month`;
  web `web/tests/acceptance/month-estimate-test.ts` › the owner changes the
  cook's estimate for this month on To pay.
- **Tables:** new `bill_estimate`; `change_log.entity` gains `bill_estimate`; in
  `backend/alembic/versions/<rev>_month_estimates.py`.

### Backend

- `bills/models.py`: `BillEstimate`; its import in `backend/alembic/env.py`; the
  migration.
- `bills/service.py`: the estimate of a bill type for a month, the one rule
  `worked_out` and `work_out` both read; set, clear and go back; `update_bill`
  keeps the old default for the earlier open months.
- `bills/router.py`: `PUT` and `DELETE /bill-categories/{bill_id}/estimates/{month}`.
- Tests in `backend/tests/bills/…`.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `components/expenses/month-estimate-dialog.gts`, opened from an Estimated
  line on To pay.
- `components/bill-categories/…`: the note says where one month is changed.
- Tests in `web/tests/integration/components/expenses/…` and the acceptance
  test.

## 6. Starting balances (slice 5)

- **Behaviours:** B29–B35.
- **Acceptance:** backend
  `backend/tests/statements/test_api.py::test_starting_balances_open_the_first_month`;
  web `web/tests/acceptance/starting-balances-test.ts` › the owner enters them
  and the first month's Statement shows them.
- **Tables:** new `closed_month`, `statement_line`, `carried_cash`; `entry`
  gains kind `opening` (and its `holder` CHECK lets it have none); `bill` gains
  `estimated`; `change_log.entity` gains `closed_month` and `statement_line`; in
  `backend/alembic/versions/<rev>_closed_months.py`.

### Backend

- `statements/models.py`: the three tables, `statement_line`'s CHECK that it
  adds up; imports in `backend/alembic/env.py`; the migration.
- `ledger/models.py`: `EntryKind.OPENING`; `ledger/service.py`: `cash_of` adds
  it, held or given. No list shows it.
- `statements/service.py`: read and save starting balances; `work_out` takes the
  opening balance from the month before.
- `statements/router.py`: `GET` and `PUT /starting-balances`.
- `test_october.py` gains Maruf and September's credit (B35).
- Tests in `backend/tests/statements/{test_models,test_service,test_api,test_october,test_migration}.py`
  and `backend/tests/ledger/test_service.py` (cash).

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `router.ts`: `authenticated/settings/starting-balances`; its menu item.
- `components/settings/starting-balances-page.gts` with its rows for members,
  cash, shoppers and bills.
- Tests in `web/tests/integration/components/settings/…` and the acceptance
  test.

## 7. Before closing and Close (slice 6)

- **Behaviours:** B36–B52.
- **Acceptance:** backend
  `backend/tests/statements/test_api.py::test_closing_december_opens_january_with_its_balances_cash_and_bills`;
  web `web/tests/acceptance/close-month-test.ts` › a manager reads the
  checklist and closes the month anyway.
- **Tables:** none new (group 6's).

### Backend

- `homes/service.py`: `check_open(home, day)`, the one rule that a month is
  open, under a shared lock on the home's row. **Every** write into a month
  calls it: `ledger` (entries, bills, deletes), `meals` (entries, days,
  requests, away days, stays' meals), `accounts` (stays, joining, leaving) and
  `homes` (rooms, rent).
- `homes/service.py` → `update_room`: a rent edited after its month closed
  starts a new row in the oldest open month.
- `statements/service.py`: the checklist; `close_month` under `FOR UPDATE` on
  the home's row, its five steps in one transaction.
- `statements/router.py`: `GET /months/{month}/checklist`,
  `POST /months/{month}/close`.
- B44 and B45 need two real connections: tagged `slow`, as Phase 4's.
- Tests in `backend/tests/statements/…`, and one refusal test for each kind of
  write in its own module.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `router.ts`: `authenticated/close-month` (`?month=`).
- `components/statement/close-check-page.gts`, `close-dialog.gts`; Before
  closing's short list on the Statement.
- Date fields of every money form start at the first open month; the meal
  grid of a closed month is read-only.
- After a close, every cached type is marked stale.
- Tests in `web/tests/integration/components/{statement,meals,expenses,funds}/…`
  and the acceptance test.

## 8. Previous month balances (slice 7)

- **Behaviours:** B53–B58.
- **Acceptance:** backend
  `backend/tests/statements/test_api.py::test_a_closed_month_shows_what_it_carried`;
  web `web/tests/acceptance/previous-months-test.ts` › a member opens last
  month's balances and their bill of that month.
- **Tables:** none.

### Backend

- `statements/service.py`: what a month carried, from `statement_line`,
  `carried_cash` and the bills left at the close, with what was paid since;
  `GET /statements` and My bill read a closed month's stored lines.
- `statements/router.py`: `GET /months/{month}/carried`.
- `meals/service.py` → `home_summary`: `opened_with` and `month_to_close`.
- Tests in `backend/tests/statements/…`.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `router.ts`: `authenticated/previous-months`, linked from the Statement.
- `components/statement/previous-months-page.gts`; the Closed tag;
  `components/home/…`: Opened January with, and Close December.
- Tests in `web/tests/integration/components/{statement,home}/…` and the
  acceptance test.

## 9. After closing (slice 8)

- **Behaviours:** B59–B69.
- **Acceptance:** backend
  `backend/tests/statements/test_api.py::test_the_real_cook_bill_after_the_close_adjusts_the_open_month`;
  web `web/tests/acceptance/after-closing-test.ts` › the owner enters the real
  bill and a member sees the adjustment on My bill.
- **Tables:** new `adjustment`, in
  `backend/alembic/versions/<rev>_adjustments.py`.

### Backend

- `statements/models.py`: `Adjustment`; its import in `backend/alembic/env.py`;
  the migration.
- `statements/service.py`: `settle(month, cause)`: works the closed month out
  again, updates its lines with the old values in `change_log`, and writes each
  difference in the oldest open month, in the caller's transaction. `work_out`
  adds the open month's adjustments.
- `ledger/service.py`: calls it from confirming, correcting and returning an
  entry of a closed month, and from editing or removing its bill; refuses a
  date moved into or out of one.
- To avoid a circular import (`statements` reads `ledger`), the design sketch
  settles where the call is made before any code.
- Tests in `backend/tests/statements/…` and `backend/tests/ledger/…`.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `components/expenses/…`: Enter the real bill on a closed month's Estimated
  bill; remove a carried bill with a reason; the entry page says which month a
  correction goes to.
- `components/statement/…`: adjustment lines on My bill, the Corrected tag.
- Tests in `web/tests/integration/components/{expenses,statement}/…` and the
  acceptance test.

## 10. Custom deals and members with no room (slice 9)

- **Behaviours:** B70–B78.
- **Acceptance:** backend
  `backend/tests/statements/test_api.py::test_a_deal_is_paid_by_its_member_and_the_rest_is_shared`;
  web `web/tests/acceptance/custom-deals-test.ts` › the owner previews and saves
  a deal, then stops it.
- **Tables:** new `charge_override`; `change_log.entity` gains
  `charge_override`; in `backend/alembic/versions/<rev>_charge_overrides.py`.
  `expense_share` takes any bill type (no change to the table).

### Backend

- `statements/models.py`: `ChargeOverride`; its import in
  `backend/alembic/env.py`; the migration.
- `statements/deals.py`: list, preview, add and stop; `work_out` takes deals
  first and shares the rest; the preview is `work_out` with one deal more, so
  it can't disagree.
- `homes/service.py`: `set_rent_share` becomes the shares of any bill type.
- `statements/router.py`: `/deals…`; `accounts/router.py`:
  `PUT /members/{member_id}/bill-shares` instead of `/rent-share`.
- Tests in `backend/tests/statements/…` and `backend/tests/homes/…`.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `router.ts`: `authenticated/settings/deals`; its menu item.
- `components/settings/deals-page.gts`, `deal-form.gts`, `stop-deal-dialog.gts`.
- `components/members/rent-share-editor.gts` becomes `bill-shares-editor.gts`.
- The Deal tag on Statement and My bill.
- Tests in `web/tests/integration/components/{settings,members,statement}/…`
  and the acceptance test.

## 11. Rent page and rent changes (slice 10)

- **Behaviours:** B79–B89.
- **Acceptance:** backend
  `backend/tests/statements/test_api.py::test_a_room_lowered_is_covered_by_the_others`;
  web `web/tests/acceptance/rent-test.ts` › the owner lowers a room's rent from
  next month and sees the preview.
- **Tables:** new `rent_revision`; `home_rent`, `room_rent` and
  `charge_override` gain `rent_revision_id`; `change_log.entity` gains
  `rent_revision`; in `backend/alembic/versions/<rev>_rent_revisions.py`.

### Backend

- `homes/models.py`: `RentRevision`, `RentScope`, the links; its import in
  `backend/alembic/env.py`; the migration.
- `homes/rent.py`: Phase 2's landlord's rent change moves here and gains the
  room and member scopes; preview, save, remove with all its parts, history.
- `statements/service.py` → `work_out`: a member's own rent, and each change's
  gap by its policy.
- `statements/router.py`: `GET /rent`, `/rent/changes…`, instead of
  `/home/rent-changes…`; open to managers.
- Tests in `backend/tests/homes/…` and `backend/tests/statements/…`. **Tests
  that change:** Phase 2's rent change tests move to the new paths, and its
  403 for a manager goes (B89).

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `router.ts`: `authenticated/rent` (`?month=`); menu item **Rent**.
- `components/rent/rent-page.gts`, `change-rent-dialog.gts` (moved from
  `components/settings/` and extended), `rent-preview.gts`,
  `remove-rent-change-dialog.gts` (moved).
- `components/settings/home-page.gts` links to Rent; My bill's rent history.
- Tests in `web/tests/integration/components/{rent,settings,statement}/…` and
  the acceptance test.

## 12. Rent for the days stayed (slice 11)

- **Behaviours:** B90–B93.
- **Acceptance:** backend
  `backend/tests/statements/test_api.py::test_a_member_charged_by_days_pays_for_the_days_they_stayed`;
  web `web/tests/acceptance/rent-by-days-test.ts` › a manager charges a member
  by days stayed.
- **Tables:** none (`charge_override.by_days`, group 10).
- **End-to-end test of the phase:** `web/e2e/month-close.spec.ts`: a home whose
  last month is over closes it with an unpaid bill and an estimate, pays the
  bill in the new month, enters the real one, and the member reads the
  adjustment on My bill. A home can't be signed up in the past, so a helper in
  `web/e2e/helpers.ts` moves the new home's dates back one month with `psql` in
  the Compose database, as `codeSentTo` reads Redis.

### Backend

- `homes/rent.py`: set and take back; `work_out` counts the days from
  `membership_period` and shares the rest.
- `statements/router.py`: `PUT /rent/days/{membership_id}/{month}`.
- Tests in `backend/tests/statements/…`.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `components/rent/by-days-dialog.gts`, opened from a member's row.
- Tests in `web/tests/integration/components/rent/…`, the acceptance test and
  the end-to-end test.

## 13. Verify and document

- Run [validation.md](validation.md) in full: the October 2026 replay, the
  trial close on a **copy** of the development database, and
  `/security-review`; then the manual checks with the user.
- `specs/data-model.md`: this phase's tables from _planned_ to _built_, matched
  to the real migrations.
- `specs/tech-stack.md`: **Decided in Phase 6**; month close needs no
  background job (Stack summary's _(to confirm)_ loses it); remove the known
  limitations this phase resolves (no month close, earlier months' bills worked
  out live, a refund's missing warning, a room's rent corrected in place,
  corrections to a closed month); add new ones (a duplicate bill already paid
  can't be removed from a closed month; Ask members waits).
- `colivo-design/requirements.md`: change lines for FR-48 and FR-56 (Ask
  members in Phase 8), FR-78 (cash compared, not ticked), FR-90 (the oldest
  open month), FR-96 (a carried bill removed), FR-99 (bills carry from the 1st)
  and BR-9. `colivo-design/README.md`: no Utilities page.
- `README.md` if setup changed; `specs/roadmap.md`: Phase 6 `✅ Complete` with
  its "as built" note.
- Tell the user to run `/changelog` before merging.
