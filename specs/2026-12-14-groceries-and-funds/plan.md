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

## 7. No second read after saving (added 16 Dec 2026)

From the manual check of group 2: groups 7–10 are built before Verify
(now group 17), and Phase 4 is merged only after them.

- **Behaviours:** B37.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_saving_confirmed_groceries_answers_the_months_new_total`;
  web `web/tests/acceptance/groceries-test.ts` › the owner saves groceries
  and the total changes with no second read.
- **Tables:** none.

### Backend

- `ledger/service.py`: the month's confirmed grocery total for an entry's
  date (the one `GET /entries` already uses).
- `ledger/router.py`: `POST /entries/groceries` and
  `POST /entries/{entry_id}/confirm` answer `month_total`
  (a new `EntryOut` field, filled in the service; the router is unchanged).
- Tests in `backend/tests/ledger/test_api.py`.

### Contract

- Export `api/openapi.json`, `make api-types`.

### Web

- `services/entries.ts`: `saveGroceries` and `confirm` put a confirmed
  entry in the cached month in its place (as `showWaiting`) and set the
  total from the answer; `totalsChanged` no longer reads the month, only
  marks the meal month stale. **Tests that change:** T2.4 (a confirmed save
  reads the month again).

## 8. Items with prices (added 16 Dec 2026)

- **Behaviours:** B38, B39.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_groceries_saved_as_priced_items_count_their_sum`;
  web `web/tests/acceptance/groceries-test.ts` › a member adds groceries as
  three priced items.
- **Tables:** `entry_item` (new: `id`, `entry_id`, `position`, `name`,
  `price`, `created_at`; UNIQUE `(entry_id, position)`; CHECK `price > 0`,
  name 1–100), in `backend/alembic/versions/<rev>_entry_items.py`.

### Backend

- `ledger/models.py`: `EntryItem`; the group's migration.
- `ledger/schemas.py`: `LineIn` (`name`, `price`); `GroceryIn` takes
  `amount` and `items`, or `lines`, never both (a `model_validator`);
  `EntryOut.lines`.
- `ledger/service.py`: record groceries with lines (amount = their sum,
  then the same paid-from, split and cap path); list and read entries with
  their lines (one query for the month, not one per entry).
- Tests in `backend/tests/ledger/{test_service,test_api,test_models}.py`.

### Contract

- Export `api/openapi.json`, `make api-types`.

### Web

- `components/expenses/add-groceries.gts`: **+ Add item** lines (name,
  price, ×), the Amount turning into the running sum once a line exists;
  sends `lines` instead of `amount` and `items`.
- `utils/entries.ts`: an entry's item names for rows and Needs you; the
  running sum (display only, the one sum the web makes).
- Tests in `web/tests/unit/utils/…`,
  `web/tests/integration/components/expenses/…` and the acceptance test.

## 9. The entry page, editing and deleting (added 16 Dec 2026)

- **Behaviours:** B40–B42.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_a_waiting_entry_is_edited_then_deleted_and_its_history_keeps_both`;
  web `web/tests/acceptance/entry-test.ts` › a member opens their waiting
  entry, edits it and deletes it.
- **Tables:** `entry.status` gains `deleted`; `entry` gains `delete_reason`
  and `delete_note` with CHECK `(status = 'deleted') = (delete_reason IS NOT
NULL)`; the confirmed and waiting indexes are unchanged (a deleted entry
  is neither), in `backend/alembic/versions/<rev>_entry_delete.py`.

### Backend

- `ledger/models.py`: `EntryStatus.DELETED`, `DeleteReason`, the columns
  and CHECKs; the group's migration.
- `ledger/schemas.py`: `GroceryEditIn`, `DeleteIn`, `HistoryOut`;
  `EntryOut` gains `delete_reason`, `delete_note`, `can_edit`,
  `can_delete`.
- `ledger/service.py`: read one entry with its history (from
  `history/`); edit a waiting grocery entry (who may, the cap again under
  the buyer's lock not counting the entry, replace its lines, `change_log`
  with old and new values); delete (who may, by status; reason; history);
  the month's list leaves deleted entries out; cash per holder already
  counts only waiting and confirmed spends (a test pins it).
- `ledger/router.py`: `GET /entries/{entry_id}`, `PUT /entries/{entry_id}`,
  `POST /entries/{entry_id}/delete`.
- Tests in `backend/tests/ledger/{test_service,test_api,test_models}.py`.

### Contract

- Export `api/openapi.json`, `make api-types`.

### Web

- `router.ts`: `authenticated/expenses/entry` at `/expenses/entries/:id`.
- `data/builders/entries.ts`: get, edit and delete; `services/entries.ts`:
  edit and delete update the cached entry from the answer (a deleted one
  leaves the cached month; a confirmed one marks totals as group 7).
- `components/expenses/entry-page.gts` (`WebEntryHistory.html`): the entry
  card, items, receipt, status, Edit, Delete, Confirm, Reject, Withdraw,
  the History table; `delete-dialog.gts` (reasons, note).
- `components/expenses/add-groceries.gts`: filled from an entry for Edit,
  sending `PUT`.
- `components/expenses/groceries-page.gts`: a row opens the entry page;
  Needs you's entry rows gain **Details ›**.
- Tests in `web/tests/integration/components/expenses/…` and the
  acceptance test.

## 10. Home: quick add and Your entries (added 16 Dec 2026)

- **Behaviours:** B43, B44.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_my_rejected_and_deleted_entries_are_my_updates`;
  web `web/tests/acceptance/groceries-test.ts` › a member adds groceries from
  Home and later sees them rejected on Home.
