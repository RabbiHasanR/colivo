# Phase 5 — Bills and Payments: Tests

## Group 2 — Payments into the home fund and I paid

Backend acceptance: `backend/tests/ledger/test_api.py::test_a_member_pays_rent_to_a_home_fund_holder_who_confirms_it`
Web acceptance: `web/tests/acceptance/i-paid-test.ts` › a member reports rent on I paid and the holder confirms it on Home

### B1 — A member reports a payment into the home fund; it waits for the holder named

- [x] T1.1 unit — `test_a_members_rent_payment_waits_for_the_home_fund_holder_named` ✅
- [x] T1.2 integration — `POST /api/v1/entries/fund-in` with the home fund, purpose, method and transaction ID returns 201, waiting, with `paid_for`, `method`, `transaction_ref` ✅
- [x] T1.3 integration — `POST /api/v1/entries/fund-in` naming another home's fund or holder returns 404 ✅
- [x] T1.4 unit — `test_a_payment_to_someone_who_doesnt_hold_the_home_fund_is_refused` ✅
- [x] T1.5 unit — `test_the_same_payment_id_with_another_method_is_refused` (409; same id and values answers the saved one) ✅
- Changed: Phase 4's `test_money_put_in_the_home_fund_is_refused` is removed; B1 reverses its rule, and T3.1 refuses a home fund payment without a purpose or method instead.
- [x] T1.6 web integration — payment-form: Rent, amount, bKash, transaction ID, a holder and a receipt are sent; the line says "Hijam confirms it" ✅
- [x] T1.7 web integration — payment-form shows the server's 400 refusal ✅ _(passed on its first run: the refusal handling came with T1.6's form; taking out the error line made it fail)_

### B2 — The holder confirms or rejects it; confirmed, it counts in their cash and the member's I paid

