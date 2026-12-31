# Phase 5 — Bills and Payments: Plan

Branch: `phase-5-bills-and-payments`, from `main` after Phase 4's merge,
pushed early with a draft pull request.

Each group is built with `/tdd` as in
[testing-workflow.md → Build time](../testing-workflow.md#build-time-tdd-one-planmd-group-per-run):
Gate 2 on `tests.md`, then backend → contract → web, one test at a time.
Group 1 is groundwork (no **Behaviours:** line): no tests, one commit, then
stop for review.

Per-behaviour gate: `make test-fast`, `make lint` and `make format-check`
green, then a conventional commit (e.g. `feat(ledger): a member pays rent to
a home fund holder`, `feat(web): show bills to pay`) with no Co-Authored-By
or AI attribution lines.

## 1. Groundwork

Docs, constants and enums. Commit: `chore: add phase 5 bills and payments
groundwork`.

- Fetch current docs with `ctx7`, at the installed versions: SQLAlchemy
  (expression indexes such as `COALESCE(original_id, id)` with
  `postgresql_where`, `with_for_update` on two rows, self-referencing
  foreign keys), Alembic (replacing CHECK constraints, dropping a unique
  constraint and adding a partial unique index), Pydantic (discriminated
  unions for the edit and correction bodies, `model_validator`), FastAPI
  (one route with a union body), Ember and WarpDrive (updating cached
  records from a response, a second resource `bill`), Tailwind CSS (tags
  and stacked tables), MSW, Playwright.
- `backend/app/modules/ledger/constants.py`: the new messages ("Can't pay
  more than is left of this bill.", "Can't return more than is left on this
  entry.", "A new amount needs a new receipt.", "{name} would hold less
  than ৳0.", "Only one correction can wait at a time.", "Bills are paid
  from the home fund.").
- No new setting, env var, dependency or Compose change.
- Check: `make test-fast`, `make lint`, `make format-check` still green.

## 2. Payments into the home fund and I paid (slice 1)

- **Behaviours:** B1–B9.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_a_member_pays_rent_to_a_home_fund_holder_who_confirms_it`;
  web `web/tests/acceptance/i-paid-test.ts` › a member reports rent on I
  paid and the holder confirms it on Home.
- **Tables:** `entry` gains `paid_for`, `method`, `transaction_ref` with
  their CHECKs; in `backend/alembic/versions/<rev>_payments.py`.

### Backend

- `ledger/models.py`: `PaidFor`, `PaymentMethod`, the three columns and
  their CHECKs; the group's migration.
- `ledger/schemas.py`: `FundInIn` gains `paid_for`, `method`,
  `transaction_ref`; `EntryOut` gains them; the edit body becomes a union
  of groceries and payment in.
- `ledger/service.py`: money put in accepts the home fund with a purpose;
  editing a waiting payment in; Home's `paid_by` adds payments into the home
  fund; the removal check covers payments waiting in the home fund.
- `ledger/router.py`: `POST /entries/fund-in`, `PUT /entries/{entry_id}`
  changed.
- Tests in `backend/tests/ledger/{test_service,test_api,test_models}.py`.
  **Tests that change:** Phase 4's "money put in only into the grocery
  fund" test (400 `GROCERY_FUND_ONLY`), and any pinning `EntryOut`'s fields.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `router.ts`: `authenticated/i-paid` and `authenticated/expenses/payments/new`;
  nav item **I paid** in `components/layout/app-shell.gts`.
- `components/i-paid/i-paid-page.gts` (purpose picker, My recent),
  `payment-form.gts` (amount, method, transaction ID, Who got the money,
  receipt); groceries and the grocery fund reuse
  `components/expenses/add-groceries.gts` and `components/funds/put-money-in.gts`.
- `components/payments/record-payment-page.gts` (Member, Received by,
  Recent payments); Home's Quick actions gain **Record payment**.
- `components/funds/funds-page.gts`: Money put in's How shows purpose and
  method; `components/expenses/entry-page.gts`: a payment's purpose, method
  and transaction ID, and Edit while it waits.
- Tests in `web/tests/integration/components/{i-paid,payments,funds,expenses}/…`
  and the acceptance test.

## 3. Bills and Bills to pay (slice 2)

- **Behaviours:** B10–B22.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_a_bill_added_unpaid_is_marked_paid_from_the_home_fund`;
  web `web/tests/acceptance/bills-to-pay-test.ts` › the owner adds the
  cook's bill and a home fund holder marks it paid.
- **Tables:** new `bill`; `entry` gains kind `bill`, `bill_category_id`,
  `bill_id`, `paid_to_contact_id` and the index on `bill_id`;
  `change_log.entity` gains `bill`; in
  `backend/alembic/versions/<rev>_bills.py`.

### Backend

- `bills/models.py`: `Bill` with its CHECKs and index;
  `history/models.py`: `ChangeEntity.BILL`; `ledger/models.py`:
  `EntryKind.BILL`, the three columns and CHECKs; model imports in
  `backend/alembic/env.py`; the group's migration.
- `ledger/schemas.py`: `BillIn`, `BillEditIn`, `BillOut`, `BillsToPayOut`,
  `BillPaymentIn`; the edit body gains bills.
- `ledger/service.py`: add, edit and remove a bill (the paid and waiting
  floor, under a lock on the bill row); record a bill paid (on the spot or
  toward a bill; held cash or pocket or both; the bill's left and the
  spender's cash under their locks; Paid to defaulting to the category's
  contact; only the home fund); bills to pay (bills with something left,
  worked-out Landlord rent from `homes` and default estimates, earlier
  months, by class, free to spend, short by, already paid); who confirms a
  bill paid (the owner or a manager); the month's bills total; Home's
  `paid_by` adds bills from the pocket.
- `ledger/router.py`: `POST /bills`, `GET /bills`, `GET /bills/to-pay`,
  `PUT /bills/{bill_id}`, `POST /bills/{bill_id}/remove`,
  `POST /entries/bills`.
- Tests in `backend/tests/ledger/{test_service,test_api,test_models}.py`,
  including the October 2026 credits replay (B22).

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `data/builders/bills.ts`, `data/schemas.ts`: a `bill` resource;
  `services/bills.ts`.
- `router.ts`: `authenticated/expenses/bills` (the Bills tab) and
  `authenticated/bills-to-pay`; nav item **Bills to pay**.
- `components/bills/bills-tab.gts` (the table, the month total),
  `add-bill.gts` (Bill, Month, Amount, Due date, Note, Who paid, Paid from,
  Paid to, receipt), `bills-to-pay-page.gts` (Short by, Whom we owe, From
  \<month>, by class, Already paid), `mark-paid-dialog.gts` (with the actual
  amount on a worked-out line), `edit-bill-dialog.gts`,
  `remove-bill-dialog.gts` (beside Phase 2's settings dialog of the same
  name, which removes a category).
- `components/expenses/expenses-tabs.gts`: the Bills tab; entry page shows
  a bill paid's bill and Paid to.
- Tests in `web/tests/integration/components/bills/…` and the acceptance
  test.

## 4. Money given for a bill and I paid a bill (slice 3)

- **Behaviours:** B23–B27.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_money_given_for_a_bill_pays_it_with_the_pocket_for_the_rest`;
  web `web/tests/acceptance/pay-a-bill-test.ts` › a member given money for
  the cook pays it on I paid a bill.
- **Tables:** `entry`'s CHECK lets `give` carry `bill_id`; in
  `backend/alembic/versions/<rev>_bill_money.py`.

### Backend

- `ledger/models.py`: the CHECK change; the group's migration.
- `ledger/schemas.py`: `GiveIn` gains `bill_id`; `BillPaymentIn` takes
  `given`; `FundOut.with_shoppers` names the bill.
- `ledger/service.py`: a give from the home fund (a home fund holder, free
  to spend, names a bill with something left); a member's bill paid from
  given home fund money, their pocket or both; a member's bill paid on the
  spot; the hand-back of home fund money given.
- `ledger/router.py`: `POST /entries/give`, `POST /entries/bills` and
  `POST /entries/handover` changed.
- Tests in `backend/tests/ledger/{test_service,test_api}.py`.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `components/funds/give-money-page.gts`: the **To pay a bill** tab.
- `components/i-paid/pay-bill-page.gts` at `authenticated/i-paid/bill`
  (bill or category, Paid from, receipt); I paid's **A bill I paid**
  purpose opens it.
- `components/funds/money-given-card.gts`: bill money with **Pay ›** and
  **Hand back ›**; Bills to pay's **Give to a member** opens Give money with
  the bill chosen.
- Tests in `web/tests/integration/components/{funds,i-paid}/…` and the
  acceptance test.

## 5. Fix and resend, groceries for another member (slice 4)

- **Behaviours:** B28–B33.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_a_rejected_payment_is_fixed_and_sent_again`;
  web `web/tests/acceptance/fix-and-resend-test.ts` › a member fixes a
  rejected payment and sends it again.
- **Tables:** none.

### Backend

- `ledger/service.py`: editing a rejected entry by its sender with a new
  receipt sets it back to waiting (the rejection in `change_log`); a member
  naming another buyer, pocket only; `entry_updates` adds groceries I
  recorded for another member once decided.
- `ledger/router.py`: `PUT /entries/{entry_id}` and
  `POST /entries/groceries` changed (the 403 for naming another member
  goes).
- Tests in `backend/tests/ledger/{test_service,test_api}.py`. **Tests that
  change:** Phase 4's 403 for a member naming another buyer.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `components/expenses/entry-page.gts`: **Fix and send again** on a
  rejected entry for its sender, opening its edit form with a new receipt
  required.
- `components/expenses/add-groceries.gts`: Bought by for every member,
  Paid from limited to the buyer's pocket for someone else.
- `components/expenses/reject-dialog.gts`: the new line.
- `components/home/your-entries.gts`: the new rows.
- Tests in `web/tests/integration/components/{expenses,home}/…` and the
  acceptance test.

## 6. Return or exchange (slice 5)

- **Behaviours:** B34–B38.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_a_return_with_an_exchange_lowers_the_entry_and_the_pocket_part`;
  web `web/tests/acceptance/return-test.ts` › a member returns wire for a
  plug and the owner confirms it.
- **Tables:** `entry` gains kind `return`, `original_id`, `returned`,
  `taken`, `taken_receipt_id`, `return_reason`, the amount CHECK for
  returns and the index on `original_id`; in
  `backend/alembic/versions/<rev>_returns.py`.

### Backend

- `ledger/models.py`: `EntryKind.RETURN`, `ReturnReason`, the columns and
  CHECKs; the group's migration.
- `ledger/schemas.py`: `ReturnIn`; `EntryOut` gains the return fields and
  `returns`, `left_to_return`, `can_return`.
- `ledger/service.py`: record a return (under a lock on the original entry:
  left to return, pocket first, the shared part back to `held` or `given`);
  who confirms it; every total (the cost per meal's groceries, the bills
  total, cash per holder, Home's I paid) less confirmed returns.
- `ledger/router.py`: `POST /entries/{entry_id}/returns`.
- `meals/service.py`: the month's groceries come net of returns from
  `ledger`.
- Tests in `backend/tests/ledger/{test_service,test_api,test_models}.py`
  and `backend/tests/meals/test_service.py`.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `components/expenses/return-page.gts` at
  `authenticated/expenses/entries/return` (value returned, taken instead,
  reason, two receipts, Money back).
- `components/expenses/entry-page.gts`: **Return or exchange**, the returns
  under the entry, "Returned ৳450"; Groceries and Bills rows show it.
- Tests in `web/tests/integration/components/expenses/…` and the acceptance
  test.

## 7. Corrections (slice 6)

- **Behaviours:** B39–B46.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_a_members_correction_counts_only_once_confirmed`;
  web `web/tests/acceptance/correction-test.ts` › a member sends a
  correction and the owner confirms it.
- **Tables:** `entry.status` gains `replaced`; the unique on `receipt_id`
  becomes partial; two partial unique indexes (one counting version, one
  waiting correction); in `backend/alembic/versions/<rev>_corrections.py`.

### Backend

- `ledger/models.py`: `EntryStatus.REPLACED`, the indexes; the group's
  migration.
- `ledger/schemas.py`: `CorrectionIn` (the kind's body and `reason`);
  `EntryOut` gains `replaced_by`, `pending_correction`, `can_correct`.
- `ledger/service.py`: send a correction (a new version waiting, copying
  items; the member's limits; a new receipt for a new amount); the owner's
  or a manager's direct correction (saved confirmed, the old version
  replaced, the cap checked without it); confirming a correction (the old
  version replaced in the same transaction; a payment in can't take the
  holder below ৳0); waiting corrections count nowhere; lists show current
  versions; the history of every version; `entry_updates` adds corrections
  by someone else.
- `ledger/router.py`: `POST /entries/{entry_id}/corrections`; `GET
/entries` changed.
- Tests in `backend/tests/ledger/{test_service,test_api,test_models}.py`.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `components/expenses/entry-page.gts`: **Send correction** / **Edit** on a
  confirmed entry (the edit form with a required reason), "Correction
  pending", "Corrected · see the current one ›", every version in the
  history.
- Groceries and Bills rows: "Correction pending · ৳430".
- `components/home/needs-you.gts` and `your-entries.gts`: corrections.
- Tests in `web/tests/integration/components/{expenses,home}/…` and the
  acceptance test.

## 8. Refunds (slice 7)

- **Behaviours:** B47–B49.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_a_refund_counts_once_the_member_confirms_it`;
  web `web/tests/acceptance/refund-test.ts` › the owner refunds a member
  who confirms it on Home.
- **Tables:** `entry` gains kind `refund` (and `method` allowed on it); in
  `backend/alembic/versions/<rev>_refunds.py`.

### Backend

- `ledger/models.py`: `EntryKind.REFUND`, the CHECK changes; the group's
  migration.
- `ledger/schemas.py`: `RefundIn`.
- `ledger/service.py`: record a refund (the owner or a manager, held home
  fund cash, free to spend, locked while it waits); `waits_for` gives the
  member; "Not received" is a reject; cash per holder counts it once
  confirmed.
- `ledger/router.py`: `POST /entries/refund`.
- Tests in `backend/tests/ledger/{test_service,test_api,test_models}.py`.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `components/payments/record-payment-page.gts`: the **Refund** category;
  Recent payments shows "Waiting for Hijam".
- `components/home/needs-you.gts`: "Did you get ৳2,000 back?" with Confirm
  and **Not received**.
- Tests in `web/tests/integration/components/{payments,home}/…` and the
  acceptance test.
- **End-to-end:** `web/e2e/bills-and-payments.spec.ts`: a member pays rent
  to a holder who confirms it; the owner adds the cook's bill and gives
  money for it; the member pays it with money given and pocket; the owner
  confirms; Bills to pay shows it paid.

## 9. Verify and document

- Run [validation.md](validation.md) in full: automated checks, the Phase 4
  data migration check, `/security-review`, then the manual checks with the
  user.
- `specs/data-model.md`: `bill` and the `entry` changes from _planned_ to
  _built_, matched to the real migrations; the change log row.
- `specs/tech-stack.md`: **Decided in Phase 5** (payments in as `fund_in`
  with a purpose; corrections as versions; returns as mirrored entries;
  bills owed as `bill` rows and bills paid on the spot as entries; worked-out
  bill lines); **Known limitations** (free to spend is the cash held until
  Phase 7; earlier unpaid bills worked out live until Phase 6; no
  correction of money given, handovers or refunds; a correction keeps the
  kind; no member request to remove a confirmed entry; nobody notified
  until Phase 8 besides Home); remove the Phase 4 limitations this phase
  lifts.
- `colivo-design/requirements.md`: change lines where the build differs
  (FR-75: a member records groceries another member bought; FR-71: any home
  fund holder gives money for a bill; FR-103: a member's correction keeps
  the source and shared part, and changing the kind is a delete and a new
  entry; FR-18: the balance warning waits for Phase 6).
- `README.md` if setup changed; `specs/roadmap.md`: Phase 5 `✅ Complete`
  with an "as built" note.
- Tell the user to run `/changelog` before merging.

_Done on 24 Dec 2026, except the manual checks and `/changelog`, which wait
for groups 10 and 11._

## 10. Expenses in one place (slice 8)

Added on 24 Dec 2026, before the merge
([requirements.md → Expenses in one place](requirements.md#expenses-in-one-place-group-10)).

- **Behaviours:** B52–B61.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_a_bill_not_in_our_bills_is_paid_and_saved_to_them_in_one_request`;
  web `web/tests/acceptance/add-expense-test.ts` › the owner pays a bill that
  isn't in our bills and saves it for next time.
- **Tables:** none.

### Backend

- `bills/schemas.py`: `BillCategoryOut` gains `starting`; `NewBillIn` (name,
  class without `rent`).
- `bills/service.py`: adding a bill splits its checks, insert and history from
  its commit, so an entry can add one in its own transaction.
- `ledger/schemas.py`: `BillPaymentIn` takes `new_bill` and `lines`; its edit
  and correction bodies take `lines`; `BillIn` takes `new_bill`; `EntriesOut`
  gains `spent`.
- `ledger/service.py`: a bill paid with a new bill (after the retry check, so
  a retry never meets its own name); priced items on bills paid on the spot,
  through edits, corrections and history, with the helpers groceries use; what
  was spent in a month (groceries and bills, less returns).
- `ledger/router.py`: `POST /entries/bills`: 403 for `new_bill` from anyone
  but the owner or a manager. `POST /bills`, `GET /entries` changed.
- Tests in `backend/tests/ledger/{test_service,test_api}.py` and
  `backend/tests/bills/test_api.py`. **Tests that change:** those pinning
  `EntriesOut.total`, `month_total` and `BillCategoryOut`'s fields.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `router.ts`: `authenticated/expenses` with `tab`, `month`, `add` and `bill`
  query params; `expenses/bills` and `bills-to-pay` go. An entry's, a bill's
  and a return's own pages stay.
- `components/expenses/expenses-page.gts` (cards, tabs, one table) from
  `groceries-page.gts` and `bills/bills-tab.gts`; `to-pay-tab.gts` from
  `bills/bills-to-pay-page.gts`.
- `components/expenses/add-expense-dialog.gts` (What was it for?) over
  `add-groceries.gts` and one bill form replacing `bills/add-bill.gts`,
  `bills/mark-paid-dialog.gts` and `i-paid/pay-bill-page.gts`; the item lines
  become a shared piece, as groceries and household things use the same rule.
- I paid loses **Groceries I bought** and **A bill I paid** (it goes in group
  11); Home's Quick actions and Money given to you open Add expense; the
  sidebar loses Bills to pay.
- Tests in `web/tests/integration/components/expenses/…` and the acceptance
  test. **Tests that change:** those of the pages and forms above, and
  `bills-to-pay-test.ts`, `pay-a-bill-test.ts`, `expenses-test.ts`,
  `home-test.ts`: listed one by one in `tests.md` at Gate 2, with where each
  behaviour is tested now.

### Settled at the design sketch and Gate 2

- `GET /bills` goes, and `by_class` and `already_paid` leave
  `GET /bills/to-pay`: no page reads them any more.
- The other choices are in `tests.md` → Group 10 → Choices.

## 11. Funds in one place (slice 9)

([requirements.md → Funds in one place](requirements.md#funds-in-one-place-group-11))

- **Behaviours:** B62–B73.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_money_given_for_a_one_off_bill_pays_its_real_price_with_pocket_for_the_rest`;
  web `web/tests/acceptance/move-money-test.ts` › the owner gives money for a
  plumber and the member confirms it and reports the real price.
- **Tables:** none.

### Backend

- `ledger/schemas.py`: `FundInFields` gains `note` (only with `general`);
  `GiveIn` gains `note` and `new_bill`; `FundOut` gains `refunded_total`;
  `ShopperOut` gains `given_for`.
- `ledger/service.py`: a payment's own words, through edits, corrections and
  history; money given for a named thing, with or without a new bill (group
  10's helper); what each member's latest money was given for; a month's
  confirmed refunds.
- `ledger/router.py`: `POST /entries/give`: 403 for `new_bill` from a fund
  keeper. `POST /entries/fund-in`, `GET /funds` changed.
- Tests in `backend/tests/ledger/{test_service,test_api}.py`. **Tests that
  change:** the 400 for home fund money that names no bill (it may now say
  what it is for), and those pinning `FundOut` and `ShopperOut`.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `router.ts`: `authenticated/funds` with `month`, `move` and `bill` query
  params; `i-paid`, `i-paid/bill`, `expenses/funds`, `expenses/give`,
  `expenses/handover` and `expenses/payments/new` go.
- `components/funds/funds-page.gts` (a card per fund, my turn to confirm, one
  list).
- `components/funds/move-money-dialog.gts` (What are you doing?) over four
  small forms: put money in (from `i-paid/payment-form.gts`,
  `put-money-in.gts` and `payments/record-payment-form.gts`), give money (from
  `give-money-page.gts` and `give-for-bill.gts`), hand over (from
  `handover-page.gts` and `hand-back-dialog.gts`) and refund (from
  `record-payment-form.gts`).
- `components/layout/app-shell.gts`: Expenses and Funds; **Bill types** and
  **Fund keepers** under Home settings. Home's Quick actions: Move money.
- `utils/payments.ts`: a payment's words in place of "General payment".
- Tests in `web/tests/integration/components/{funds,home,layout}/…` and the
  acceptance test. **Tests that change:** those of the pages that go, and
  `funds-test.ts`, `i-paid-test.ts`, `record-payment-test.ts`,
  `refund-test.ts`, `one-request-test.ts`: listed in `tests.md` at Gate 2 as
  in group 10.
- **End-to-end:** `web/e2e/bills-and-payments.spec.ts` and
  `groceries-and-funds.spec.ts` take the same journeys through the new pages.

### To settle at the design sketch

- `FundOut.put_in` and `spent`: remove the lists if the page reads the month's
  entries from `GET /entries` instead.

## 12. Each page reads only what it shows (slice 10)

Added on 27 Dec 2026, from the manual checks, before the merge
([requirements.md → Each page reads only what it shows](requirements.md#each-page-reads-only-what-it-shows-group-12)).

- **Behaviours:** B74–B78.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_expenses_and_funds_each_get_only_their_own_money`;
  web `web/tests/acceptance/expenses-test.ts` › the bills to pay are read only
  when To pay opens.
- **Tables:** none.

### Backend

- `ledger/schemas.py`: `EntryRowOut` (27 fields), which `EntryOut` extends;
  `ToPaySummaryOut` (`total`, `count`); `EntriesOut` takes rows, gains `to_pay`
  and loses `months`; `MovesOut` (`month`, `entries`).
- `ledger/service.py`: `month_entries` lists groceries and bills paid;
  `month_moves` lists money put in, given, handed over and refunded. Both read
  the month through one helper that takes the kinds, so what a list leaves out
  (deleted, replaced and waiting corrections) stays one rule. `to_pay` comes
  from `bills_to_pay`, so the total is worked out in one place.
- `ledger/router.py`: `GET /entries/moves`, before `/entries/{entry_id}`;
  `GET /entries` changed.
- Tests in `backend/tests/ledger/{test_service,test_api}.py`. **Tests that
  change:** five, listed in `tests.md`.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `data/builders/entries.ts`: `getMoves`. `services/entries.ts`: `month` is
  Expenses' list and `moves` is Funds'; a saved entry joins the one it belongs
  to, in place and in the cache, with no read.
- `routes/authenticated/expenses/index.ts` no longer reads the bills to pay;
  `components/expenses/to-pay-tab.gts` reads them when it opens.
  `routes/authenticated/funds.ts` reads the moves.
- `components/expenses/expenses-page.gts`: the card and the tab's number from
  `to_pay`, or from the bills to pay once those are read; the struck-through
  amount. `isExpense` goes: the API sends only expenses.
- `services/bills.ts`: `changed()` reads the bills to pay again while Expenses
  is on screen, To pay opened or not, and has the cached months read again
  when next opened, as they carry `to_pay`.
- Tests in `web/tests/integration/components/{expenses,funds}/…`,
  `web/tests/unit/services/entries-test.ts` and the acceptance tests. **Tests
  that change:** listed in `tests.md`.
- **End-to-end:** no new journey; `bills-and-payments.spec.ts` and
  `groceries-and-funds.spec.ts` still pass.

## 13. The cards follow the filters (slice 11)

Added on 27 Dec 2026, from the manual checks, before the merge
([requirements.md → The cards follow the filters](requirements.md#the-cards-follow-the-filters-group-13)).

- **Behaviours:** B79–B81.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_each_expense_says_how_much_of_it_counts`;
  web `web/tests/acceptance/expenses-test.ts` › the first three cards follow
  the filters.
- **Tables:** none.

### Backend

- `ledger/schemas.py`: `EntryRowOut` gains `counted`.
- `ledger/service.py`: `entries_out` fills it from the status, the amount and
  `money_back`, which it already reads; no query is added.
- Tests in `backend/tests/ledger/{test_service,test_api}.py`.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`. The web
  helpers' `entry()` and row fields gain `counted`.

### Web

- `utils/entries.ts`: `linesSum`, which adds typed prices in whole paisa, also
  adds the rows' amounts; only its comment changes.
- `components/expenses/expenses-page.gts`: `cards` shows `spent`, or, with a
  filter on, the sum of the kept expenses by kind: their `counted`, or their
  `amount` when the status chosen doesn't count.
- No new request, page or component.
- **End-to-end:** no new journey.

## 14. A long month comes in pages (slice 12)

Added on 28 Dec 2026, asked for by the user, before the merge
([requirements.md → A long month comes in pages](requirements.md#a-long-month-comes-in-pages-group-14)).

- **Behaviours:** B82–B88.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_a_long_month_comes_in_pages_and_its_cards_apart`;
  web `web/tests/acceptance/expenses-test.ts` › a long month comes in pages,
  and its cards from the server.
- **Tables:** none; one index on `entry`, with its migration.

### Backend

- Migration: `ix_entry_home_id_occurred_on` on `home_id`, `occurred_on`,
  `created_at`, `id`.
- `ledger/schemas.py`: `ExpenseFilters` (the query's filters; paid from is `PaidFrom`),
  `EntriesOut` (`month`, `entries`, `next_cursor`), `SummaryOut`.
- `ledger/service.py`: the filters become one list of SQL conditions, used by
  the page and by the summary, so both always mean the same expenses. The
  cursor is written and read by two small functions. `month_summary` adds up
  in SQL; `month_entries` works out no totals.
- `ledger/router.py`: `GET /entries/summary` and `GET /entries/spendable`,
  before `/entries/{entry_id}`.
- `counted` goes from the rows, and `spendable_by` from saves.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `data/builders/entries.ts`: `getEntries` takes the month, tab, filters and
  cursor; `getSummary`, `getSpendable`.
- `services/entries.ts`: `month` keeps the rows loaded, what was asked and the
  next cursor; `summary` is the cards'; `showMore`. Its answers are dropped if
  something else was asked meanwhile.
- `components/expenses/expenses-page.gts`: the filters ask the service; Show
  more. `utils/entries.ts`: `spentOn` goes.
- `add-expense-dialog.gts` reads spendable money itself.
- `scripts/screens.mjs`: the new answers; a long month.
- **End-to-end:** no new journey; every earlier one still passes.

## 15. Add expense reads and sends only what it needs (slice 13)

Added on 28 Dec 2026, asked for by the user, before the merge
([requirements.md → Add expense reads and sends only what it needs](requirements.md#add-expense-reads-and-sends-only-what-it-needs-group-15)).

- **Behaviours:** B89–B95.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_a_saved_bill_answers_what_is_still_to_pay_and_no_funds`;
  web `web/tests/acceptance/add-expense-test.ts` › Add expense asks only for
  what the choice needs, and a save makes one request.
- **Tables:** none.

### Backend

- `ledger/schemas.py`: `MemberSpendableOut` has `id` and `name`, and no
  `member_id`; `SavedEntryOut` gains `to_pay`.
- `ledger/service.py`: `spendable_by` keeps every current member;
  `record_groceries` and `record_bill_payment`, a retry included, no longer
  work out the funds. What is still to pay comes
  from `still_owed` and `to_pay_summary`, as the cards' does.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `data/builders/entries.ts`, `data/builders/bills.ts`, `data/schemas.ts`:
  spendable money and the bills to pay become cached reads, each with a type of
  its own to mark stale. To pay's tab still reads each time (`reload`).
- `components/expenses/add-expense-dialog.gts`: reads who can pay as it opens;
  each choice's form is in a loading card that reads its own. **Something
  else** joins the choices.
- `components/expenses/bill-form.gts`: opens on a thing named in one's own
  words, without Which bill?, Is it paid? or Paid to.
- `services/bills.ts`: this month's bills to pay are asked for in one way,
  however the address names the month, so the form finds in the cache what To
  pay just read. `justRead` goes. `changed` takes `to_pay` from the
  answer and reads the bills only where they are shown.
- `services/entries.ts`: a save or a decision puts `to_pay` on the cards; one
  that moves a fund's cash marks spendable money and the funds stale; a refused
  save marks the form's choices stale.
- `services/members.ts`: a member added, renamed, deactivated or reactivated
  marks who can pay stale.
- `scripts/screens.mjs`: the new answers; Something else.
- **End-to-end:** no new journey; every earlier one still passes.

### To settle at the design sketch

- How the form shows choices read again after a refusal without losing what was
  typed.
- How an Estimated line's bill is added without reading the bills to pay.
- Every existing test that lists the form's or a save's requests, or reads
  `funds` from a saved expense, is listed in `tests.md` for approval at Gate 2.

## 16. Paid to on every expense, and a quicker To pay (slice 14)

Added on 28 Dec 2026, asked for by the user, before the merge
([requirements.md → Paid to on every expense, and a quicker To pay](requirements.md#paid-to-on-every-expense-and-a-quicker-to-pay-group-16)).

- **Behaviours:** B96–B103. B96 to B98 are web only and come first; B99 to B103
  then go backend → contract → web.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_groceries_paid_to_someone_new_put_them_in_contacts`;
  web `web/tests/acceptance/add-expense-test.ts` › an expense is paid to
  someone new.
- **Tables:** `bill` gains `paid_to_contact_id`; `entry`'s `paid_to_kind` CHECK
  allows groceries. One migration.

### Web first: B96 to B98

- `components/expenses/to-pay-tab.gts`, `components/bills/to-pay-row.gts`: Give
  money on this month's Estimated lines, by name.
- `components/funds/move-money-dialog.gts`, `components/funds/give-form.gts`,
  `controllers/authenticated/funds.ts`: Give money opens on a bill's name.
- `services/bills.ts`, `data/builders/bills.ts`: To pay uses the cached read;
  `getBillsToPayAgain` goes if nothing else needs it.
- `components/expenses/expenses-page.gts`: the end of the list, once near the
  screen, asks for the next rows. A small modifier on the browser's
  `IntersectionObserver`; no new dependency.

### Backend

- Migration `<rev>_paid_to.py`: the column, filled from each bill's category,
  and the CHECK. The way down takes the contact off groceries first.
- `ledger/schemas.py`: `new_paid_to` on groceries, bills paid, bills not paid
  yet, their edits and corrections; `paid_to_contact_id` where it is missing.
- `ledger/service.py`: one function works out whom something is paid to (sent,
  someone new, the usual contact, or no one), used by every save. A field left
  out and one sent as `null` are told apart by `model_fields_set`.
- `contacts/service.py`: adding a contact without committing, as
  `create_bill` does, so it is saved with the expense.
- `bills/service.py`: `save_new_bill` takes the usual contact.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `components/expenses/paid-to.gts` (new): the drop-down with Someone new's
  name and phone, shared by the groceries form, the bill form and the bill's
  edit.
- `add-expense-dialog.gts`: every choice reads the contacts when it is first
  chosen. Groceries then make one more request than B89 and B90 say; it is kept
  for a minute.
- `components/expenses/entry-page.gts`: Paid to on groceries.
- `services/contacts.ts`: someone new marks the contacts stale.
- `scripts/screens.mjs`: Paid to, Someone new.
- **End-to-end:** no new journey; every earlier one still passes.

### To settle at the design sketch

- Existing tests that change: B74's read at every opening, B89's and B90's
  requests, and the Estimated line with no Give money are listed in `tests.md`
  for approval at Gate 2.

## 17. Funds' list comes in pages (slice 15)

Added on 28 Dec 2026, agreed with the user
([requirements.md → Funds' list comes in pages](requirements.md#funds-list-comes-in-pages-group-17)).

- **Behaviours:** B104–B106.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_a_long_month_of_moves_comes_in_pages`;
  web `web/tests/acceptance/funds-test.ts` › a long month of moves comes in
  pages.
- **Tables:** none.

### Backend

- `ledger/router.py`, `ledger/service.py`, `ledger/schemas.py`:
  `GET /entries/moves` takes the filters and the cursor, with group 14's
  functions.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `services/entries.ts`, `components/funds/funds-page.gts`: the filters ask the
  service; the next rows load as on Expenses.
- `scripts/screens.mjs`: a long month of moves.

## 18. Expenses asks for less, and stays fast (slice 16)

Added on 29 Dec 2026, asked for by the user, from the manual checks
([requirements.md → Expenses asks for less, and stays fast](requirements.md#expenses-asks-for-less-and-stays-fast-group-18)).

- **Behaviours:** B107–B117. B117 is backend only and comes first: its answers
  don't change, so it can be merged by itself.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_add_expenses_choices_are_names_only_and_a_filter_says_what_it_comes_to`;
  web `web/tests/acceptance/expenses-test.ts` › Expenses asks once for the
  form's choices and once for a filter, and a save reads no list.
- **Tables:** none, and no index: `ix_bill_home_id_month`, `ix_entry_bill_id`
  and `ix_contact_home_id_ended_on` serve the new queries.

### Backend

- `ledger/service.py`: `still_owed` asks only for earlier bills whose amount is
  more than their waiting and confirmed payments. The month's own bills are all
  read, as a paid one still means its Estimated line isn't shown.
- `bills/service.py`: `paid_to_out` describes several contacts in two queries,
  for our bills and for the bills to pay. `contacts/service.py`: `contact_out`
  does the same for a list of contacts.
- `ledger/schemas.py`: `ChoicesOut`, with `PayeeOut` and `BillChoiceOut`;
  `EntriesOut` gains `spent`.
- `ledger/service.py`: `expense_choices`, two queries; `month_entries` works out
  `spent` on a filter's first page with `spent_in`, as the summary did;
  `month_summary` loses the filters.
- `ledger/router.py`: `GET /entries/choices`, before `/entries/{entry_id}`.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `data/builders/entries.ts`, `data/schemas.ts`: `getChoices`, one kept record,
  marked stale with the contacts and our bills. `services/bill-categories.ts`
  marks it on every change, as it updates its own list without a new read.
- `components/expenses/add-expense-dialog.gts`: reads the choices and who can
  pay as it opens. Household things and Something else lose their loading card;
  A bill's reads only the bills to pay.
- `components/expenses/{bill-form,paid-to,add-groceries,entry-page}.gts`,
  `components/bills/bill-page.gts`: take the choices. Paid to shows the kind.
- `services/entries.ts`: `filtered` comes with the rows; `readSummary` takes
  only the month. After a save with a filter on, the first page is read for its
  `spent` alone, so the rows on screen stay.
- `components/expenses/expenses-page.gts`: a paid expense closes the form on the
  same tab; on To pay the bills to pay are read if the save changed them.
- `scripts/screens.mjs`: the new answers; See it in All.
- **End-to-end:** no new journey; every earlier one still passes.

### Settled at Gate 2

- What To pay shows when a bill is paid but the bills to pay can't be read
  again (the user agreed, 29 Dec 2026): the message still says it is saved, and the list becomes the
  loading card's "Couldn't load this" with Try again, so a paid bill never looks
  unpaid.

## 19. Funds asks for less (slice 17)

Added on 30 Dec 2026, asked for by the user, from the manual check
([requirements.md → Funds asks for less](requirements.md#funds-asks-for-less-group-19)).

- **Behaviours:** B118–B123.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_funds_say_the_cash_now_and_the_moves_say_what_the_month_came_to`;
  web `web/tests/acceptance/funds-test.ts` › Funds opens with two requests,
  another month makes one, and a save on a fund's tab reads nothing.
- **Tables:** none, and no index.
- **Target:** `GET /funds` about 4 KB and 10 queries on the user's home (20.2 KB
  and 26 now). The test pins the number of queries reached.

### Backend

- `ledger/service.py`: `funds_out` loses the month. `cash_of` sums what the
  holders have and what was given in one query, and replaces the three functions
  that send seven; `last_given` has the database choose the last money given to
  each member, where every one ever given is read now. `month_totals` sums the
  month by fund, and `in_out` lists Home's rows. `entries_out` looks up items,
  bills, contacts and returns only when an entry has one.
- `ledger/schemas.py`: `FundOut`, `ShopperOut`, `MovesOut` and `SavedEntryOut`
  as in the API section; new `FundTotalsOut` and `InOutRowOut`. A fund's waiting
  rows are `EntryRowOut` with the amount a correction replaces.
- `ledger/router.py`: `GET /funds` without the month;
  `GET /funds/{fund_id}/in-out`.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `services/funds.ts`, `data/builders/funds.ts`: one kept answer, with no month
  to keep track of; a save writes its funds into it. `services/entries.ts`: a
  save or a decision puts `totals` on screen, and with a filter on joins the row
  to the list only if it belongs.
- `components/funds/funds-page.gts`: the tab stays; See it in All.
  `fund-card.gts` takes its fund's totals.
- `components/funds/fund-in-out.gts`: reads its own rows, and again after a
  decision on Home.
- `components/funds/{move-money-dialog,give-form}.gts`: names from the kept
  spendable answer, which has every current member; the bills to pay when A bill
  is chosen.
- `scripts/screens.mjs`: the new answers.

### Settled at the design sketch (30 Dec 2026)

- The names come from `GET /entries/spendable`, which Add expense keeps too. An
  answer of names alone would be one more endpoint to save very little.
- `GET /funds/{fund_id}/in-out` takes no month: Home only asks for this one.

## 20. A refund from any fund (slice 18)

Added on 30 Dec 2026, asked for by the user
([requirements.md → A refund from any fund](requirements.md#a-refund-from-any-fund-group-20)).

- **Behaviours:** B124–B126.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_a_manager_refunds_a_member_from_the_grocery_fund`;
  web `web/tests/acceptance/refund-test.ts` › a manager refunds a member from
  the grocery fund.
- **Tables:** none: `entry.fund_id` holds it.

### Backend

- `ledger/schemas.py`, `ledger/service.py`: `RefundIn.fund_id`; `record_refund`
  uses that fund, and a retry with another one is refused (409).

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `components/funds/refund-form.gts`: Which fund?; `fund-card.gts`: Refunded on
  any fund; the hint says "It lowers this fund".

## 21. New funds (slice 19)

Added on 30 Dec 2026, asked for by the user
([requirements.md → New funds](requirements.md#new-funds-group-21)).

- **Behaviours:** B127–B137.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_a_new_fund_is_made_with_its_money_moved_and_closed`;
  web `web/tests/acceptance/new-fund-test.ts` › the owner makes a fund while
  putting money in, moves its cash and closes it.
- **Tables:** `fund` gains `name` and `closed_at`; `change_log.entity` gains
  `fund`. One migration, `backend/alembic/versions/<rev>_new_funds.py`. Its
  downgrade deletes new funds with their entries, as the refunds' does.

### Backend

- `ledger/models.py`, `history/models.py`: the columns, CHECKs, index and
  `ChangeEntity.FUND`.
- `ledger/schemas.py`: `FundNameIn`; `new_fund` on `FundInIn` and `HandoverIn`;
  `FundRef` (`id`, `kind`, `name`) wherever an answer names a fund.
- `ledger/service.py`: `save_new_fund`, in the entry's transaction and after the
  retry check; `rename_fund`, `close_fund`; money going into a fund locks its
  row and refuses a closed one. The filter by fund id. Every place that takes a
  fund for grocery or home is checked: `check_payment`, `check_given_for`,
  `paid_from_of`, `spendable_by`, `FUND_WORDS`.
- `ledger/router.py`: the two endpoints, and 403 for `new_fund`.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `utils/funds.ts`: names come from the API, so `fundName` goes; `inWords` puts
  one in a sentence ("the home fund", "New sofa").
- `components/funds/{put-in-form,hand-form,move-money-dialog,moves-list,refund-form}.gts`:
  funds by id; + New fund and its name, one shared piece for both forms.
- `components/settings/funds-page.gts`: Rename and Close fund.
- `routes/`, `controllers/authenticated/funds.ts`: Home's links by kind
  (`?fund=home`) still open the right fund.
- `scripts/screens.mjs`: a new fund on Funds, Move money and Settings.
- **End-to-end:** no new journey; every earlier one still passes.

### Settled at the design sketch (30 Dec 2026)

- The words of Rename, Close fund and their refusals: requirements.md →
  Screens and New funds.
- A closed fund's cash shows nowhere: a correction and a rejected payment sent
  again are refused, so it stays at ৳0.
- Closing looks at the moves waiting to come in too, which are kept under the
  fund they leave, and ends the fund's keepers' roles that day.
- The unique index says whether a name is free, so two saves at once make one
  fund.

## 22. Clearer moves between funds (slice 20)

Added on 30 Dec 2026, asked for by the user, from the manual check of new funds
([requirements.md → Clearer moves between funds](requirements.md#clearer-moves-between-funds-group-22)).

- **Behaviours:** B138–B141.
- **Acceptance:** web only, `web/tests/acceptance/move-money-test.ts` › the owner
  moves cash into a new fund, and Funds names both funds.
- **Tables:** none. No backend change and no contract change.

### Web

- `utils/moves.ts`: `moveSavedText` and `moveFactsText` name both funds of a move
  between funds, with `inWords`.
- `utils/funds.ts`: `holderNote` says what is free and what waits; it takes in
  `holderText`, which nothing else used.
- `components/funds/moves-list.gts`: both funds' tags in the Fund column.
- `scripts/screens.mjs`: no change; it has a move between funds and a holder with
  cash that waits.
- **Tests that change:** those that expect "handing ৳… to …, waiting" or "is now in
  your cash" for a move between funds. Listed at Gate 2.

## 23. Money from any fund (slice 21)

Added on 30 Dec 2026, asked for by the user
([requirements.md → Money from any fund](requirements.md#money-from-any-fund-group-23)).

- **Behaviours:** B142–B153.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_money_given_from_a_new_fund_pays_a_bill`;
  web `web/tests/acceptance/any-fund-test.ts` › a holder gives money from a new
  fund, and the member pays with it.
- **Tables:** none, and no migration.

### Backend

- `ledger/schemas.py`: `PaidFrom` is `pocket`, `held` and `given`;
  `SpendFields.fund_id`, required with the last two. `SpendableOut` and
  `MemberSpendableOut` have `cash`, a row per fund with some; `ExpenseFilters` has
  `fund`; `SummaryOut.funds`.
- `ledger/service.py`: `spend` takes the fund sent, so `given_from` and
  `fund_by_kind` go from it, from `spendable_on` and `spendable_by`, and from the
  bill and correction paths. `check_given_for` keeps only the bill's own checks;
  `BILLS_FROM_HOME_FUND`, `GIVE_FROM_STARTING_FUNDS`, `GROCERIES_MONEY_ONLY` and
  `GIVE_FOR_SOMETHING` go. One check that the payer holds the fund, for groceries,
  bills and corrections.
- `ledger/service.py`: `close_fund` counts money given too. Every way for money to
  come back to a fund asks `check_open`: a return, a deleted expense, an edit and
  a correction. `EntryOut` offers none of them once the fund is closed.
- History keeps the fund's id with Paid from, and the answer names it. Changes kept
  as `grocery_fund`, `home_fund` and `given` are still read.
- The cost per meal, the month's totals and Home's in and out already go by the
  entry's kind and fund: tests pin them.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `utils/entries.ts`: Paid from's choices, `sourceOf`, the filter's choices and the
  words come from the funds; `GROCERY_SOURCES`, `BILL_SOURCES` and `SOURCE_WORDS`
  go, as groceries and bills now share one list.
- `components/funds/give-form.gts`: Which fund?, as in `refund-form.gts`; the bill
  or the words are asked for before sending. The third form that asks for a fund I
  hold cash of: one shared piece for it, if it is simpler than the copies.
- `components/expenses/{add-groceries,bill-form,entry-page,expenses-page,to-pay-tab}.gts`;
  `services/entries.ts` for the filter and the month's `funds`.
- `components/funds/money-given-card.gts`: a row per fund, which replaces its two
  fixed ones; `fund-card.gts`: Spent on every fund.
- `components/settings/funds-page.gts`: the Close popup's new sentence.
- Links that open a form on a source (`?from=`) name the fund as Hand over cash's
  do: "grocery", "home-given", or a new fund's id.
- `scripts/screens.mjs`: giving and paying from a new fund.
- **End-to-end:** no new journey; every earlier one still passes.

### For the design sketch

- **Tests that change:** many existing tests send or read `grocery_fund`,
  `home_fund` or `given`, in about 3 backend and 14 web files, and a few expect a
  refusal that goes (B21, B67, B135). Each is listed for the user at Gate 2; only how
  the fund is named changes, or the rule the user replaced.
- How a closed fund's entry says why it can't change.

## 24. Many funds on one page (slice 22)

Added on 31 Dec 2026, asked for by the user, from the manual check of new funds
([requirements.md → Many funds on one page](requirements.md#many-funds-on-one-page-group-24)).

- **Behaviours:** B154–B156.
- **Acceptance:** web only, `web/tests/acceptance/any-fund-test.ts` › with five new
  funds, Funds lists them in one card and filters its list by one of them.
- **Tables:** none. No backend change and no contract change.

### Web

- `components/funds/other-funds-card.gts` _(new)_: the card, a line per fund that
  opens with the browser's own `<details>`. What opens is `fund-card.gts`'s month and
  rows, taken out of it as one shared piece.
- `components/funds/funds-page.gts`: the starting funds' cards, then Other funds.
- `components/funds/moves-list.gts`: the fund drop-down instead of the tabs.
- `utils/funds.ts`: who holds a fund in a few words ("you hold ৳3,000", "Maruf holds
  it"). `utils/entries.ts`: `linesSum` also adds up the funds.
- `scripts/screens.mjs`: Funds with five new funds.
- **Tests that change:** those that press a fund's tab, or read a new fund's card.
  Listed at Gate 2.

## 25. An expense paid by several people (slice 23)

Added on 31 Dec 2026, asked for by the user
([requirements.md → An expense paid by several people](requirements.md#an-expense-paid-by-several-people-group-25)).

- **Behaviours:** B157–B171.
- **Acceptance:** backend
  `backend/tests/ledger/test_api.py::test_groceries_paid_by_two_people_are_one_expense`;
  web `web/tests/acceptance/split-expense-test.ts` › a member adds fish paid by two
  people, and it is one row in Expenses.
- **Tables:** `entry` gains `split_id`. One migration,
  `backend/alembic/versions/<rev>_split_payments.py`, with the CHECK `split_kind`, the
  new predicate of `uq_entry_receipt_id` and `ix_entry_split_id`.

### Backend

- `ledger/schemas.py`: `PartIn`; `parts` on groceries and bills, new and edited, with
  the checks that need only the body; `SplitOut` and `PartOut` on `EntryRowOut`.
- `ledger/service.py`: `record_groceries` and `record_bill_payment` save a list of
  parts, one for a single payer, in one transaction. The payers' rows are locked in
  the order of their ids, so two saves never wait for each other in a circle. A bill's
  cap is checked once, for the total.
- `ledger/service.py`: one function finds and locks an expense's parts; confirm,
  reject, withdraw, delete and edit go through it. Returns and corrections stay about
  one entry; a correction copies `split_id`.
- `ledger/service.py`: a list keeps the first part's counting version for each
  expense, and a filter asks whether any part fits. The parts of a page are read in
  one query, whatever their number.

### Contract

- Export `api/openapi.json`, `make api-types`; commit `chore(api): …`.

### Web

- `components/expenses/payer-parts.gts` _(new)_: the rows and what is still to add,
  shared by `add-groceries.gts` and `bill-form.gts`.
- `components/expenses/expenses-page.gts`: the row that opens; `entry-page.gts`:
  Paid by, and which buttons are for the whole expense.
- `services/entries.ts`: a saved or decided expense in parts takes its one place; with
  a filter on, the list is read again from its first page, as after a correction.
- Home's Needs you and Your entries: one line, and each person's part.
- `scripts/screens.mjs`: the form with three parts, the open row and the entry page.
- **End-to-end:** no new journey; every earlier one still passes.

### Agreed with the design sketch (31 Dec 2026)

- **An edit's parts** are matched by person and source, which is unique in an
  expense, never by position. The first row always stays, as it has the receipt and
  the items. A part taken away leaves the table; the history keeps it, naming the
  parts before and after.
- **An edit sends 1 to 10 parts,** so it can say who the one payer left is.
- **A correction of a part** has its own body, `kind: "part"`: the amount, source,
  receipt and reason only.
- **The history** of the whole expense (edits and decisions) is kept once, on the
  first part, and shown on every part's page. A part's correction shows on its own.
- **The order of the parts** is as typed: the others' ids are made in time order
  (`uuid7`), so there is no column for it.
- **One run:** saving, the lists and the web are built together.

## 26. Verify again and document

- Run [validation.md](validation.md) in full, `/security-review` included,
  then the manual checks with the user on the new pages.
- `specs/data-model.md`: groups 10 and 11's notes from _planned_ to _built_.
- `specs/tech-stack.md`: **Decided in Phase 5** gains Expenses and Funds, one
  form each, one-off bills under Household and `new_bill` with its entry; and, from
  group 12, that lists send rows and an entry's page reads the whole entry.
- `colivo-design/requirements.md`: change lines for FR-75 (two forms instead
  of one "I paid" screen), FR-71 and FR-72 (money given for a one-off bill)
  and FR-16 (a purpose in one's own words). `colivo-design/README.md`: a note
  on the web screens these replace; the mobile screens follow in Phase 10.
- `specs/roadmap.md`: Phase 5's "as built" note.
- Tell the user to run `/changelog` before merging.

_Done for groups 10 and 11 on 27 Dec 2026, except the manual checks and
`/changelog`, which are the user's. The security review of groups 10 and 11
found nothing to fix. The layout check at 320, 768 and 1280 px found one
thing, now fixed: a popup opened from a table row cut its text off. Also
fixed: a rejected payment could be sent again after its bill was removed
(T28.19)._

_Done for groups 12 to 25 on 31 Dec 2026, except the manual checks and
`/changelog`, which are the user's. Every automated check in
[validation.md](validation.md) ran again. The security review read
`GET /entries/moves` and every endpoint of groups 14 to 25, and found one thing,
now fixed: a member could edit a bill in parts, naming no parts, so that all of it
was another member's, even from the fund cash that member holds (T160.7). The
layout check at 320, 768 and 1280 px, of every page of this phase, found no page
that overflows; an entry's History now wraps its long changes._

_The user did the manual checks and reported them done on 31 Dec 2026, in light only, as the
app has no dark theme yet._

**Left:** `/changelog`, then the pull request.