- **Tables:** none.

### Backend

- `ledger/constants.py`: `ENTRY_UPDATES_DAYS = 30`.
- `ledger/service.py`: my entries someone else rejected or deleted since
  then, latest first.
- `ledger/router.py`: `GET /entries/updates`.
- Tests in `backend/tests/ledger/{test_service,test_api}.py`.

### Contract

- Export `api/openapi.json`, `make api-types`.

### Web

- `components/home/quick-actions.gts`: **Add groceries** opening
  `add-groceries.gts` in a dialog.
- `components/home/your-entries.gts`; the index route reads
  `GET /entries/updates` on every visit (as Needs you).
- Tests in `web/tests/integration/components/home/…` and the acceptance
  test.
- **End-to-end:** `web/e2e/groceries-and-funds.spec.ts` gains: Maruf adds
  priced items from Home, edits one, Hijam rejects it, Maruf sees it on
  Your entries; the owner deletes a confirmed entry and the cost per meal
  drops.

## 11. Fixes, the entry page and I put in (added 20 Dec 2026)

From the manual check of groups 7–10 (20 Dec 2026). Editing confirmed
entries and a member recording groceries for another member moved to
Phase 5 (requirements.md → Out of scope).

- **Behaviours:** B45–B51.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_what_others_recorded_for_me_is_on_my_updates_and_my_put_in`;
  web `web/tests/acceptance/groceries-test.ts` › the owner adds groceries
  for Maruf; Maruf sees them on Your entries, opens them, sees the receipt
  and goes back to Expenses.
- **Tables:** none.

### Backend

- `ledger/schemas.py`, `ledger/service.py`: `EntryOut.receipt_url` and
  `receipt_type` in an entry's own answers, null in lists, from
  `files_service.file_url` and the attachment row (B47; agreed at the
  group 11 sketch instead of `LinkOut.content_type`).
- `ledger/service.py`: the updates also list groceries and money put in
  someone else recorded for me in `ENTRY_UPDATES_DAYS` (B50); each fund's
  `put_in_by`, the month's confirmed and waiting money put in per member
  (B51).
- `ledger/schemas.py`: `PutInByOut` (`member`, `confirmed`, `waiting`);
  `FundOut.put_in_by`.
- Tests in `backend/tests/files/…` and
  `backend/tests/ledger/{test_service,test_api}.py`.

### Contract

- Export `api/openapi.json`, `make api-types`.

### Web

- `components/expenses/add-groceries.gts`: the item rows keyed by
  position, so typing keeps the field (B45).
- `components/expenses/groceries-page.gts`: the row opens the entry, its
  own buttons excepted; the items as the link; no Open column (B46).
- `components/expenses/entry-page.gts`: the receipt as a picture or a PDF
  tile from a fresh link, opening in a new tab (B47); "‹ Expenses" to the
  entry's month (B48).
- `components/expenses/delete-dialog.gts` (or the entry page): to Expenses
  at the entry's month after a delete (B49).
- `utils/entries.ts` (`updateText`) and `components/home/your-entries.gts`:
  the "added for you" and "recorded … you put in" rows (B50).
- `components/home/home-stats.gts`: **I put in** from my `put_in_by` row
  of the grocery fund (B51).
- Tests in `web/tests/integration/components/{expenses,home}/…`,
  `web/tests/unit/utils/entries-test.ts` and the acceptance test.
- **End-to-end:** `web/e2e/groceries-and-funds.spec.ts`: the delete step
  checks it lands on Expenses.

## 12. Keepers, whose money and the Funds name (added 20 Dec 2026)

From the user's questions on funds (20 Dec 2026): managers choose keepers,
keepers come first, anyone names whose money is put in, and the Funds tab
is called Funds and shows the home fund. Handovers stay between holders
(requirements.md → group 12).

- **Behaviours:** B52–B56.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_a_manager_chooses_a_keeper_who_confirms_money_put_in_for_another_member`;
  web `web/tests/acceptance/funds-test.ts` › a manager makes Maruf a
  keeper, then puts Shusil's money in to him.