- [x] T2.1 unit — `test_a_confirmed_home_fund_payment_counts_in_the_holders_cash` ✅ _(passed on its first run: `held_cash` already sums per fund)_
- [x] T2.2 unit — `test_a_confirmed_home_fund_payment_counts_in_the_members_i_paid` _(pins Phase 4's `paid_by`: expected to pass once B1 exists)_ ✅
- [x] T2.3 web integration — Needs you names a payment's purpose: "Maruf paid you ৳3,887.50 · Rent", with Confirm and Reject ✅
- [x] T2.6 web integration — Needs you names the fund of my payment someone else recorded: "Rabbi Hasan recorded ৳3,887.50 you put in the home fund" ✅ _(added while building: the line named the grocery fund for every fund, wrong for a payment recorded under B6)_
- [ ] T2.4 integration — anyone but the holder confirming gets 403 _(skipped: Phase 4's B17 tests cover it; same code path for both funds)_
- [ ] T2.5 web integration — Home's I paid card shows the amount _(skipped: Phase 4's group 13 test covers the card; the sum is backend, T2.2)_

### B3 — Purpose and method rules; transaction ID rules

- [x] T3.1 unit — `test_payment_purpose_and_method_rules_by_fund` (parametrized: home fund without purpose, home fund without method, grocery fund with a purpose → 400) ✅
- [x] T3.2 integration — `POST /api/v1/entries/fund-in` with a transaction ID over 40 characters, or without a method, returns 422 ✅
- [x] T3.3 unit — `test_the_database_refuses_payment_fields_on_other_kinds` (test_models: `paid_for` or `method` on groceries, `transaction_ref` without a method) ✅ _(passed on its first run: the CHECKs came with the group's migration in B1; dropping `ck_entry_method_kind` made it fail)_
- [x] T3.4 unit — `test_every_check_matches_its_enum` gains `PaidFor` and `PaymentMethod` ✅ _(no change needed: it reads every StrEnum column from the models, so it covers both)_

### B4 — I paid is one page for every purpose

- [x] T4.1 web integration — i-paid-page lists Rent, Prepaid utilities, Postpaid utilities, General payment, Put into grocery fund, Groceries I bought (no Deposit, no A bill I paid); Groceries I bought shows Add groceries; Rent shows the payment form ✅
- [x] T4.2 web integration — i-paid-page says who confirms for a member, and "Saved right away" for the owner and managers ✅ _(the form says who confirms by who got the money: "Saved right away: you got it." when the owner or a manager names themselves)_
- Changed: `app-shell-test.gts` lists I paid after Expenses for every role (the nav item from requirements.md → Screens).

### B5 — My recent

- [x] T5.1 web integration — My recent lists only my entries this month, latest first, with their status, each linking to its entry page ✅
- [x] T5.2 web integration — a payment saved on I paid joins My recent, and the form starts again ✅ _(added while building: without it a second press sent the same payment)_
- [x] T5.3 web integration — groceries saved on I paid join My recent, and their form starts again ✅ _(added while building, as T5.2; Add groceries' `@onSaved` now passes the saved entry)_

### B6 — The owner or a manager records a payment for any member

- [x] T6.1 integration — `test_the_owner_records_rent_for_a_member_received_by_himself_saved_confirmed`: the owner records rent for Maruf received by themselves: 201, confirmed, credited to Maruf _(passes once B1 exists: Phase 4's rule)_ ✅
- [x] T6.2 web integration — record-payment-page: Member, Received by ("Me · saved now", "Hijam Shusil · they confirm"), Category and method are sent for Maruf ✅
- [x] T6.3 web acceptance — a member opening `/expenses/payments/new` is sent Home; Quick actions has no Record payment for them ✅ _(with the owner's way in from Quick actions and Expenses → Funds, `record-payment-test.ts`)_
- [ ] T6.4 unit — received by another holder, the member confirms first _(skipped: Phase 4's B68 tests cover it; same code path)_

### B7 — Purpose and method shown

- [x] T7.1 web unit — `paidForText` and `methodText` in `utils/payments.ts` ✅ _(`paidForText`'s half passed on its first run: it came with T2.3)_
- [x] T7.2 web integration — Recent payments shows "Rent · bKash" ✅
- [x] T7.4 web integration — a payment recorded joins Recent payments ✅ _(added while building, as T5.2: `putMoneyIn` now puts the payment in the month on screen, as the other saves do)_
- [x] T7.3 web integration — Funds' Money put in shows "bKash · credited to Maruf" and lists home fund payments with their purpose ✅ _(each fund under its own heading with its own total, as Who holds the funds does)_
- [x] T7.5 web integration — the entry page says a payment's purpose, method, transaction ID and whom it was paid to ✅ _(added while building: requirements.md → Screens asks for it, and I paid's My recent links payments to their page, which read as groceries)_
- [x] T7.6 web integration — a waiting payment in Recent payments says whom it waits for: "Rent Waiting for Hijam" ✅ _(added while matching the design: WebPayments.html tags a waiting payment)_
- Changed: while matching WebPayments.html, Received by became a select that starts on "Me", and Category and Method became chips; T6.2 and T7.4 choose them that way, and T6.2 also checks Received by starts on "Me (Rabbi) · saved now".

### B8 — A waiting payment in is edited by its sender, the owner or a manager

- [x] T8.1 unit — `test_the_sender_edits_a_waiting_payment_and_the_history_keeps_both` ✅
- [x] T8.2 unit — `test_editing_a_payment_the_member_confirmed_asks_them_again` ✅
- [x] T8.3 integration — `PUT /api/v1/entries/{id}`: a member editing another's payment gets 403; another home's entry gets 404 ✅
- [x] T8.4 integration — `PUT /api/v1/entries/{id}` returns 409 for a confirmed payment and for a body whose `kind` doesn't match (parametrized) ✅
- [x] T8.5 integration — `PUT /api/v1/entries/{id}` with an unknown method returns 422 ✅ _(passed on its first run: Pydantic refuses the value through the union)_
- [x] T8.8 unit — `test_a_payment_edit_keeps_the_rules_of_a_new_one` (a holder who doesn't hold the fund, a date after today, a used receipt, no purpose → 400) ✅ _(added while building: without it an edit could get around B1's and B3's rules)_
- [x] T8.9 web unit — a payment edit's history row reads "Purpose Rent → General payment · Method bKash → Cash · Transaction ID 8F3K2Q → — · Who got the money Rabbi Hasan → Hijam Shusil" ✅ _(added while building: B8 says the history shows the old and new values; the row showed the raw field names; a new case in `entries-test.ts`' history table)_
- [x] T8.10 unit — `test_a_waiting_payment_offers_edit_to_its_sender_the_owner_and_managers` ✅ _(added while building: T8.6 showed `may_edit` allowed groceries only, so the entry page never offered Edit on a payment)_
- Changed: Phase 4's groceries edits send `kind: "grocery"` now that the `PUT` body is a tagged union: the `edited()` helper in `test_service.py` and five `PUT` bodies in `test_api.py`, nothing else.
- [x] T8.6 web integration — entry page: Edit on a waiting payment opens the payment form filled in and saves it ✅
- [x] T8.7 web integration — add-groceries' edit sends `kind: 'grocery'` _(changed test: Phase 4's edit test, `entry-page-test.gts` › Edit opens the form filled from the entry and sends the changes with why)_ ✅ _(built with the contract: the new types need it)_

### B9 — Removing a holder is refused while a payment waits for them

- [x] T9.1 unit — `test_a_holder_with_a_home_fund_payment_waiting_cant_be_removed` _(pins Phase 4's check: expected to pass once B1 exists)_ ✅
