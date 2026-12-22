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