- **Tables:** none.

### Backend

- `ledger/router.py`: `PUT /funds/{fund_id}/keepers` takes
  `OwnerOrManagerDep` (B52); `POST /entries/fund-in` drops the
  `NOT_YOUR_MONEY_IN` 403 (B54); `ledger/constants.py` loses it.
- `ledger/service.py`: `set_keepers` for the owner or a manager (B52); a
  fund's holders sorted keepers first, then the owner and managers, each
  A to Z (B53; the web lists them in the API's order, so no web change); money put in refuses a member named who has left, with the
  same check as groceries' Bought by (B54).
- Tests in `backend/tests/ledger/{test_service,test_api}.py`.

### Contract

- Export `api/openapi.json`, `make api-types` (no shape change expected).

### Web

- `components/settings/funds-page.gts` and its route: managers get the
  chips and Save (B52); the title reads **Funds** (B55).
- `components/layout/app-shell.gts`: the settings nav reads **Funds**;
  `components/expenses/expenses-tabs.gts`: the tab reads **Funds** (B55).
- `routes/authenticated/expenses.ts`: reads the current members for
  everyone (`choosesMembers` goes), for Whose money (B54).
- `components/funds/put-money-in.gts`: **Whose money** for everyone, me
  first and chosen at the start, sent as `member_id` when it is not me;
  the confirm text follows the holder as before (B54).
- `utils/funds.ts`: `homeFundNote(fund)`, moved from `home-stats.gts`, so
  Home and the Funds tab word it once (B56).
- `components/funds/funds-page.gts`: the **Home fund** stat card (B56).
- Tests in `web/tests/integration/components/{settings,funds,expenses,layout,home}/…`,
  `web/tests/unit/utils/funds-test.ts` and the acceptance test.
- **End-to-end:** `web/e2e/groceries-and-funds.spec.ts` follows the new
  names (Funds tab).

## 13. Who paid what (added 21 Dec 2026)

From the user's check of the funds (21 Dec 2026): each source's amount on
the entry page, one total of what I paid, and both funds under Paid from
(requirements.md → group 13).

- **Behaviours:** B57–B59.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_home_summary_adds_my_money_put_in_and_my_pocket`;
  web `web/tests/acceptance/home-test.ts` › Home shows what I paid, from the
  fund and my pocket.
- **Tables:** none.

### Backend

- `meals/schemas.py`, `meals/service.py`, `meals/router.py`:
  `GET /home/summary` (B58). It lives in `meals`, which already reads both
  the homes and the ledger; the cost per meal uses the same function as
  `GET /meals`.
- `ledger/service.py`: `paid_by(member, month)`, my confirmed money put in
  and pocket parts, and what waits (B58). `put_in_by`, `amount_put_in` and
  `PutInByOut` go: nothing else reads them.
- Tests in `backend/tests/ledger/…` and `backend/tests/meals/…`.

### Contract

- Export `api/openapi.json`, `make api-types`.

### Web

- `utils/entries.ts` and `components/expenses/entry-page.gts`: one line per
  source that paid, from `shared_part` and `pocket_part` (B57).
- `data/builders/home.ts`, a `home-summary` service and
  `components/home/home-stats.gts`: the stat cards from the summary, **I
  paid** instead of I put in (B58). Home stops reading `GET /meals`. The
  summary is read from the API each time Home opens, and again after a save
  on Home.
- `utils/entries.ts` (`paidFromOptions`), `components/ui/select.gts` (an
  option that can't be chosen) and `components/expenses/add-groceries.gts`:
  both funds always listed (B59).
- Tests in `web/tests/integration/components/{expenses,home,ui}/…`,
  `web/tests/unit/utils/entries-test.ts` and the acceptance test.

## 14. Fewer, faster requests (added 21 Dec 2026)

From the user's check of the funds (21 Dec 2026): Expenses reads the funds
only where they show, a save is not followed by a read, and Home no longer
freezes (requirements.md → group 14).

- **Behaviours:** B60–B64.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_giving_money_answers_the_funds_as_they_are_now`;
  web `web/tests/acceptance/one-request-test.ts` › putting money in shows
  the new cash with one request.
- **Tables:** none.

### Backend

- `ledger/service.py`: the cash of every holder and shopper from grouped
  sums, and the entries' names, funds and items read together, so `GET
/funds` and `GET /entries` take a fixed number of queries (B62). First, as
  a refactor under the existing tests; the per-person `held_cash` and
  `given_cash` stay for the cap under its lock.
- `ledger/schemas.py`, `service.py`, `router.py`: `spendable_by` in
  `EntriesOut` (B60); `SavedEntryOut` with `funds` and `spendable_by` from
  every save, decision, edit and delete (B61).
- Tests in `backend/tests/ledger/{test_service,test_api}.py`.

### Contract

- Export `api/openapi.json`, `make api-types`.

### Web

- `routes/authenticated/expenses.ts`: entries and members only;
  `routes/authenticated/expenses/{funds,give,handover}.ts` read the funds
  (B60). Add groceries takes one `@spendableBy` instead of the holders, home
  holders and shoppers.
- `services/{entries,funds}.ts`: a save's `funds` go in the cache and on
  screen; the read stays only for another month on screen (B61).
- `routes/authenticated/index.ts`: waits for nothing after `/me` but the
  session; each card starts its own read. A small
  `components/ui/loading-card.gts` shows the placeholder, or the error with
  **Try again** (B63).
- `components/home/…`: `GET /funds` for members only; Needs you's entries
  for everyone, with no second round for holders; Put money in and Quick
  actions read the members, and Quick actions the entries' `spendable_by`,
  on opening (B64).
- Look up the installed WarpDrive's request-state API (find-docs) before the
  design sketch.
- Tests in `web/tests/integration/components/{home,expenses,funds,ui}/…` and
  `web/tests/acceptance/{one-request,home,expenses,funds}-test.ts`.

## 15. Money given and others' money, confirmed (added 21 Dec 2026)

From the user's check of the funds (21 Dec 2026): the shopper confirms money
given, and a member confirms money someone else put in for them before the
holder does (requirements.md → group 15).

- **Behaviours:** B65–B70.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_a_member_then_the_holder_confirm_money_someone_else_put_in`;
  web `web/tests/acceptance/funds-test.ts` › Maruf confirms money given to
  him on Home, then spends it.
- **Tables:** `entry.member_confirmed_at`, in `<rev>_member_confirms.py`.
  Money put in already waiting, recorded by someone else, gets its
  `created_at`, so it goes on waiting for its holder only.

### Backend

- `ledger/service.py`: `record_give` saves `waiting`; a waiting give is
  locked in its giver's cash and not yet the shopper's (B65, B66). One
  function, `waits_for(entry)`, answers whose turn it is; `is_confirmer` and
  `check_confirmer` use it (B65, B68). `confirm_entry` sets
  `member_confirmed_at` when the member confirms first, with its
  `change_log` row (B68, B69). `still_holds` counts what waits for the
  member to confirm (B70).
- `ledger/models.py`: the column and its CHECK (B68).
- `ledger/schemas.py`: `EntryOut.waiting_for` (B67).
- Tests in `backend/tests/ledger/{test_service,test_api,test_models,test_migration}.py`.

### Contract

- Export `api/openapi.json`, `make api-types`.

### Web

- `utils/entries.ts` (`waitingText`), `components/home/needs-you.gts` and
  `components/expenses/entry-actions.gts`: money given and my money put in
  by someone else, with Confirm and Not received or Reject (B65, B68).
- `components/expenses/entry-status.gts` and `components/funds/funds-page.gts`:
  "Waiting for Maruf"; the giver's locked cash (B65, B67).
- `components/funds/{give-money-page,put-money-in}.gts`: who confirms, before
  sending (B65, B68).
- Tests in `web/tests/integration/components/{home,funds,expenses}/…`,
  `web/tests/unit/utils/entries-test.ts` and the acceptance test.
- **End-to-end:** `web/e2e/groceries-and-funds.spec.ts`: Maruf confirms the
  money given before spending it.

## 16. Who added it, and requests only where needed (added 21 Dec 2026)

From the user's manual check of group 15 (21 Dec 2026): each page of
Expenses asks only for what it shows, entries say who added them, Give money
has a way back, and logging out asks nothing (requirements.md → group 16).

- **Behaviours:** B71–B76.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_money_put_in_says_who_added_it_their_role_and_when`;
  web `web/tests/acceptance/funds-test.ts` › reloading Funds asks only for
  the funds, and money put in says who added it.
- **Tables:** none.

### Backend

- `ledger/schemas.py`, `service.py`: `EntryOut.created_by_role` and
  `created_at`, from the members and entries already read, so no new query
  (B74).
- Tests in `backend/tests/ledger/{test_service,test_api}.py`.

### Contract

- Export `api/openapi.json`, `make api-types`.

### Web

- `routes/authenticated/expenses.ts` keeps only the month; the entries, and
  the members for the owner and managers, move to
  `routes/authenticated/expenses/index.ts`; `give.ts` reads the members with
  the funds; `funds.ts` and `handover.ts` read only the funds (B71).
- `components/funds/put-money-in.gts`: its members are read when it opens, as
  Home's Put money in does (B71).
- `utils/months.ts`: the months from a first month to this one;
  `components/expenses/expenses-header.gts` uses it with the URL's month
  (B72).
- `services/entries.ts`: after a save, "the month on screen" can no longer
  come from the entries alone, as Funds opens without them; it is
  Expenses' month (B61 stays true).
- `templates/authenticated/expenses/give.gts`: `ui/page-header.gts` with
  "‹ Funds" (B73).
- `components/funds/funds-page.gts` and
  `components/expenses/groceries-page.gts`: Added by; Bought by (B74, B75).
- `services/session.ts`: `landing()` answers log-in without asking, once,
  after `logOut()` or `expire()` (B76); a role change empties Groceries
  before the cache, so its rows never outlive their records (B71).
- **Existing test that changes:** `web/tests/acceptance/expenses-test.ts` ›
  Expenses reads the funds only once the Funds tab opens…: a member's
  Groceries no longer asks for the members.
- Tests in `web/tests/acceptance/{expenses,funds,log-out}-test.ts`,
  `web/tests/integration/components/{expenses,funds}/…` and
  `web/tests/unit/{utils,services}/…`.

## 17. Verify and document

- **Behaviours:** B77 (added 22 Dec 2026, from `/security-review`): confirming
  sends the entry's `updated_at` as it was seen; an entry edited since is
  refused with 409 and shown again. No table changes.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_groceries_edited_after_the_manager_saw_them_are_not_confirmed`;
  web `web/tests/integration/components/home/needs-you-test.gts` › groceries
  edited since are not confirmed, and the row shows them as they are now.

- Run [validation.md](validation.md) in full: automated checks, the
  Phase 3c data migration check, `/security-review`, then the manual checks
  with the user.
- `specs/data-model.md`: `fund`, `fund_keeper` and `entry` from _planned_
  to _built_, matched to the real migrations; the change log row.
- `specs/tech-stack.md`: **Decided in Phase 4** (the `ledger` module
  replacing the planned `groceries` and `payments`; entries with
  client-made ids; the cap under the spender's row lock; cash per holder
  summed from entries); **Known limitations** (only a waiting entry is edited
  and only groceries are deleted until Phase 5's corrections; a member
  records only groceries they bought until Phase 5; one shared source per
  entry, and only cash the buyer holds; no payment method on money put in; the
  home fund gets cash only from the grocery fund until Phase 5; nobody is
  told until the Inbox, Phase 8, besides Home's Your entries); remove "Cost per meal shows '—'".
- `colivo-design/requirements.md`: change lines where the build differs
  (FR-75: put money in from Funds until I paid; the Use a grocery fund
  switch left out; FR-62 and FR-63: the owner **or a manager** chooses fund
  keepers, as FR-64 and the role table say; FR-75: money put in names whose
  money it is, and that member confirms it first when someone else records
  it; FR-69: the shopper confirms money given).
- `README.md` if setup changed; `specs/roadmap.md`: Phase 4 `✅ Complete`
  with an "as built" note.
- Tell the user to run `/changelog` before merging.
