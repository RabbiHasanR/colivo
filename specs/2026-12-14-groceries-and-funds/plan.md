# Phase 4 — Groceries and Funds: Plan

Branch: `phase-4-groceries-and-funds`, from `main` after Phase 3c's merge,
pushed early with a draft pull request.

Each group is built with `/tdd` as in
[testing-workflow.md → Build time](../testing-workflow.md#build-time-tdd-one-planmd-group-per-run):
Gate 2 on `tests.md`, then backend → contract → web, one test at a time.
Group 1 is groundwork (no **Behaviours:** line): no tests, one commit, then
stop for review.

Per-behaviour gate: `make test-fast`, `make lint` and `make format-check`
green, then a conventional commit (e.g. `feat(ledger): a member records
groceries from their pocket`, `feat(web): show the cost per meal`) with no
Co-Authored-By or AI attribution lines.

## 1. Groundwork

Docs, constants and an empty module. Commit: `chore: add phase 4
groceries and funds groundwork`.

- Fetch current docs with `ctx7`, at the installed versions: SQLModel and
  SQLAlchemy (`with_for_update`, partial unique indexes with
  `postgresql_where`, `func.sum` with `case`, `Numeric` as `Decimal`),
  Alembic (`op.create_table`, `op.bulk_insert` or `op.execute` for seeding
  the two funds, replacing a CHECK), Pydantic (`condecimal` /
  `Annotated[Decimal, Field(gt=0, decimal_places=2)]`, `model_validator`),
  FastAPI (201 versus 200 from one route), Ember and WarpDrive (request
  builders, updating cached records from a response), Tailwind CSS (tabs,
  right-aligned money columns), MSW, Playwright (uploading a file).
- `backend/app/modules/ledger/` with `__init__.py`, empty `models.py`,
  `schemas.py`, `service.py`, `router.py` (each with its docstring), and
  `constants.py`: `GROCERY_FUND_LOW = Decimal("500")` and the messages
  ("Can't save: not enough money.", "You can't give more than the cash you
  hold.", "Can't send: more than you hold.", "{name} still holds
  ৳{amount}. They hand it over first.").
- Register the `ledger` router in `backend/app/api/api_v1.py`; import its
  models in `backend/alembic/env.py`.
- No new setting, env var, dependency or Compose change.
- Check: `make test-fast`, `make lint`, `make format-check` still green.

## 2. Groceries from your own pocket and the cost per meal (slice 1)

- **Behaviours:** B1–B11.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_a_member_records_groceries_and_once_confirmed_they_set_the_cost_per_meal`;
  web `web/tests/acceptance/groceries-test.ts` › a member adds groceries and
  the owner confirms them on Home.
- **Tables:** `entry` (new: `kind` `grocery`; `id`, `home_id`,
  `occurred_on`, `amount`, `pocket_part`, `member_id`, `note`,
  `receipt_id`, `status`, `created_by`, `decided_by`, `decided_at`,
  `reject_reason`, `reject_note`, and its three indexes on confirmed,
  waiting and a member's entries); `attachment.purpose` gains `receipt`;
  `change_log.entity` gains `entry`; in
  `backend/alembic/versions/<rev>_groceries.py`.

### Backend

- `ledger/models.py`: `EntryKind` (`grocery`), `EntryStatus`,
  `RejectReason` and `Entry`, with its CHECKs and indexes;
  `files/models.py`: `AttachmentPurpose.RECEIPT`; `files/rules.py`: its
  rule (images or PDF, 10 MB, any role, not encrypted) and who may view a
  receipt (every member of the home); `history/models.py`:
  `ChangeEntity.ENTRY`; the group's migration.
- `ledger/schemas.py`: `GroceryIn` (`id`, `member_id?`, `occurred_on`,
  `amount`, `items`, `receipt_id`, `paid_from` = `pocket`), `RejectIn`,
  `EntryOut`, `EntriesOut` (`entries`, `total`).
- `ledger/service.py`: record groceries (the date rule, the receipt ready,
  of this home and unused, the same id again), who confirms an entry
  (FR-75), confirm, reject, withdraw, list a month's entries, list the
  entries waiting for me, the month's confirmed grocery total; history.
- `ledger/router.py`: `POST /entries/groceries`, `GET /entries`,
  `GET /entries/waiting`, `POST /entries/{entry_id}/confirm`,
  `/reject`, `/withdraw`; a member naming another member is 403 here.
- `meals/service.py` and `meals/schemas.py`: `meal_month` passes the
  month's confirmed groceries (from `ledger/service.py`) to
  `cost_per_meal`; By member rows gain `cost`.
- Tests in `backend/tests/ledger/{test_service,test_api,test_models}.py`,
  `backend/tests/meals/test_service.py` (the October 2026 replay) and
  `backend/tests/files/test_api.py`. **Tests that change:** Phase 3's B25
  tests (the cost per meal is `None` before groceries).

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `router.ts`: `authenticated/expenses` (the Groceries tab); a nav item
  **Expenses** for everyone in `components/layout/app-shell.gts`.
- `data/builders/entries.ts`: the six requests; `data/schemas.ts`: an
  `entry` resource.
- `services/entries.ts`: read a month's entries and the waiting ones; save,
  confirm, reject and withdraw, updating the cached entry from the answer
  with no second read.
- `components/expenses/groceries-page.gts` (title, month picker, tabs,
  filters, the table, the month total), `add-groceries.gts` (Amount, Items,
  Bought by for the owner and managers, Paid from, the receipt through the
  existing upload pieces, the "saved right away" line),
  `reject-dialog.gts` (reasons and note, `WebReject.html`),
  `entry-row-actions.gts` (Confirm, Reject, Withdraw).
- `components/meals/change-requests.gts` or a sibling on Home's Needs you:
  entries waiting for me with Confirm and Reject; the index route reads
  them fresh on every visit (as meal requests).
- `components/meals/cost-card.gts` and `by-member.gts`: the cost per meal
  and the Cost column; `utils/money.ts` for ৳ with 2 decimals.
- Tests in `web/tests/unit/utils/…`,
  `web/tests/integration/components/{expenses,meals}/…` and the acceptance
  test. **Tests that change:** Phase 3's "—" tests of the cost card and By
  member.

## 3. Funds and fund keepers (slice 2)

- **Behaviours:** B12–B15.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_the_owner_chooses_the_grocery_fund_keepers`;
  web `web/tests/acceptance/funds-test.ts` › the owner adds a fund keeper on
  Settings → Funds.
- **Tables:** `fund` and `fund_keeper` (new); two fund rows for every
  existing home; `change_log.entity` gains `fund_keeper`; in
  `backend/alembic/versions/<rev>_funds.py`.

### Backend

- `ledger/models.py`: `FundKind`, `Fund`, `FundKeeper`, their CHECKs and
  indexes; `history/models.py`: `ChangeEntity.FUND_KEEPER`; the group's
  migration, seeding the two funds per home.
- `ledger/service.py`: `add_starting_funds` (called from sign-up beside
  `bills/service.py`'s starting bills); a home's funds; the fund's current
  keepers; set the keepers (add, end), with history; who holds a fund (the
  owner, managers, its keepers).
- `ledger/router.py`: `GET /funds`, `PUT /funds/{fund_id}/keepers`
  (`OwnerDep`).
- `accounts/service.py` (`sign_up`): the new home gets its funds.
- Tests in `backend/tests/ledger/{test_service,test_api,test_models}.py`
  and `backend/tests/accounts/test_api.py`. **Tests that change:** any test
  pinning the rows a new home starts with.

### Contract

- Export `api/openapi.json`, `make api-types`.

### Web

- `router.ts`: `authenticated/settings/funds`; a **Funds** link in the
  settings nav for the owner.
- `data/builders/funds.ts`, `services/funds.ts`: read the funds once and
  keep them cached; save keepers from the answer.
- `components/settings/funds-page.gts` (`WebSetGroceryFund.html`): each
  fund's keepers with ✓ and "+ Maruf", the owner-and-managers note, Save.
- Tests in `web/tests/integration/components/settings/…` and the
  acceptance test.

## 4. Money put in and spending from the fund (slice 3)

- **Behaviours:** B16–B24.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_money_put_in_is_confirmed_by_its_holder_who_then_spends_it_on_groceries`;
  web `web/tests/acceptance/funds-test.ts` › a member puts money in, the
  keeper confirms it and spends from the fund.
- **Tables:** `entry` gains `shared_from` (`held`), `fund_id`,
  `holder_id` and the kind `fund_in`, with their CHECKs and the
  `entry(home_id, fund_id)` index, in
  `backend/alembic/versions/<rev>_fund_cash.py`.

### Backend

- `ledger/models.py`: `SharedFrom` (`held`), the new columns, kind and
  CHECKs; the group's migration.
- `ledger/service.py`: cash per holder (BR-23) for a fund, a person and a
  pocket, summed from entries (confirmed money in; waiting or confirmed
  money out); record money put in (holder named; confirmed when I am the
  holder); confirmed only by the holder; groceries `paid_from =
grocery_fund`, with or without the pocket, the shared part defaulting to
  all available, capped under a `FOR UPDATE` lock on the buyer's
  `membership` row; the fund page's figures for a month; the Running low
  flag.
- `ledger/schemas.py`: `FundInIn`; `GroceryIn` gains `with_pocket`,
  `shared_part?`; `FundOut` gains `total`, `holders`, `put_in`, `spent`,
  `running_low`.
- `ledger/router.py`: `POST /entries/fund-in`; `GET /funds` with `month`.
- Tests in `backend/tests/ledger/{test_service,test_api,test_models}.py`,
  including two spends at once in separate sessions (B22).

### Contract

- Export `api/openapi.json`, `make api-types`.

### Web

- `router.ts`: `authenticated/expenses/funds` (the Grocery fund tab).
- `components/funds/funds-page.gts` (`WebGroceryFund.html`): the cards, who
  holds the funds, money put in, spent from the fund; `put-money-in.gts`
  (fund, amount, who got it, receipt).
- `components/expenses/add-groceries.gts`: Paid from gains "Grocery fund
  (৳140)" and "Grocery fund + their pocket" for a holder, with the shared
  part and the "Can't save: not enough money" refusal.
- `components/funds/you-hold-card.gts` on Home (`WebKeeperHome.html`): the
  grocery fund you hold, I spent from the fund, + Money put in, the in and
  out table; Needs you lists money put in waiting for me.
- Tests in `web/tests/integration/components/{funds,expenses}/…` and the
  acceptance test.

## 5. Give money for groceries and leftover (slice 4)

- **Behaviours:** B25–B29.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_a_holder_gives_money_the_shopper_spends_it_and_hands_the_rest_back`;
  web `web/tests/acceptance/funds-test.ts` › a keeper gives grocery money
  and the shopper hands the leftover back.
- **Tables:** `entry` gains the kinds `give` and `handover` and
  `shared_from` `given`, with the CHECK that a give or handover names two
  different people, in `backend/alembic/versions/<rev>_given_money.py`.

### Backend

- `ledger/models.py`: the kinds, the value and CHECKs; the group's
  migration.
- `ledger/service.py`: give (from the giver's held cash, capped under the
  giver's lock, saved confirmed); a shopper's given money left; groceries
  `paid_from = given`, with or without the pocket; hand back leftover (a
  handover from `given` to a grocery fund holder, locked until confirmed,
  "Not received" releases it); with-shoppers figures.
- `ledger/schemas.py`: `GiveIn`, `HandoverIn` (`from = given` in this
  group); `FundOut.with_shoppers`.
- `ledger/router.py`: `POST /entries/give` (holders only),
  `POST /entries/handover` (a shopper's hand-back).
- Tests in `backend/tests/ledger/{test_service,test_api,test_models}.py`.

### Contract

- Export `api/openapi.json`, `make api-types`.

### Web

- `router.ts`: `authenticated/expenses/give`.
- `components/funds/give-money-page.gts` (`WebGiveMoney.html`, the For
  groceries half): cash you hold, who is shopping, amount, money with
  members now.
- `components/expenses/add-groceries.gts`: "Grocery money given (৳500)" and
  "Grocery money given + their pocket".
- `components/funds/hand-back-dialog.gts`: the shopper's leftover to a
  holder.
- `components/funds/funds-page.gts`: With shoppers; `you-hold-card.gts`:
  Give for groceries and "Plus ৳500 given to Maruf".
- Tests in `web/tests/integration/components/{funds,expenses}/…` and the
  acceptance test.

## 6. Handovers, the home fund and removing a holder (slice 5)

- **Behaviours:** B30–B35.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_cash_is_handed_over_and_a_holder_is_removed_only_after`;
  web `web/tests/acceptance/funds-test.ts` › a keeper hands cash to the
  owner, who confirms, then removes the keeper.
- **Tables:** `entry.to_fund_id` with its CHECKs (another fund, handovers
  only; a handover to yourself only between funds, replacing group 5's
  two-people CHECK), in `backend/alembic/versions/<rev>_handovers.py`.

### Backend

- `ledger/models.py`: `to_fund_id`; the group's migration.
- `ledger/service.py`: a handover of held cash between holders of one fund;
  between funds (owner or manager, to any holder of the other fund, saved
  confirmed when to themselves); groceries `paid_from = home_fund`;
  `still_holds(member)` (cash or given money in any fund, money put in or a
  handover waiting for them) for the removal check.
- `ledger/router.py`: `POST /entries/handover` for holders, `to_fund_id`
  for the owner and managers.
- `accounts/service.py` (`change_role`, `deactivate`) and
  `ledger/service.py` (ending a keeper): refused while `still_holds`.
- Tests in `backend/tests/ledger/{test_service,test_api}.py` and
  `backend/tests/accounts/test_api.py`.

### Contract

- Export `api/openapi.json`, `make api-types`.

### Web

- `router.ts`: `authenticated/expenses/handover`.
- `components/funds/handover-page.gts` (`WebHandover.html`): which fund,
  give it to, amount stepper, "You hold ৳X", optional photo, "Send to Rabbi
  to confirm" / "Can't send: more than you hold"; between funds for the
  owner and managers.
- `components/funds/you-hold-card.gts`: the home fund you hold, Hand over
  cash, "Handing to Rabbi · waiting"; Needs you lists handovers waiting for
  me, with Confirm and Not received.
- `components/expenses/add-groceries.gts`: "Home fund (৳1,620)" and "Home
  fund + their pocket".
- `components/members/…` deactivate and role dialogs, and
  `components/settings/funds-page.gts`: the "still holds" refusal
  (`WebConfirm.html`).
- Tests in `web/tests/integration/components/{funds,members,settings}/…`
  and the acceptance test.
- **End-to-end:** `web/e2e/groceries-and-funds.spec.ts`: the owner makes
  Shusil a grocery fund keeper; Maruf puts ৳2,000 in to Shusil, who
  confirms; Shusil gives Maruf ৳500; Maruf records ৳420 of groceries from
  it and hands ৳80 back, which Shusil confirms; the owner confirms Maruf's
  groceries and the cost per meal changes on Meals; Shusil hands the rest
  to the owner, who confirms, then removes her as keeper.

## 7. Verify and document

- Run [validation.md](validation.md) in full: automated checks, the
  Phase 3c data migration check, `/security-review`, then the manual checks
  with the user.
- `specs/data-model.md`: `fund`, `fund_keeper` and `entry` from _planned_
  to _built_, matched to the real migrations; the change log row.
- `specs/tech-stack.md`: **Decided in Phase 4** (the `ledger` module
  replacing the planned `groceries` and `payments`; entries with
  client-made ids; the cap under the spender's row lock; cash per holder
  summed from entries); **Known limitations** (no edit, correction or delete
  of an entry until Phases 5 and 8; no payment method on money put in; the
  home fund gets cash only from the grocery fund until Phase 5; nobody is
  told until the Inbox, Phase 8); remove "Cost per meal shows '—'".
- `colivo-design/requirements.md`: change lines where the build differs
  (FR-75: put money in from Funds until I paid; the Use a grocery fund
  switch left out).
- `README.md` if setup changed; `specs/roadmap.md`: Phase 4 `✅ Complete`
  with an "as built" note.
- Tell the user to run `/changelog` before merging.
