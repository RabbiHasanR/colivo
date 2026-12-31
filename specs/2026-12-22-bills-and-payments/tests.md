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
- [x] T7.7 web integration — a rejected or withdrawn payment in Recent payments is tagged "Rejected" or "Withdrawn" ✅ _(added after group 8: untagged, it looked as if it counted)_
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

## Group 3 — Bills and Bills to pay

Backend acceptance: `backend/tests/ledger/test_api.py::test_a_bill_added_unpaid_is_marked_paid_from_the_home_fund` (the owner adds Cook ৳2,500 for this month; Bills to pay lists it; Hijam, a manager holding home fund cash, pays ৳2,500 toward it; `GET /bills` shows it Paid; Bills to pay no longer lists it, and Already paid shows Hijam)
Web acceptance: `web/tests/acceptance/bills-to-pay-test.ts` › the owner adds the cook's bill on Expenses → Bills and a home fund holder marks it paid on Bills to pay

Before the behaviours, a `refactor(web)` commit renames Phase 2's web `bill` (bill categories) to `bill-category`, so `bill` means a bill the home owes (sketch choice 1).

### B10 — The owner or a manager adds a bill not paid yet; it shows on Bills to pay

- [x] T10.1 unit — `test_the_owner_adds_a_bill_not_paid_yet_and_its_history_keeps_it` (left = amount, Not paid; a `create` row under `entity = bill`) ✅
- [x] T10.2 integration — `POST /api/v1/bills` returns 201 `BillOut`; the same id with the same values again returns 200 and saves nothing new ✅
- [x] T10.3 integration — `POST /api/v1/bills` with an id already used with other values returns 409 ✅
- [x] T10.4 unit — `test_a_bill_for_an_archived_category_or_a_month_out_of_range_is_refused` (parametrized: archived category, before the first month, after next month → 400) ✅
- [x] T10.5 integration — `POST /api/v1/bills` naming another home's bill category returns 404 ✅ _(passed on its first run: T10.4's category check reads the home; taking the home out of it made it fail)_
- [x] T10.6 web integration — add-bill, Not paid yet: Bill, Month, Amount, Due date and Note are sent; no receipt or Paid to is asked ✅
- [x] T10.7 web integration — add-bill shows the server's 400 refusal ✅

### B11 — A bill paid on the spot: by a member's pocket, or a holder's home fund cash with or without their pocket

- [x] T11.1 unit — `test_a_bill_a_member_paid_from_their_pocket_is_saved_confirmed_and_credited` (pocket part = amount; Paid to = the category's contact when none is sent) ✅ _(its first run failed on an import, not red; I wrote the code, then saw it fail by taking out the Paid to default)_
- [x] T11.2 unit — `test_a_bill_paid_from_home_fund_cash_and_pocket_takes_the_shared_part` ✅
- [x] T11.3 unit — `test_a_bill_paid_keeps_the_paid_to_sent_and_refuses_a_contact_who_left` (400) ✅
- [x] T11.4 integration — `POST /api/v1/entries/bills` returns 201 `SavedEntryOut` with `bill_category`, `paid_to` and the home fund in `funds` ✅
- [x] T11.5 unit — `test_the_same_bill_payment_id_with_another_amount_is_refused` (409; the same values answer the saved entry) ✅
- [x] T11.6 integration — `POST /api/v1/entries/bills` naming another home's category, member, contact or receipt returns 404 (parametrized) ✅
- [x] T11.7 unit — `test_a_bill_payment_keeps_the_rules_of_an_entry` (parametrized → 400: a payer who doesn't hold the home fund paying from it, a payer who left, a date after today, a used receipt) ✅
- [x] T11.8 web integration — add-bill, A member: the member, date, amount, what it was, Paid to (starting on the category's contact) and the receipt are sent from the pocket ✅
- [x] T11.9 web integration — add-bill, The home fund: only home fund holders are offered as payer; with my pocket, the shared part is sent ✅

### B12 — Expenses → Bills: owed bills with paid, waiting, left and status; bills paid on the spot; the month's total

- [x] T12.1 unit — `test_a_months_bills_show_what_is_paid_waiting_and_left` (৳2,500 with ৳1,000 confirmed and ৳500 waiting → Part paid, left ৳1,000; one paid in full → Paid; one untouched → Not paid; removed bills and other months' bills left out) ✅
- [x] T12.2 unit — `test_the_months_bills_total_is_owed_bills_and_confirmed_bills_paid_on_the_spot` (a payment toward an owed bill isn't added again) ✅
- [x] T12.3 integration — `GET /api/v1/bills?month=` returns 200 `{bills, total}`; a month the page doesn't offer returns 400 ✅
- [x] T12.4 integration — `GET /api/v1/entries` lists a bill paid with `bill_category`, `bill` and `paid_to` ✅ _(passed on its first run: entries_out names a bill paid's category, bill and Paid to since T11.1; leaving the bill out made it fail)_
- [x] T12.5 web unit — `billStatusText` in `utils/bills.ts` (Not paid, Part paid, Paid) ✅
- [x] T12.6 web integration — bills-tab: an owed bill reads "Paid ৳1,000 of ৳2,500" with Part paid and Payment waiting; a bill paid on the spot shows its status; the month's total from the server ✅
- [x] T12.7 web integration — bills-tab: an owed bill's row opens its bill page; a bill paid on the spot opens its entry page ✅

### B13 — Bills to pay: what is left this month, earlier months, totals by class, already paid

- [x] T13.1 unit — `test_bills_to_pay_lists_the_months_bills_with_something_left` (class, due date, Paid to's name and primary phone, left; paid bills left out) ✅
- [x] T13.2 unit — `test_bills_to_pay_lists_earlier_months_unpaid_bills_by_month` ✅
- [x] T13.3 unit — `test_bills_to_pay_totals_each_class_and_all_of_them` ✅
- [x] T13.4 unit — `test_bills_to_pay_lists_the_months_bill_payments_with_who_paid` ✅
- [x] T13.5 integration — `GET /api/v1/bills/to-pay?month=` returns 200 with `lines`, `earlier`, `by_class`, `total`, `free_to_spend`, `short_by`, `already_paid`, `can_pay`; another home's bills are never listed ✅
- [x] T13.6 web integration — bills-to-pay-page: Whom we owe (bill, class tag, due, "To Rahima Begum · 01911-223344", amount), From September, the class totals with Household only above ৳0, and Already paid ✅
- [x] T13.7 web integration — the nav lists Bills to pay after I paid for every role; Home's Quick actions has Bills to pay ✅
- [x] T13.8 integration — `GET /api/v1/home/summary` carries this month's total to pay, and Home's Bills to pay card shows it _(added at Gate 2: the card showed Phase 2's "৳0 · Add bills in settings" placeholder)_ ✅
- [x] T13.9 unit — `test_only_the_owner_and_managers_see_the_landlords_phone_on_bills` (the month's bills, a bill and Bills to pay, Estimated lines included) ✅ _(added in the security review: members got the landlord's phone, against FR-112)_

### B14 — Worked-out Landlord rent and estimate lines, tagged Estimated, until a bill of that kind is entered or paid

- [x] T14.1 unit — `test_landlord_rent_shows_from_the_homes_rent_until_a_rent_bill_is_entered_or_paid` (parametrized: nothing → a line at the home's rent, estimated; a bill row → gone; a bill paid → gone) ✅
- [x] T14.2 unit — `test_a_default_estimate_shows_until_a_bill_of_that_kind_is_entered_or_paid` (archived categories and "Actual only" have no line) ✅
- [x] T14.3 web integration — an estimated line is tagged Estimated ✅ _(passed on its first run: the Estimated tag came with the row in B13; verified by removing it)_

### B15 — Free to spend and Short by

- [x] T15.1 unit — `test_free_to_spend_is_every_holders_home_fund_cash_and_short_by_the_rest` (two holders; short when the bills are more, none when not) ✅
- [x] T15.2 web integration — Short by "৳1,461" with "Bills to pay ৳3,081, free to spend ৳1,620."; no Short by card when not short ✅

### B16 — Mark paid from held cash: capped, Paid to named; staff confirmed, a fund keeper's waits with its cash held

- [x] T16.1 unit — `test_the_owner_marks_a_bill_paid_from_held_cash_saved_confirmed` (the bill's left drops; Paid at ৳0 left) ✅
- [x] T16.2 unit — `test_a_fund_keepers_bill_payment_waits_for_staff_with_its_cash_held` (their cash drops at once; a reject gives it back) ✅
- [x] T16.3 integration — `POST /api/v1/entries/{id}/confirm` on a fund keeper's bill payment by that fund keeper returns 403; by the owner returns 200 ✅ _(passed on its first run: T16.2 brought the rule; taking bills out of it made it fail)_
- [x] T16.4 unit — `test_paying_more_than_is_left_of_the_bill_or_than_is_held_is_refused` (parametrized → 400: more than left, more than held, a removed bill) ✅
- [x] T16.5 unit — `test_a_bill_paid_from_held_cash_shows_in_the_home_funds_spent` ✅
- [x] T16.6 web integration — mark-paid-dialog: amount (starting on what is left), date, Paid to (starting on the line's contact) and receipt are sent with `bill_id` from the home fund; Bills to pay shows the new answer ✅
- [x] T16.7 web integration — mark-paid-dialog shows the server's 400 refusal ✅
- [x] T16.8 web integration — Needs you names a fund keeper's bill payment: "Hijam paid ৳1,000 · Cook", with Confirm and Reject ✅

### B17 — Mark paid on a worked-out line asks the actual amount first

- [x] T17.1 web integration — Mark paid on Landlord rent asks the actual amount, sends `POST /bills` with it, then `POST /entries/bills` with that bill's id ✅
- No backend test: it is two existing endpoints (sketch choice 5), covered by B10 and B16.

### B18 — Edit and remove a bill, never below what is paid or waiting; both kept in its history

- [x] T18.1 unit — `test_the_owner_changes_a_bills_amount_due_date_and_note_and_the_history_keeps_both` ✅
- [x] T18.2 unit — `test_a_bill_cant_go_below_what_is_paid_or_waiting_on_it` (400; a waiting payment counts) ✅
- [x] T18.3 unit — `test_a_bill_is_removed_only_while_nothing_is_paid_or_waiting_on_it` (400 with one waiting; removed with its history; removed again → 409) ✅
- [x] T18.4 integration — `PUT /api/v1/bills/{id}`: a removed bill returns 409; another home's returns 404; amount 0 returns 422 (parametrized) ✅
- [x] T18.5 integration — `GET /api/v1/bills/{id}` returns the bill with its payments and history; another home's returns 404 ✅
- [x] T18.6 web integration — the bill page shows its payments and history; Edit sends amount, due date, note and why ✅
- [x] T18.7 web integration — Remove sends why and goes back to Expenses → Bills; a refusal shows in the dialog ✅

### B19 — A bill above ৳0 on a month's 1st; a bill paid names its bill and has a receipt; only bills have Paid to

- [x] T19.1 integration — `POST /api/v1/bills` returns 422 for amount 0, a month not a 1st, a note over 200 (parametrized) ✅
- [x] T19.2 integration — `POST /api/v1/entries/bills` returns 422 for both `bill_id` and `bill_category_id`, neither, or no note without `bill_id` (parametrized) ✅ _(passed on its first run: the validator came with BillPaymentIn in T11.1; taking it out made all three fail)_
- [x] T19.3 unit — `test_the_database_refuses_bill_fields_on_other_kinds` (test_models: a bill without its category or receipt, or with a holder; `bill_id` on groceries; Paid to on money put in) ✅ _(passed on its first run: the CHECKs came with the group's migration in B10; dropping ck_entry_bill_category made it fail)_
- [x] T19.4 unit — `test_the_database_refuses_a_bill_of_zero_or_a_month_not_a_first` (test_models) ✅ _(passed on its first run, as T19.3; dropping ck_bill_month made it fail)_
- [x] T19.5 unit — `test_every_check_matches_its_enum` covers `EntryKind.BILL` and `ChangeEntity.BILL` _(expected to pass unchanged: it reads every StrEnum column)_ ✅

### B20 — Two payments of one bill at once can't pay more than is left

- [x] T20.1 unit — `test_two_payments_of_one_bill_at_once_cannot_pay_more_than_is_left` (two threads, as Phase 4's cap test) ✅ _(passed on its first run: T16.1 locks the bill row; without the lock it failed 3 runs of 3)_

### B21 — Bills only from the home fund and the pocket; members read-only

- [x] T21.1 unit — `test_a_bill_paid_from_the_grocery_fund_is_refused` (400) ✅
- [x] T21.2 integration — a member adding, changing or removing a bill, or recording a bill payment, returns 403 (parametrized; the last one changes in group 4, B25) ✅
- [x] T21.3 web integration — a member sees Expenses → Bills, the bill page and Bills to pay without Add a bill, Edit, Remove or Mark paid ✅ _(passed on its first run: the buttons were gated by role, can_edit and can_pay as they were built; verified by breaking each gate)_

### B22 — October 2026: Rabbi's I paid is ৳11,410.00

- [x] T22.1 unit — `test_october_2026_rabbis_i_paid_matches_the_spreadsheet` (৳3,690 groceries from his pocket, the ৳1,050 internet bill from his pocket, ৳6,670 rent → total 11,410.00, pocket 4,740.00, fund 6,670.00) ✅

### Not selected

- [ ] T16.9 web integration — Mark paid shows the cash I hold _(not selected: the backend refuses more than held (T16.4), and the design shows no cash line)_
- [ ] T11.10 web integration — add-bill's refusal on a paid bill _(not selected: the same form and error line as T10.7)_

### Tests that change (approved at Gate 2)

- The rename: Phase 2 web tests that import `services/bills` or `builders/bills`, or name the `'bill'` resource, take the new names; no assertion changes.
- `app-shell-test.gts`: the nav lists Bills to pay after I paid.
- `quick-actions-test.gts`: Bills to pay for every role.
- Tests listing Expenses' tabs gain Bills; tests pinning `EntryOut`'s fields gain `bill_category`, `bill` and `paid_to`.

## Group 4 — Money given for a bill and I paid a bill

Backend acceptance: `backend/tests/ledger/test_api.py::test_money_given_for_a_bill_pays_it_with_the_pocket_for_the_rest` (Cook ৳1,600 this month; Rabbi holds ৳2,000 of home fund cash and gives Maruf ৳1,500 for Cook; Maruf confirms it; Maruf records ৳1,600 toward Cook from the money given and his pocket; Rabbi confirms it; `GET /bills` shows Cook Paid with nothing left; the entry's pocket part is ৳100; `GET /funds` shows Maruf with ৳0 of home fund money left)
Web acceptance: `web/tests/acceptance/pay-a-bill-test.ts` › a member given money for the cook pays it on I paid a bill (Home's Money given to you shows "Cook · ৳1,500"; Pay › opens I paid a bill with Cook chosen; Given money + my pocket, ৳1,600 and a receipt send the bill payment; I paid's My recent lists it Waiting)

### B23 — A home fund holder gives money to pay a bill; the member confirms it

- [x] T23.1 unit — `test_a_home_fund_holder_gives_money_for_a_bill_which_waits_for_the_member` (waiting, names the bill; locked in the giver's cash; once Maruf confirms, it is his home fund money given) ✅ _(the group's migration came with it: the give names its bill)_
- [x] T23.2 unit — `test_a_give_that_cannot_pay_a_bill_is_refused` (parametrized → 400: the home fund without a bill, the grocery fund with a bill, a removed bill, a bill with nothing left, more than the giver holds) ✅ _(the last case passed on its first run: Phase 4's cap)_
- [x] T23.3 unit — `test_only_a_home_fund_holder_gives_money_for_a_bill` (a grocery fund keeper who doesn't keep the home fund → 403) ✅
- [x] T23.4 unit — `test_the_same_give_id_for_another_bill_is_refused` (409; the same values answer the saved entry) ✅
- [x] T23.5 integration — `POST /api/v1/entries/give` with the home fund and a bill returns 201, waiting, with `bill` (id, name, due date) ✅ _(passed on its first run: T23.1 brought it; leaving the bill off the entry made it fail)_
- [x] T23.6 integration — `POST /api/v1/entries/give` naming another home's bill returns 404 ✅ _(passed on its first run: T23.2's bill check reads the home; taking the home out of `get_bill` made it fail)_
- [x] T23.7 unit — `test_the_database_lets_only_bills_and_gives_name_a_bill` (test_models: a give with a bill is saved; money put in or a handover with a bill is refused) ✅ _(passed on its first run: the migration came with T23.1; without it the give was refused)_
- [ ] T23.8 integration — `POST /api/v1/entries/give` 422 _(not selected: Phase 4's give 422 test covers the body; `bill_id` is a plain UUID)_
- [x] T23.9 web integration — give-money-page, To pay a bill: Which bill lists this month's bills and earlier months' bills to pay; choosing Cook starts Amount at ৳1,500; Who will pay lists the current members but me; fund, bill, member and amount are sent; the hint reads "Maruf gets ৳1,500 for Cook. When they pay, the bill is marked paid." ✅
- [x] T23.10 web integration — the To pay a bill card shows the server's 400 refusal ✅ _(passed on its first run: the refusal came with T23.9's form; taking out the error line made it fail)_
- [x] T23.11 web integration — give-money-page shows the groceries card only to grocery fund holders and the bill card only to home fund holders; "You can give up to" with "you hold …, free to spend …" ✅ _(two tests: the cards by holder, and the figure)_
- [x] T23.12 web acceptance — a home fund keeper who doesn't keep the grocery fund opens Give money and sees only To pay a bill ✅ _(beside Phase 4's "a member who holds no fund … lands on the Funds tab", unchanged)_
- [x] T23.13 web integration — Bills to pay: Give to a member on a bill's line for a holder opens Give money with that bill chosen; none on Estimated lines; none for members ✅
- [x] T23.14 web integration — Needs you names money given for a bill: "Rabbi Hasan gave you ৳1,500 · Cook", with Confirm and Reject ✅ _(a give's reject reads Not received, as Phase 4's)_
- [x] T23.15 web integration — To pay a bill says "Maruf confirms it before they can spend it." under its button ✅ _(added in the design match: requirements.md → Screens lists it, and the card lacked it)_

### B24 — The member reports the bill paid from money given, the pocket or both; it waits for the owner or a manager

- [x] T24.1 unit — `test_a_member_pays_a_bill_from_money_given_and_their_pocket_in_one_entry` (৳1,600 with ৳1,500 given: shared ৳1,500 from home fund money given, pocket ৳100, waiting; his money given left ৳0) ✅
- [x] T24.2 unit — `test_paying_more_than_is_left_of_money_given_is_refused` (parametrized → 400: ৳1,600 from the money given alone; with the pocket, a shared part of ৳1,600) ✅ _(passed on its first run: Phase 4's cap on what you hold; taking it out made both fail)_
- [x] T24.3 unit — `test_bill_money_is_the_home_funds_money_given_not_the_grocery_funds` (Maruf has ৳500 of grocery money given only: a bill paid from money given → 400) ✅ _(passed on its first run: T24.1 brought the home fund's money given; spending grocery money given made it fail. That groceries still spend grocery money given is pinned by Phase 4's tests)_
- [x] T24.4 unit — `test_a_members_bill_payment_counts_once_the_owner_confirms_it` (Cook shows Paid, nothing left) _(expected to pass once T24.1 lets members pay: group 3's rule)_ ✅ _(taking bills out of who staff confirm made it fail)_
- [x] T24.5 integration — `POST /api/v1/entries/bills` by a member, from money given, returns 201, waiting for the owner or a manager ✅ _(passed on its first run: T24.1 brought it; a 403 for every member made it fail)_
- [x] T24.12 unit — `test_a_bills_page_lists_its_payments_not_money_given_for_it` ✅ _(added while building: once a give names a bill, the bill page listed it as a payment, and T24.1 showed money given counted as paid on the bill)_
- [x] T24.6 web integration — pay-bill-page: Cook with "Due 31 Oct · you were given ৳1,500", amount, date, Given money + my pocket and a receipt are sent with `bill_id`, `paid_from: given`, `with_pocket`; "Waits for the owner or a manager." ✅
- [x] T24.7 web integration — pay-bill-page offers Money given to me and Given money + my pocket only while I have home fund money given; each option says its line ("Paid with the money you were given.", …) ✅
- [x] T24.8 web integration — pay-bill-page lists earlier months' bills under "From October" ✅
- [x] T24.9 web integration — pay-bill-page shows the server's 400 refusal ✅
- [x] T24.10 web integration — I paid lists A bill I paid, which shows the bill form below the picker ✅ _(changed test: T4.1 said no A bill I paid)_
- [x] T24.13 web integration — pay-bill-page says "Saved right away." and Save for the owner or a manager ✅ _(added while building: D's line under the button differs by role)_
- [x] T24.14 web integration — a bill paid on I paid joins My recent, named by its bill ("12 Dec | Cook | ৳1,600 | Waiting") ✅ _(added while building: My recent listed only payments and groceries)_
- [ ] T24.11 web integration — a save on `/i-paid/bill` goes to I paid _(not selected: the web acceptance test walks it)_

### B25 — A member reports a bill paid on the spot; it waits and never counts toward the cost per meal

- [x] T25.1 unit — `test_a_members_bill_paid_on_the_spot_waits_and_never_counts_in_the_cost_per_meal` (bulbs ৳300, Household, from his pocket; confirmed, the cost per meal is unchanged) _(expected to pass once B24 lets members pay)_ ✅ _(counting bills in the groceries total made it fail)_
- [x] T25.2 web integration — pay-bill-page, a category paid on the spot: What was it? and Paid to (starting on the category's contact) are sent with `bill_category_id`, `note` and `paid_to_contact_id` from the pocket ✅
- [ ] T25.3 integration — `POST /api/v1/entries/bills` 422 _(not selected: T19.2 covers the body)_

### B26 — Money given for a bill that is left over is handed back to a home fund holder

- [x] T26.1 unit — `test_money_given_for_a_bill_left_over_is_handed_back_to_a_home_fund_holder` (Maruf pays ৳1,400 of ৳1,500 and hands ৳100 back to Hijam; Hijam confirms it: his home fund cash grows ৳100, Maruf's money given is ৳0) _(may pass on its first run: Phase 4's hand-back reads per fund)_ ✅ _(it did; making the hand-back read grocery money given only made it fail. No code change: `POST /entries/handover` already takes the home fund)_
- [x] T26.2 web integration — money-given-card: Hand back › on the bill row opens the hand-back dialog for the home fund, with its holders ✅
- [x] T26.4 web unit — Needs you reads "Maruf hands back ৳1,500 of home fund money" for a home fund hand-back ✅ _(added while building: it said "of grocery money" for both funds)_
- [ ] T26.3 unit — a hand-back of more than is left is refused _(not selected: Phase 4's B28 tests cover it; same code path for both funds)_

### B27 — Money with members, the Funds page and Home's Money given to you name the bill

- [x] T27.1 unit — `test_money_with_members_names_the_bill_money_was_given_for` (home fund `with_shoppers`: Maruf, Cook, given, spent counting his bill paid from it, left) ✅
- [ ] T27.2 integration — `GET /api/v1/funds` carries the bill _(not selected: T27.1 covers it; the field is plain schema)_
- [x] T27.3 web integration — give-money-page, Money with members now: "Maruf | Cook | Home fund | ৳1,500" beside the grocery rows ✅
- [x] T27.4 web integration — money-given-card: "Cook · ৳1,500", "From the home fund · due 31 Oct", Pay › opens `/i-paid/bill?bill=<id>` ✅
- [x] T27.5 web integration — Funds page: a home fund shopper's row in Who holds the funds names the bill ("Given for Cook, not spent") ✅ _(reworded while building: "· spent ৳1,500" is Home's grocery fund in and out, which lists the grocery fund only; Who holds the funds is the row that said "groceries" for home fund money)_

### Tests that change (approved at Gate 2)

- Phase 4's `test_a_give_from_the_home_fund_is_refused` is removed: T23.2's "home fund without a bill" case replaces it, with the new message.
- T21.2's `pay` case: a member records a bill **someone else** paid → 403 (members now pay their own). Done with B24; the router refuses it, as for groceries.
- `test_api.py`'s pin of a bill paid's `bill` gains `name` and `due_on` (done with B23); no test pinned `ShopperOut`'s fields, so none changed for `bill`.
- `i-paid-page-test.gts` (T4.1) lists A bill I paid.
- `expenses-test.ts`' request count for Give money: unchanged after all; its user holds only the grocery fund, so Give money doesn't read Bills to pay.

## Group 5 — Fix and resend, groceries for another member

Backend acceptance: `backend/tests/ledger/test_api.py::test_a_rejected_payment_is_fixed_and_sent_again` (Hijam pays Rabbi ৳3,887.50 rent; Rabbi rejects it as Amount doesn't match; Hijam's `PUT` with ৳4,000 and a new receipt answers 200, waiting; Rabbi confirms it and his home fund cash grows ৳4,000; the history reads created, rejected (Amount doesn't match), sent again, confirmed)
Web acceptance: `web/tests/acceptance/fix-and-resend-test.ts` › a member fixes a rejected payment and sends it again (the entry page of Hijam's rejected rent shows Fix and send again; he changes the amount, adds a new receipt and presses Send again; the page reads Waiting and its history shows Rejected and Sent again)

### B28 — The sender fixes rejected groceries, a payment in or a bill paid and sends it again with a new receipt; it waits again and the history keeps the rejection

- [x] T28.1 unit — `test_a_rejected_entry_sent_again_waits_again_and_its_history_keeps_the_rejection` (parametrized: groceries, payment in, bill paid; waiting with `decided_by`, `decided_at`, `reject_reason` and `reject_note` empty; the last two history rows are rejected, with its reason, and sent again, with what changed) ✅
- [x] T28.2 unit — `test_rejected_fund_groceries_sent_again_hold_the_cash_again` (Shusil's ৳800 of grocery fund groceries is rejected and he has ৳500 left since: sending ৳800 again → 400, ৳500 holds it again; a rejected entry gives nothing back to the cap) ✅ _(the code came with T28.1; spending the entry's own cash again made it fail)_
- [x] T28.3 unit — `test_a_rejected_entry_offers_edit_to_its_sender_only` (`can_edit` true for the sender, false for the owner and a manager) ✅
- [x] T28.4 unit — `test_the_sender_withdraws_their_rejected_entry` (`can_withdraw` true; withdrawn, reject fields cleared, the history keeps the rejection) ✅
- [x] T28.5 unit — `test_the_sender_edits_a_waiting_bill_paid_and_the_history_keeps_both` (amount and Paid from change; the bill stays) ✅
- [x] T28.6 unit — `test_a_bill_paid_edit_keeps_the_rules_of_a_new_one` (parametrized → 400: more than the bill has left, not counting this entry; more than the money given) ✅ _(with the grocery fund and a used receipt added: the edit keeps all of a new one's rules; the money given case passed on its first run, Phase 4's cap)_ _(a day after today added on 24 Dec: an edit never checked the date)_
- [x] T28.7 unit — `test_a_waiting_bill_paid_offers_edit_to_its_sender_the_owner_and_managers` ✅
- [x] T28.8 integration — `PUT /api/v1/entries/{id}` with `kind: bill` returns 200, waiting, with the history ✅
- [x] T28.15 unit — `test_a_rejected_entrys_page_offers_what_the_buyer_can_spend_now` ✅ _(added while building: the page counted the rejected entry's own cash as not spent, so Paid from offered too much)_
- [x] T28.16 unit — `test_a_bill_paids_page_offers_the_home_fund_money_given` ✅ _(added while building: the bill form edits from the entry page's `spendable`, whose money given was the grocery fund's)_
- [ ] T28.9 integration — `PUT` 422 for a bill body _(not selected: Pydantic; the PUT 422 test exists)_
- [x] T28.10 web integration — entry page, my rejected groceries: Fix and send again, not Edit; it opens Add groceries with the receipt empty ("+ New receipt (required)"), Send again disabled until a receipt is added; it sends `PUT` with the new `receipt_id` and the page reads Waiting ✅
- [x] T28.11 web integration — entry page, my rejected bill paid: Fix and send again opens the I paid a bill form with the bill fixed and sends `PUT` with `kind: bill` ✅
- [x] T28.12 web integration — the entry page of a bill paid reads "Bill entry" and names the bill (Cook) and Paid to ✅
- [x] T28.13 web unit — `historyText`: a sent-again row reads "Sent again · Receipt replaced · Amount ৳450 → ৳400" ✅ _(with a bill paid's note and Paid to: Paid to had no words)_
- [ ] T28.14 web — Withdraw on a rejected entry _(not selected: the button follows `can_withdraw`, covered by Phase 4's entry-actions tests; T28.4 sets the flag)_
- [x] T28.17 web unit — a bill paid confirmed, rejected or withdrawn has the bills on screen read again ✅ _(added 24 Dec: they kept showing the old amounts)_
- [x] T28.18 unit — `test_a_bill_paid_edited_to_name_a_contact_the_home_cant_pay_is_refused` (another home's → 404; one who left → 400) ✅ _(added in the security review: the edit didn't check whom it was paid to)_
- [x] T28.19 unit — `test_a_rejected_payment_of_a_bill_removed_since_isnt_sent_again` (400 "This bill was removed."; it stays rejected) ✅ _(added in group 16, then the last one, asked for by the user: it could be sent again and confirmed on the removed bill)_

### B29 — Sending again with the old receipt is refused (400); only the sender can (403)

- [x] T29.1 unit — `test_sending_a_rejected_entry_again_with_its_old_receipt_is_refused` (400 "Add a new receipt to send it again.") ✅ _(passed on its first run: B28's `check_editable` brought it; taking the check out made it fail)_
- [x] T29.2 unit — `test_only_its_sender_sends_a_rejected_entry_again` (parametrized, the owner and a manager → 403 "Only its sender sends an entry again.") ✅ _(passed on its first run: B28's `check_editable` brought it; taking the check out made it fail)_
- [ ] T29.3 integration — another home's rejected entry → 404 _(not selected: Phase 4's 404 test covers `PUT`)_

### B30 — The reject dialog says the sender can fix it and send it again

- [x] T30.1 web integration — the reject dialog for groceries, a payment in and a bill paid reads "Nothing is counted. Maruf sees your reason and can fix it and send it again." _(entry-actions-test's line changes; Needs you's give and hand-back lines keep theirs)_ ✅

### B31 — A member records groceries another current member bought, from the buyer's pocket; the owner or a manager confirms them

- [x] T31.1 unit — `test_a_member_records_groceries_another_member_bought_from_their_pocket` (waiting, buyer Hijam, recorded by Maruf; Rabbi confirms them and they count in Hijam's I paid) ✅ _(passed on its first run: the service already took any buyer, and the 403 was the router's (T31.3); recording it as the recorder's made it fail)_
- [x] T31.2 unit — `test_the_buyer_cannot_confirm_groceries_recorded_for_them` (Hijam → 403) _(may pass on its first run: Phase 4's `check_confirmer`)_ ✅ _(passed on its first run: Phase 4's `check_confirmer`; taking out its staff check made it fail)_
- [x] T31.3 integration — `POST /api/v1/entries/groceries` by a member naming Hijam, from the pocket, returns 201, waiting, `member` Hijam _(replaces Phase 4's 403 test)_ ✅
- [x] T31.4 web integration — add-groceries, a member: Bought by shows, me first; choosing Hijam leaves Paid from with only "Their pocket"; `member_id` and `pocket` are sent ✅ _(`member_id` now goes only for someone else's groceries: none means mine)_
- [x] T31.5 web integration — Needs you, groceries a member recorded for someone else: "Hijam Shusil · ৳450 · Rice, oil · added by Maruf" ✅
- [ ] T31.6 unit — naming someone who left → 400 _(not selected: Phase 4's staff check covers it; same code path)_

### B32 — Groceries for another member can't come from a fund or money given (400)

- [x] T32.1 unit — `test_groceries_a_member_records_for_someone_else_come_from_their_pocket_only` (parametrized → 400 "Groceries for someone else are paid from their pocket.": grocery fund, home fund, money given) ✅
- [x] T32.3 unit — `test_editing_groceries_a_member_recorded_for_someone_else_keeps_their_pocket` ✅ _(added while building: an edit could move them onto the buyer's fund cash)_
- [ ] T32.2 unit — staff still choose a fund _(not selected: Phase 4's tests pin it)_

### B33 — The buyer sees them on Your entries; the buyer and the sender see them once decided

- [x] T33.1 unit — `test_the_sender_sees_groceries_they_recorded_for_someone_else_once_decided` (parametrized: confirmed, rejected; the confirmed row is new, the rejected one already shows) ✅
- [x] T33.2 unit — `test_the_buyer_sees_groceries_recorded_for_them_once_by_its_latest_change` (one row per entry, waiting then confirmed, sorted by when it was decided) ✅ _(the buyer is Shusil, a member: a manager's own groceries save confirmed)_
- [x] T33.3 web unit — `updateText`: the sender's "Rabbi confirmed your groceries for Hijam ৳450" and "Rabbi rejected your groceries for Hijam ৳450 · Amount doesn't match"; the buyer's, decided by someone other than the recorder, "Rabbi confirmed groceries Maruf added for you ৳450" and its rejected line ✅

### Choices (approved at Gate 2)

- The resend is a history action of its own, `sent_again`, with its changes.
- A bill paid's edit keeps its bill; amount, date, Paid from, note, Paid to and receipt change.
- The buyer's decided wording shows only when someone other than the recorder decided it.
- The entry page names a bill paid ("Bill entry", the bill, Paid to), laid out as WebEntryHistory.

### Tests that change (approved at Gate 2)

- Phase 4's `test_a_member_recording_groceries_for_someone_else_answers_403` is removed; T31.3 replaces it.
- `test_editing_an_entry_not_waiting_or_not_groceries_is_refused` loses its `rejected` case (T28.1 covers it).
- entry-actions-test's reject line reads "…and can fix it and send it again."
- needs-you-test's "lists my money someone else recorded…" reject line reads the same _(found while building: Gate 2 took it for a hand-back, but it is a payment in, which its sender can fix)_
- add-groceries-test's "a member's form has no Bought by…" becomes T31.4.
- quick-actions-test: a member gets Bought by, and a member's reads gain `GET members`; any acceptance test counting a member's requests gains `GET members` too.
- entries-test's `updateText` confirmed case recorded by Shusil stays "Rabbi added groceries for you ৳450" (the recorder decided it). The `updateText` tests pass who is looking (`myId`), which it now needs to tell the sender from the buyer; their texts are unchanged.
- Setup only, found while building: entry-test's and groceries-test's acceptance tests log Maruf in with Maruf's id, and your-entries-test sets Maruf as who is looking; their GIVEN already said so, and Your entries now reads who is looking.

### Added after group 5 (review fix, 23 Dec)

A bill paid from money given showed "Grocery money given"; it is the home fund's.

- [x] web unit — `paidParts`: a bill paid from home fund money given and the payer's pocket reads "Home fund money given 800.00", "Hijam's pocket 440.00" ✅
- [x] web unit — `paidFromText` names "Home fund money given" and "Home fund money given + pocket" for a bill paid from it ✅
- [x] web unit — a bill paid's history reads "Paid from Home fund money given → Home fund money given + pocket" ✅

## Group 6 — Return or exchange

Backend acceptance: `backend/tests/ledger/test_api.py::test_a_return_with_an_exchange_lowers_the_entry_and_the_pocket_part` ✅ (passes with B37; Maruf, a member, is the payer, as Hijam is a manager in the test flat) (Hijam pays a ৳800 Household bill on the spot, wire, ৳300 from home fund money given + ৳500 pocket; Rabbi confirms it. Hijam `POST`s a return: returned ৳800, took a plug ৳350 with its receipt, reason Wrong item → 201, waiting, `amount` ৳450. Rabbi confirms it: the entry's `money_back` is ৳450, the month's bills total counts ৳350 for it, Hijam's I paid pocket goes ৳500 → ৳50, his money given left is unchanged)
Web acceptance: `web/tests/acceptance/return-test.ts` › a member returns wire for a plug and the owner confirms it (on Hijam's confirmed wire entry he presses Return or exchange, sets ৳800 returned, turns on I took something else, Plug, 2-pin ৳350 with its receipt, sees Money back ৳450, adds the slip and sends; the entry page lists the return Waiting; as Rabbi, Needs you reads "Hijam Shusil returned ৳800 of a bill · ৳450 back", he confirms, and the entry page reads "Returned ৳450") ✅ _(Money back reads ৳450, not ৳450.00, as `formatTaka` shows taka; its waiting return says it is on a bill, `original_kind` from T34.21. It found the return page losing its entry when the entry page closed after it: the page now takes the route's model)_

### B34 — The payer, the owner or a manager records a return or exchange on confirmed groceries or a confirmed bill paid on the spot; it waits for the owner or a manager, or is saved confirmed when they record it

- [x] T34.1 unit — `test_a_members_return_waits_and_mirrors_its_entry` (Maruf's ৳450 grocery fund groceries, returned ৳200, nothing taken → waiting, kind return, `original_id`, `member_id` Maruf, `amount` 200, returned, taken, reason and receipt saved) ✅ _(Maruf's ৳800 of wire from his pocket rather than grocery fund groceries: the fund case is T37.2)_
- [x] T34.2 unit — `test_a_return_the_owner_or_a_manager_records_is_saved_confirmed` (parametrized: the owner on Maruf's entry; a manager on their own) ✅
- [x] T34.3 unit — `test_only_the_payer_the_owner_or_a_manager_records_a_return` (a fund keeper or another member → 403; the sender of groceries recorded for someone else is not the payer) ✅
- [x] T34.4 unit — `test_the_owner_or_a_manager_confirms_a_return_never_its_sender` (member → 403, sender → 403, owner confirms) ✅
- [x] T34.5 unit — `test_a_return_is_dated_from_its_entrys_day_to_today` (parametrized → 400: before the original's day, after today) ✅
- [x] T34.6 unit — `test_a_return_needs_unused_receipts` (parametrized → 400: the slip already a receipt, the taken receipt already used, the same file for both) ✅
- [x] T34.7 unit — `test_a_returns_taken_receipt_is_a_receipt_everyone_sees` (`is_receipt` is true for a `taken_receipt_id`) ✅
- [x] T34.8 unit — `test_the_same_return_sent_twice_is_saved_once` (same id and details → the saved one; other details → 409) ✅
- [x] T34.9 integration — `POST /api/v1/entries/{id}/returns` returns 201 with the return's fields; sent again, 200 ✅
- [x] T34.10 integration — `POST …/returns` on another home's entry, or naming another home's receipt, returns 404 ✅ _(passed on its first run once the route existed: `get_entry` and `ready_attachment`, the latter added with T34.6, answer it; checked the bodies: "Entry not found.", "File not found.")_
- [x] T34.11 integration — `POST …/returns` with taken above 0 and no taken receipt or note returns 422 (the endpoint's one 422) ✅
- [x] T34.12 model — `test_return_checks_refuse_impossible_rows` (parametrized, one per new CHECK: a return without `original_id`, `returned`, `taken` or `return_reason`; `returned` ≤ 0; `taken` < 0; `amount ≠ returned − taken`; taken without a taken receipt and the reverse; return fields on groceries; a return with a holder; ৳0 on another kind) ✅ _(plus `test_a_return_with_0_back_is_saved` for the widened amount rule, and `test_return_fields_are_refused_on_groceries`; the base return row first broke the old holder rule, so each case went red before its CHECK)_
- [x] T34.13 model — `test_a_taken_receipt_is_used_once` (`uq_entry_taken_receipt_id`) ✅
- [x] T34.14 web integration — return page as a member: "Up to ৳800 left on this entry", the original entry card, the shop-credit note; the date, Value returned stepper (typed), the I took something else switch showing What you took, Its price and "+ Receipt for what you took (required)", reasons Not needed, Wrong item, Damaged, Other, the slip; sends `POST` with the fields and opens the entry page; the button reads Send for confirmation with the footnote ✅
- [x] T34.15 web integration — the return page as the owner reads "Save return" and has no footnote ✅ _(passed on its first run: the label was written with T34.14's button; checked it fails with the member's label kept for the owner)_
- [x] T34.16 web integration — a return's entry page: eyebrow "Return", a link to its entry, Value returned, Taken instead (Plug, 2-pin ৳350), Money back ৳450, Reason, both receipts; Confirm and Reject for the owner ✅
- [x] T34.17 web integration — Needs you lists a waiting return: "Hijam Shusil returned ৳800 of a bill · ৳450 back" ✅ _(needed the original's kind from the API: T34.21)_
- [x] T34.18 web unit — `updateText`: a rejected return reads "Rabbi rejected your return ৳450 · Amount doesn't match" ✅ _(its own test, not a case added to the existing loop)_
- [ ] T34.19 integration — 403 through the API _(not selected: T34.3 at service level; the router only passes the member)_
- [ ] T34.20 web — Withdraw on a return _(not selected: follows `can_withdraw`, Phase 4's tests)_
- [x] T34.21 unit — `test_a_return_says_what_kind_of_entry_it_returns` (`original_kind` in `EntryOut`, one query for all the originals; added while building T34.17) ✅

### B35 — A return can't be more than is left after earlier returns, waiting ones included, even two at once; what is taken can't be more than what is returned, and needs its own receipt

- [x] T35.1 unit — `test_a_return_can_be_no_more_than_is_left_of_its_entry` (parametrized on ৳800 with an earlier ৳500 return: waiting → ৳301 400, ৳300 passes; confirmed → same; rejected → ৳800 passes) ✅
- [x] T35.2 unit — `test_taking_more_than_was_returned_is_refused` (400) ✅
- [x] T35.3 unit — `test_an_entrys_page_says_what_is_left_to_return` (`left_to_return` and `returns`, latest first, every status) ✅
- [x] T35.4 unit, slow — `test_two_returns_sent_at_once_cant_return_more_than_is_left` (two sessions, ৳500 each on ৳800: one passes, one 400; the lock on the original row, as Phase 4's concurrent spend test) ✅ _(passed on its first run: the lock on the original row came with T34.1; without it both returns saved, 3 runs of 3. Not tagged slow, as Phase 4's race tests, which run in about 0.5 s)_
- [x] T35.5 web integration — return page blocks sending: Value returned above what is left → "Only ৳800 is left on this entry, so you can't return more than that."; price above the value returned → "What you took costs more than you returned. Add the extra as a new entry."; both read "Can't send: check the amounts", disabled ✅ _(blocked, the hint shows instead of the money back, as the design hides its lines)_
- [x] T35.6 web integration — a 400 from the API shows on the return page under the form ✅ _(passed on its first run: the refusal came with T34.14's submit; checked it fails with the error hidden)_
- [ ] T35.7 web — Money back display _(not selected: the one agreed display, shown ৳450 in T34.14; no logic branches on it)_

### B36 — A confirmed return lowers what its entry counts by the money back, in the cost per meal or the bills total, and the entry shows "Returned ৳450"; a waiting or rejected one changes nothing

- [x] T36.1 unit — `test_confirmed_returns_lower_the_months_groceries` (৳800 groceries, a ৳450-back return: waiting → 800, confirmed → 350, rejected → 800; counted in the original's month though recorded in the next) ✅
- [x] T36.2 unit — `test_confirmed_returns_lower_the_months_bills_total` (bills paid on the spot less money back; waiting not) ✅
- [x] T36.3 unit (meals) — `test_meal_month_cost_per_meal_counts_groceries_less_their_returns` ✅ _(passed on its first run: meals reads `confirmed_groceries`, which T36.1 made net; without that it read ৳500 and ৳166.67)_
- [x] T36.4 unit — `test_an_entry_says_the_money_back_of_its_confirmed_returns` (`money_back` in `GET /entries` lists; a waiting return doesn't count; no query per entry, as B62's query count) ✅ _(`returned_entries` answers both `money_back` and T36.5's "has a return" in one query)_
- [x] T36.5 unit — `test_groceries_with_a_return_cant_be_deleted` (409; `can_delete` false) ✅
- [x] T36.6 web integration — entry page: "Returned ৳450", the Returns list with each return (status, "৳450 back") linking to it; Return or exchange shows only with `can_return` ✅
- [x] T36.7 web integration — a Groceries row and a Bills row (paid on the spot) show "Returned ৳450"; ৳0 money back shows nothing ✅ _(written at `EntryStatus`, which both rows and the entry page use, as the rejected and deleted notes are)_

### B37 — Money back lowers the payer's pocket part first; any shared part comes back to the cash it came from, and money given goes back to a holder as a hand-back

- [x] T37.1 unit — `test_money_back_lowers_the_pocket_part_first` (parametrized on ৳300 money given + ৳500 pocket: back ৳450 → pocket part 450, no shared; back ৳650 → pocket 500, shared 150, given) ✅
- [x] T37.2 unit — `test_a_confirmed_returns_shared_part_goes_back_to_its_cash` (parametrized: held home fund cash → the holder's cash +150; money given → given left +150 and a hand-back of it is allowed; waiting → nothing moves) ✅ _(the hand-back itself isn't sent again: it reads the same money given left, Phase 4's cap)_
- [x] T37.3 unit — `test_i_paid_counts_the_pocket_less_confirmed_returns` (`paid_by` pocket 500 → 50; a waiting return changes neither pocket nor waiting) ✅
- [x] T37.4 unit — `test_an_earlier_returns_pocket_part_is_used_before_the_next` (two returns, ৳400 then ৳300 back on a ৳500 pocket part: the second takes pocket 100, shared 200) ✅
- [x] T37.5 unit — `test_an_entrys_page_says_how_much_of_its_pocket_part_is_left` (`pocket_left`, for the return page's hint) ✅
- [x] T37.6 web integration — the return page's hint by money back against `pocket_left`: "The money back comes out of your pocket part first…" or "Your pocket part is used up, so the rest of the money back belongs to the home fund. It shows as money with you until you hand it back to a holder of that fund." ✅ _(the fund named by the entry's fund; a shared part from fund cash the payer holds: T37.7)_
- [x] T37.7 web integration — money back beyond the pocket part on an entry paid from fund cash the payer holds reads "Your pocket part is used up, so the rest of the money back goes back to the grocery fund cash you hold." ✅ _(wording agreed 24 Dec, after the group)_

### B38 — Returns aren't offered, and are refused (400), on unconfirmed entries, payments toward a bill, money put in, money given, handovers and refunds

- [x] T38.1 unit — `test_a_return_on_anything_but_bought_groceries_or_bills_is_refused` (parametrized → 400: waiting, rejected or deleted groceries; a payment toward a bill; money put in; money given; a handover; a return; refunds come in group 8) ✅
- [x] T38.2 unit — `test_can_return_is_offered_only_where_a_return_is_allowed` (true for the payer, owner, manager on confirmed groceries with something left; false for another member, with nothing left, on a payment toward a bill) ✅ _(written as two tests: `test_can_return_is_offered_to_the_payer_the_owner_and_managers` and `test_can_return_isnt_offered_with_nothing_left_or_on_a_bill_owed`; `may_return` now holds the rule `record_return` and `can_return` share)_
- [x] T38.3 web — the return route sends back to the entry page when `can_return` is false ✅
- [ ] T38.4 web — no button on these kinds _(not selected: follows `can_return`, T36.6; set by T38.2)_

### Choices (approved at the sketch)

- A return counts in its original's month.
- A rejected return isn't sent again: withdraw it or record a new one.
- Groceries with a waiting or confirmed return can't be deleted.
- "Returned ৳X" shows only when money back is above ৳0.
- The Funds page lists stay as they are.
- Your entries shows a return only when someone rejected it.
- The return page's hints have no worked-out amounts (`pocket_left`); the button reads Send for confirmation for a member, Save return for the owner or a manager.

### Tests that change

- None expected. `test_every_check_matches_its_enum` picks up `return` and `ReturnReason` by itself.

## Group 7 — Corrections

Backend acceptance: `backend/tests/ledger/test_api.py::test_a_members_correction_counts_only_once_confirmed` (Maruf, a member, has confirmed ৳340 "Eggs, bread" from his pocket; he sends a correction to ৳430 with a new receipt and "Receipt says 430"; November's groceries total stays ৳340 and `GET /entries` lists the entry with `pending_correction` ৳430; Rabbi confirms it; the total is ৳430, `GET /entries` lists only the new version, and the old one's page has `replaced_by`)
Web acceptance: `web/tests/acceptance/correction-test.ts` › a member sends a correction and the owner confirms it (on his confirmed ৳340 entry Maruf presses Send correction, types ৳430, a new receipt and a reason, sends it; the page shows "Correction pending · ৳430"; he logs out, Rabbi logs in, Needs you reads `Maruf sent a correction "Eggs, bread" ৳340 → ৳430`, he confirms; the old entry's page reads "Corrected · see the current one ›")

### B39 — A member sends a correction of their own confirmed groceries, bill paid or payment in; it waits for whoever confirms that kind; until then the old values count and Expenses shows "Correction pending · ৳430"

- [x] T39.1 unit — `test_a_members_correction_waits_as_a_new_version` ✅ (Maruf's confirmed ৳340 groceries corrected to ৳430 → a new grocery entry, waiting, `original_id` the entry, `created_by` Maruf, its items; the old one stays confirmed)
- [x] T39.2 unit — `test_a_waiting_correction_counts_nowhere` ✅ and `test_a_waiting_correction_of_a_bill_paid_counts_nowhere` ✅ (parametrized by reader, `COUNTED`: the month's groceries total, the grocery fund cash Maruf holds, money given left to him, Home's I paid, a bill's waiting sum, Bills to pay's paid on the spot; each reads as before the correction)
- [x] T39.3 unit — `test_a_payment_ins_correction_waits_for_its_holder` ✅ (Maruf's confirmed ৳1,000 put in, received by Hijam; his correction waits for Hijam: on Hijam's Needs you, and Rabbi confirming it → 403)
- [x] T39.4 unit — `test_a_members_correction_checks_its_receipt` ✅ (parametrized → 400: a new amount with the old receipt; a receipt already on another entry; a new date with the old receipt is saved)
- [x] T39.5 unit — `test_a_correction_sent_twice_is_saved_once` ✅ (the same id again → the same correction, 200; an id another entry uses → 409)
- [x] T39.6 unit — `test_an_entry_says_its_pending_correction` ✅ (`pending_correction` id and amount on the current version in `GET /entries` and on its page; the waiting correction isn't listed itself; no query per entry)
- [x] T39.7 unit — `test_a_correction_says_the_amount_it_replaces` ✅ (`previous_amount` ৳340 on the waiting correction in Needs you, and on an owner's confirmed correction in Your entries)
- [x] T39.8 integration — `test_a_correction_of_another_homes_entry_or_with_its_receipt_answers_404` ✅ — `POST /entries/{id}/corrections` on another home's entry, or naming another home's receipt → 404
- [x] T39.9 integration — `test_a_correction_with_no_reason_answers_422` ✅ — `POST …/corrections` with no reason → 422 (the endpoint's one 422)
- [ ] T39.10 integration — 403 through the API _(not selected: T45.1 at service level; the router only passes the member)_
- [x] T39.11 web integration — the groceries form correcting a member's confirmed entry: "Reason (required)", Paid from and the split locked, the button reads Send correction; sends `POST …/corrections` with a new id, kind, the fields and the reason ✅
- [x] T39.12 web integration — the payment form correcting a member's confirmed payment in: the holder locked; sends the payment's correction ✅
- [x] T39.13 web integration — the bill paid form correcting a member's confirmed bill paid: sends the bill's correction ✅
- [x] T39.14 web integration — entry page: Send correction for its member with `can_correct` opens the form titled "Send correction"; after sending, the entry is read again ✅
- [x] T39.15 web integration — `EntryStatus`: an entry with `pending_correction` reads "Correction pending · ৳430", linked to the correction's page (rows and the entry page use it) ✅
- [x] T39.16 web unit — `waitingText`: `Maruf sent a correction "Eggs, bread" ৳340 → ৳430` ✅
- [x] T39.17 web unit — service `correct` ✅ (added while building: a member's correction is sent and its entry read again, the month on screen showing it pending; T42.13 for the owner's)
- [x] T39.18 web unit — `entryRefusal` ✅ (added while building: the API names an edit's or a correction's fields under its kind, "body.grocery.amount", which no form showed; one about several fields is the form's message)
- [x] T39.19 web integration — the groceries form: a new amount on groceries all from a fund sends the fund's part as it was, with the pocket ✅ (added while building)

### B40 — Once a correction is confirmed the new values count everywhere and the history shows both; a rejected or withdrawn correction leaves the entry as it was, and the sender sees the reason

- [x] T40.1 unit — `test_confirming_a_correction_replaces_its_entry` ✅ (Rabbi confirms → the correction confirmed, the old version replaced, the month's total ৳430, the cash it shares from the new shared part)
- [x] T40.2 unit — `test_a_rejected_or_withdrawn_correction_leaves_its_entry` ✅ (parametrized: rejected by Rabbi, withdrawn by Maruf → the old version confirmed and counting, no `pending_correction`)
- [x] T40.3 unit — `test_an_entrys_history_lists_every_version` ✅ (on either version's page: created, confirmed, a Corrected row with "amount ৳340 → ৳430" and its reason, then its confirmation; the old version's `replaced` status isn't a row)
- [x] T40.4 unit — `test_my_rejected_correction_is_on_my_updates` ✅ (Maruf's Your entries lists it with Rabbi's reason)
- [x] T40.5 web unit — `historyText`: a Correction row by Maruf with "Amount ৳340 → ৳430" and its reason ✅ (the page already renders `historyText`)
- [x] T40.6 web unit — `updateText`: a rejected correction reads "Rabbi rejected your correction ৳430 · Amount doesn't match" ✅
- [x] T40.7 web unit — a correction confirmed, rejected or withdrawn has the month on screen read again ✅ (added while building)

### B41 — A member's correction keeps who it is for, the fund, the holder and the shared part; a new amount changes the pocket part and can't go below the shared part

- [x] T41.1 unit — `test_a_members_correction_keeps_where_it_was_paid_from` ✅ (parametrized → 400: another Paid from, another shared part, another holder on a payment in)
- [x] T41.2 unit — `test_a_members_new_amount_moves_the_pocket_part` ✅ (৳300 of grocery fund + ৳500 pocket, corrected to ৳700 → shared ৳300, pocket ৳400. To ৳250: the form sends the locked ৳300, which the body's split rule already refuses, 422 "The shared part can't be more than the total."; a body without the pocket gets T41.1's 400)
- [ ] T41.3 web — the locked Paid from _(not selected: in T39.11)_

### B42 — The owner or a manager changes any confirmed groceries, bill paid or payment in directly with a reason, the source and shared part included, the cap checked again; it counts at once, and the member sees "Rabbi corrected your groceries ৳860 → ৳680"

- [x] T42.1 unit — `test_a_correction_by_the_owner_or_a_manager_counts_at_once` ✅ (parametrized: owner, manager → saved confirmed, the old version replaced, the month's total at once)
- [x] T42.2 unit — `test_the_owners_correction_checks_the_cap_without_the_old_version` ✅ (Maruf holds ৳500 of the grocery fund and spent ৳400 of it; corrected to ৳500 all from it → saved; to ৳600 → 400 not enough)
- [x] T42.3 unit — `test_the_owner_may_keep_the_receipt_for_a_new_amount` ✅ (choice 9)
- [x] T42.4 unit — `test_a_bill_paid_on_the_spot_may_change_its_category` ✅ (a payment toward a bill the home owes naming another category → 400; choice 10)
- [x] T42.5 unit — `test_a_correction_by_someone_else_is_on_my_updates` ✅ (Rabbi's correction of Maruf's ৳860 to ৳680 on Maruf's Your entries, not on Rabbi's)
- [x] T42.8 unit — `test_the_owners_correction_follows_its_kinds_rules` ✅ (added while building: a bill paid moved to the grocery fund → 400 "Bills are paid from the home fund."; money put in moved to someone who doesn't hold its fund → 400, as when saved)
- [x] T42.9 unit — `test_a_correction_follows_the_rules_its_entry_was_saved_with` ✅ (added while building: a day after today, a purpose on grocery fund money, no note on the spot, a contact who left → 400; a body of another kind → 409)
- [x] T42.10 unit — `test_a_correction_of_a_bill_paid_by_someone_else_is_on_my_updates` ✅ (added while building: T42.5 for bills and payments in)
- [x] T42.11 unit — `test_a_saved_correction_answers_with_the_total_and_funds_it_changed` ✅ (added while building: the month's total, and the old version's fund when the source moves)
- [x] T42.12 unit — `test_an_entrys_page_says_what_its_buyer_can_spend_on_a_correction` ✅ (added while building: the owner's form needs the cap; T42.4 also checks the category change in the history)
- [x] T42.6 web integration — entry page as the owner: Edit on a confirmed entry opens the form with "Reason (required)", Paid from open, Save correction; after saving, the new version's page opens ✅
- [x] T42.7 web unit — `updateText`: "Rabbi corrected your groceries ৳860 → ৳680" ✅
- [x] T42.13 web unit — service `correct`, the owner's ✅ (added while building: the new version takes its entry's place in the month on screen, with the answer's total and no read)
- [x] T42.14 web integration — the owner's payment form: who got it is open, and a payment that doesn't say how it was paid stays so ✅ (added while building)
- [x] T42.15 web integration — the owner's bill form on the spot: another category, the home fund and its shared part, in "their" words ✅ (added while building)

### B43 — Only one version of an entry ever counts, and only one correction of it waits at a time (409, and by the database)

- [x] T43.1 unit — `test_only_one_correction_waits_at_a_time` ✅ (a second → 409, and the owner's direct one too)
- [x] T43.2 unit — `test_a_corrected_entry_is_corrected_again_from_its_first` ✅ (corrected twice → `original_id` the first entry, both older versions replaced, one confirmed)
- [x] T43.3 model — `test_one_version_of_an_entry_counts` ✅ (`uq_entry_counting_version`: two confirmed in one chain refused; a confirmed return on it saved)
- [x] T43.4 model — `test_one_correction_waits_per_entry` ✅ (`uq_entry_waiting_correction`: two waiting in one chain refused; two waiting returns saved)
- [x] T43.5 model — `test_a_correction_may_keep_its_versions_receipt` ✅ (the partial unique on `receipt_id`: a correction with its version's receipt saved; two first entries with one receipt refused: the existing `test_two_entries_never_share_a_receipt`)
- [ ] T43.6 unit — two corrections at the same moment _(not selected: the entry row lock and T43.4's index)_

### B44 — Lowering a confirmed payment in is refused when it would take the holder's cash below ৳0

- [x] T44.1 unit — `test_lowering_a_payment_in_cant_take_its_holder_below_0` ✅ (Hijam received Maruf's ৳1,000 and spent ৳800 of it; parametrized → 400: Rabbi's correction to ৳700, Hijam confirming Maruf's correction to ৳700; ৳800 is saved, leaving ৳0. The first draft's ৳100 and ৳200 were miscounted)
- [x] T44.2 unit — `test_a_correction_cant_pay_more_than_is_left_of_its_bill` ✅ (added while building, choice 11: at send and at confirm)

### B45 — A member can't correct someone else's entry (403), nor money given, a handover, a return or a refund (409)

- [x] T45.1 unit — `test_a_member_cant_correct_someone_elses_entry` ✅ (403; groceries Maruf recorded for Hijam too, choice 2)
- [x] T45.2 unit — `test_only_current_confirmed_groceries_bills_and_payments_are_corrected` ✅ (parametrized → 409, `can_correct` false: waiting, rejected, a replaced version, money given, a handover, a return, an entry with a return, choice 4)
- [x] T45.3 unit — `test_a_correction_is_never_edited` ✅ (`PUT` on a waiting or rejected correction → 409, `can_edit` false; choice 3)
- [x] T45.4 unit — `test_an_entry_with_a_waiting_correction_isnt_deleted_or_returned` ✅ and `test_a_replaced_version_isnt_deleted` ✅ (`can_delete` and `can_return` false, delete → 409, return → 400; a replaced version isn't deleted; choices 4, 5)

### B46 — Expenses lists the current version of a corrected entry; the old version's page says "Corrected · see the current one ›", and the history lists every version

- [x] T46.1 unit — `test_expenses_list_the_current_version` ✅ (after the correction is confirmed, `GET /entries` lists the new version, not the old)
- [x] T46.2 unit — `test_a_replaced_version_names_its_current_one` ✅ (`replaced_by` the current version, after two corrections too)
- [ ] T46.3 — the history of every version _(not selected: T40.3)_
- [x] T46.4 web integration — entry page of a replaced version: "Corrected · see the current one ›" linking to `replaced_by`; no Edit ✅

### Choices (approved at the sketch)

- What counts lives once: `COUNTED` (confirmed, or waiting but not a waiting correction) replaces the "waiting or confirmed" filters.
- A member's own entry is one whose `member_id` is theirs.
- A correction is never edited: waiting or rejected, its sender withdraws it and sends a new one.
- No correction while the entry has a waiting or confirmed return; no return while a correction waits.
- Only the current version is deleted, and not while a correction waits.
- `EntryOut.previous_amount`: the amount of the version a correction replaces, worked out from the chain.
- Confirm and Reject are on the correction's own page; "Correction pending · ৳430" links there (agreed 24 Dec).
- After saving, the owner or a manager opens the new version; a member's entry is read again.
- Only a member's new amount needs a new receipt.
- Only a bill paid on the spot changes its category.
- `check_correction` (a payment in's holder above ৳0, a bill's left) runs at send and at confirm.

### Tests that change

- Queries that read "waiting or confirmed" move to `COUNTED`; their tests should pass unchanged. `test_every_check_matches_its_enum` picks up `replaced` by itself.

## Group 8 — Refunds

Backend acceptance: `backend/tests/ledger/test_api.py::test_a_refund_counts_once_the_member_confirms_it` (Rabbi holds ৳5,000 of the home fund and refunds Hijam ৳2,000 by bKash; it waits for Hijam: Rabbi can spend ৳3,000, the fund's total is still ৳5,000; Hijam finds it in `GET /entries/waiting` and confirms it; the total is ৳3,000)
Web acceptance: `web/tests/acceptance/refund-test.ts` › the owner refunds a member who confirms it on Home (on Record a payment Rabbi chooses Refund, Hijam, ৳2,000 and a receipt, and saves; Recent payments shows "Waiting for Hijam" and −৳2,000; he logs out, Hijam logs in, Needs you reads "Did you get ৳2,000 back? · Refund from Rabbi"; he confirms it and it leaves the list)

### B47 — The owner or a manager records a refund from the home fund cash they hold; it waits for the member, locked in the payer's cash

- [x] T47.1 unit — `test_a_refund_waits_for_the_member_locked_in_the_payers_cash` ✅ (owner, manager → a `refund` entry with holder the payer and member Hijam, from held home fund cash, keeping its method and transaction ID; the payer still holds it but can't spend it)
- [x] T47.2 unit — `test_a_refund_is_never_more_than_the_payer_can_spend` ✅ (Rabbi holds ৳5,000, ৳1,000 of it locked in a waiting handover: ৳4,000 is saved; ৳4,001 → 400, even while Hijam holds more)
- [x] T47.3 unit — `test_a_refund_checks_its_date_and_receipt` ✅ (→ 400: a day after today, a receipt already on another entry)
- [x] T47.4 unit — `test_a_refund_sent_twice_is_saved_once` ✅ (the same id → the same refund, 200; the id with another amount → 409)
- [x] T47.5 model — `test_a_refund_needs_a_receipt_and_two_people` ✅ (the database refuses one with no receipt, or with the payer as the member)
- [x] T47.6 integration — `POST /entries/refund` with no method → 422 (the endpoint's one 422) ✅
- [x] T47.7 integration — another home's member or receipt → 404 ✅
- [x] T47.8 web integration — Record a payment form, Refund chosen: "Paid from" shows the home fund cash I hold in place of Received by, I'm not in Member, and the design's line shows; it sends the refund with a new id ✅
- [x] T47.9 web integration — the form shows the API's refusal (400) and keeps what was typed, with the same id on the next try ✅
- [x] T47.10 web integration — Recent payments: a refund reads "Refund", "Waiting for Hijam", "−৳2,000", with Withdraw for its payer only ✅
- [x] T47.11 web unit — service `refund`: only the save is sent; the refund joins the month on screen and the funds take the answer ✅
- [ ] T47.12 unit — two refunds at the same moment _(not selected: the same lock on the payer's row as money given)_

### B48 — It counts only once the member confirms; "Not received" or a withdrawal gives the cash back

- [x] T48.1 unit — `test_only_the_member_confirms_their_refund` ✅ (it is in Hijam's waiting list; Hijam confirms → confirmed, and the payer holds ৳2,000 less; Rabbi or another manager confirming → 403)
- [x] T48.2 unit — `test_a_refund_not_received_or_withdrawn_gives_the_cash_back` ✅ (rejected by Hijam, withdrawn by Rabbi → Rabbi can spend all ৳5,000 again)
- [x] T48.3 unit — `test_a_refund_not_received_is_on_its_payers_updates` ✅ (with the reason and note)
- [x] T48.4 unit — `test_a_refund_isnt_edited_corrected_or_deleted` ✅ (each → 409; `can_edit`, `can_correct` and `can_delete` false, once rejected too)
- [x] T48.5 unit — `test_a_refund_doesnt_change_what_the_member_paid` ✅ (Home's I paid stays the same once confirmed)
- [x] T48.6 web unit — `waitingText`: "Did you get ৳2,000 back? · Refund from Rabbi" for the member; "Rabbi Hasan refunds Hijam Shusil ৳2,000" for others ✅
- [x] T48.7 web unit — `updateText`: "Hijam rejected your refund ৳2,000 · Money not received" ✅
- [x] T48.8 web integration — `EntryActions` on a refund: Confirm and **Not received**; the dialog starts at "Money not received" and doesn't offer to fix it and send it again ✅
- [x] T48.9 web integration — Recent payments: a rejected refund is tagged "Not received", with no "Waiting for" ✅
- [x] T48.11 unit — `test_a_refund_not_received_isnt_withdrawn` ✅ (`can_withdraw` false, 409; added while building: other rejected entries can be withdrawn instead of sent again, B28)
- [ ] T48.10 web — the Funds tab's Waiting to be confirmed lists it _(not selected: the tab lists whatever the API sends; T47.1 covers it being sent, T48.6 the words)_

### B49 — A refund to yourself or to a member who has left is refused (400); a member or fund keeper recording one is refused (403)

- [x] T49.1 unit — `test_a_refund_to_yourself_or_a_past_member_is_refused` ✅ (→ 400)
- [x] T49.2 unit — `test_a_member_or_fund_keeper_cant_record_a_refund` ✅ (→ 403, even for a keeper who holds home fund cash)
- [ ] T49.3 integration — 403 through the API _(not selected: T49.2; the router only passes the member)_
- [ ] T49.4 web — Record a payment hidden from members _(not selected: covered in group 2)_

### End-to-end (the phase's one)

- [x] `web/e2e/bills-and-payments.spec.ts` ✅ — a member pays rent to a holder, who confirms it; the owner adds the cook's bill and gives money for it; the member pays it with that money and their pocket; the owner confirms; Bills to pay shows it paid

### Choices (approved at the sketch)

- For a refund, "Paid from: Home fund cash you hold (৳5,000)" replaces the design's Received by, and the payer isn't in Member.
- No `note`: the design's form has none (the API table in requirements.md listed an optional one).
- Withdraw is on the Funds tab and on the refund's row in Recent payments.
- A refund not received isn't fixed and sent again: the payer records a new one.
- Home's I paid doesn't change; a refund lowers the member's balance (Phase 6).
- Free to spend is all the home fund's cash until Phase 7, so the cap is what the payer holds.

## Group 10 — Expenses in one place

Backend acceptance: `backend/tests/ledger/test_api.py::test_a_bill_not_in_our_bills_is_paid_and_saved_to_them_in_one_request` (Rabbi, the owner, sends `POST /entries/bills` with `new_bill` "Water filter", Postpaid, ৳1,200 from his pocket: 201, confirmed; `GET /bill-categories` lists it and `GET /entries` says ৳1,200 spent on bills; the same request again answers 200, with still one bill and one entry)
Web acceptance: `web/tests/acceptance/add-expense-test.ts` › the owner pays a bill that isn't in our bills and saves it for next time (on Expenses Rabbi opens + Add expense, chooses A bill and + Another bill, types "Water filter", ticks Save it to our bills, picks Postpaid, enters ৳1,200 and a receipt, and saves; one request is sent, the popup closes, the list and Spent this month show it; opened again, Which bill? offers Water filter)

### B52 — Expenses lists the month's groceries and bills paid

- [x] T52.1 web integration — All lists both, latest first, with type (Groceries, Bill, Household), who paid, paid from, amount and status; money put in, given, handed over, returned or refunded is not a row ✅
- [x] T52.2 web integration — Groceries and Bills and household each list only their own ✅
- [x] T52.3 web integration — Who paid offers Everyone, Me, then the others; it narrows the rows together with paid from and status ✅
- [x] T52.4 web acceptance — the tab and month are in the address, and changing tab reads nothing ✅
- [x] T52.5 web integration — a bill's note shows on its row, unless it is the bill's name (after review) ✅
- [x] T52.6 web integration — and on its page (after review) ✅

### B53 — What was spent this month, and still to pay

- [x] T53.1 unit — `test_a_months_spent_is_confirmed_groceries_and_bills_less_returns` ✅ (groceries ৳800, and ৳300 waiting; internet ৳1,050; ৳1,000 of the cook's ৳2,500; wire ৳800 with ৳450 back → groceries ৳800, bills ৳2,400, total ৳3,200)
- [x] T53.2 unit — `test_a_bill_counts_in_the_month_it_was_paid` ✅ (October's cook, paid in November → in November's)
- [x] T53.3 unit — `test_a_change_to_a_bill_paid_answers_what_its_month_spent` ✅ (saved, confirmed, corrected; only groceries can be deleted)
- [x] T53.4 web integration — the four cards show the server's amounts ✅
- [x] T53.5 web unit — service: a confirmed bill's save sets the month's spent from the answer, with no second read of the entries ✅

### B54 — One + Add expense form

- [x] T54.1 web integration — each choice shows only its own fields ✅
- [x] T54.2 web integration — who confirms, and who can be chosen as payer, by role ✅
- [x] T54.3 web integration — Is it paid? is offered to the owner and managers only; Not paid yet asks the month, due date and note, with no receipt or Paid from, and sends `POST /bills` ✅
- [x] T54.4 web acceptance — Home's Add expense opens it on Expenses; closing it clears the address ✅
- [x] T54.5 web acceptance — the members, bills and contacts are read only when the form opens ✅
- [x] T54.6 web acceptance — once an expense is saved, Expenses says so and shows them all _(added while building, from the agreed mockup)_ ✅
- [x] T54.7 web integration — Add expense points to Funds for money given to someone at home (added while building) ✅
- [x] T54.8 web integration — Add expense opened from money I hold starts Paid from there; another choice starts at the pocket (after review) ✅

### B55 — Household things with priced items

- [x] T55.1 unit — `test_household_things_as_priced_items_are_saved_with_their_sum` ✅
- [x] T55.2 unit — `test_household_items_change_by_edit_or_correction_and_history_keeps_both` ✅
- [x] T55.3 unit — `test_household_things_say_what_they_were` ✅ (no note and no items → 400 when saved, edited or corrected; Internet with neither is saved)
- [x] T55.4 unit — `test_household_things_sent_twice_are_saved_once` ✅ (the same id with other items → 409)
- [x] T55.5 web integration — sends the items in order, with no amount or note ✅
- [x] T55.6 web integration — the entry page shows the items; Edit starts from them and sends the changes ✅
- [ ] T55.7 web integration — the running sum of the items _(not selected: the same shared piece as groceries, tested there)_

### B56 — No items on a bill the home owes, nor items and an amount

- [x] T56.1 integration — `POST /entries/bills` ✅ → 422 for items with `bill_id`, with an amount or with a note; for two of the three bills; for a new bill of class rent (extends the endpoint's 422 test)
- [x] T56.2 unit — `test_a_payment_of_an_owed_bill_cant_be_changed_to_items` ✅ (edit and correction → 400)

### B57 — + Another bill

- [x] T57.1 unit — `test_a_one_off_bill_shows_by_its_own_name` ✅ ("Door lock repair"; with items only, their names; with Household renamed; Internet with a note stays "Internet")
- [x] T57.2 unit — `test_a_one_off_bill_not_paid_yet_shows_by_its_name` ✅ (on To pay, its own page and money given for it)
- [x] T57.3 integration — `GET /bill-categories` ✅ says which are `household` and `landlord_rent` (extends the list test)
- [x] T57.4 web integration — + Another bill asks for its name and sends it under Household; a member isn't offered Save it to our bills ✅
- [x] T57.5 web unit — Needs you, Your entries and the entry's title use its own name ✅
- [x] T57.6 web unit and integration — Give money's list and the bill's page use its own name _(added while building, the web half of T57.2)_ ✅

### B58 — Save it to our bills in the same save

- [x] T58.1 unit — `test_a_new_bill_is_saved_with_its_payment` ✅ (Prepaid, Postpaid, Other; the bill has its history row)
- [x] T58.2 unit — `test_a_refused_payment_saves_no_new_bill` ✅
- [x] T58.3 unit — `test_a_payment_with_a_new_bill_sent_twice_saves_both_once` ✅ (the same id with another name → 409)
- [x] T58.4 unit — `test_a_new_bill_is_added_not_paid_yet` ✅ (sent twice, saved once)
- [x] T58.5 integration — `POST /bills` ✅ with neither or both → 422 (extends the endpoint's 422 test)
- [x] T58.6 web integration — Not paid yet with Save it sends `new_bill` in the one request ✅
- [x] T58.7 web acceptance — once a bill is saved to our bills, Expenses says so and the form offers it _(added while building, from the agreed mockup)_ ✅

### B59 — A name already in our bills

- [x] T59.1 unit — `test_a_new_bill_named_like_one_of_ours_is_refused` ✅ (any letter case, paid or not → 409, nothing saved; a removed bill's name is free)
- [x] T59.2 integration — `test_a_member_or_fund_keeper_cant_save_a_new_bill` ✅ (403, nothing saved)
- [x] T59.3 web integration — the 409 shows on the form, what was typed stays, and the next try sends the same id ✅

### B60 — To pay

- [x] T60.1 web integration — this month's lines, "From September", the total and free to spend; no class cards and no Already paid ✅
- [x] T60.2 web integration — Mark paid opens the form with that bill and what is left of it ✅
- [x] T60.3 web integration — Mark paid on an Estimated line asks the actual amount, adds the bill, then pays it ✅
- [x] T60.4 web integration — a home fund keeper has Mark paid on entered bills, not on Estimated ones (the API refuses them a new bill, 403) ✅
- [x] T60.5 web integration — a bill's name links to its page ✅
- [x] T60.6 web integration — the entry page of a payment links to its bill ✅
- [x] T60.7 web integration — a refused payment of an Estimated line is sent again without adding its bill twice (added while building) ✅
- [x] T60.8 web unit — groceries paid from the home fund have the bills to pay on screen read again (added while building) ✅
- [x] T60.9 web acceptance — Home's Add expense opens this month, whatever month Expenses was last on (added while building) ✅

### B61 — The rest comes from the pocket

- [x] T61.1 unit — each member's `given_for_bills` (extends `test_a_months_entries_say_what_each_member_can_spend`) ✅
- [x] T61.2 web integration — a bill offers the pocket, the home fund and money given for bills, never the grocery fund; another payer starts again at the pocket ✅
- [x] T61.3 web integration — a fund shows "Up to ৳1,500. Leave empty to use all you can." and "Anything above it comes from your pocket."; the part is sent only when typed ✅
- [ ] T61.4 unit — the split itself _(not selected: tested in B21 and B24)_
- [x] T61.5 web integration — Pay › on money given for a bill opens Add expense on that bill (added while building) ✅
- [x] T61.6 web acceptance — I paid asks only for what it shows (added while building) ✅
- [x] T61.7 web acceptance — once Expenses is left, a bill confirmed on Home no longer has the bills to pay read (added while building) ✅
- [x] T61.8 web integration — opened from money given for a bill, Paid from starts there while some is left (after review; Pay › on Home) ✅

### Choices (approved at the sketch and Gate 2)

- The backend sends the name a bill shows by, so the web and the Flutter app don't each repeat the rule.
- What it was (`note`) is required only for Household; it is optional for every other bill (changes B19).
- `spendable_by` gains `given_for_bills`.
- Mark paid on an Estimated line stays two requests (the bill, then its payment), so it counts for its own month.
- The fund's part starts empty: the web can't work out the smaller of the cash and the amount; the backend does.
- Paid to stays on the bill form, not on household things.
- Home's Add expense opens Expenses with the popup open. Until group 11, Funds is a link beside the tabs, and Record payment and I paid stay for payments in.
- `GET /bills` goes, and `by_class` and `already_paid` leave `GET /bills/to-pay`: no page reads them. `confirmed_groceries` keeps its name.
- A bill's page opens from its name on To pay, and from "See the bill ›" on its payment's entry page.

### Tests that change (approved at Gate 2)

Backend (`backend/tests/ledger/`):

- The 9 tests that pin `month_total` and the 3 more that pin the month's `total`: read `spent`.
- `test_a_months_bills_show_what_is_paid_waiting_and_left`: reads each bill's page.
- `test_the_months_bills_total_is_owed_bills_and_confirmed_bills_paid_on_the_spot` and `test_confirmed_returns_lower_the_months_bills_total`: deleted, T53.1 replaces them.
- `test_a_months_bills_answer_200_and_a_month_not_offered_400`: reads `GET /bills/to-pay`, which had no test of a month not offered.
- `test_a_bill_added_unpaid_is_marked_paid_from_the_home_fund`, `test_money_given_for_a_bill_pays_it_with_the_pocket_for_the_rest`, `test_a_return_with_an_exchange_lowers_the_entry_and_the_pocket_part` and `test_only_the_owner_and_managers_see_the_landlords_phone_on_bills`: read To pay, the bill's page or `spent`.
- `test_bills_to_pay_lists_the_months_bill_payments_with_who_paid`: deleted, T52.1 replaces it. `test_bills_to_pay_totals_each_class_and_all_of_them`, `test_a_waiting_correction_of_a_bill_paid_counts_nowhere` and `test_bills_to_pay_answers_200_with_its_parts_and_never_another_homes_bills`: lose the parts that go.
- The "no note" cases of `test_a_bill_paid_naming_both_or_neither_or_not_saying_what_is_422` and `test_a_correction_follows_the_rules_its_entry_was_saved_with`: move to T55.3.

Web (`web/tests/`):

- `groceries-page` (5) and `bills-tab` (2): become `expenses-page-test`; the owed bill's link becomes T60.5.
- `bills-to-pay-page` (5): 4 move to `to-pay-tab-test`; the class totals test is deleted.
- `add-bill` (4), `mark-paid-dialog` (3) and `pay-bill-page` (8): become `bill-form-test`; the three "shows the refusal" become one.
- `member-view`: loses its Bills tab part. `expenses-tabs`, `app-shell` and `money-given-card`: the new tabs, menu and links.
- `add-groceries`: the 4 that pin a "+ pocket" choice, or `with_pocket: false` for a fund. `entry-page`: 3 use the new form's fields.
- `i-paid-page` (6): 1 loses two purposes; the 2 for groceries and bills are deleted, as that form is on Expenses.
- `quick-actions` (4): the 3 popup tests are deleted, T54.4 and T54.5 replace them; 1 links to To pay.
- Acceptance `expenses`, `groceries`, `funds`, `home`, `pay-a-bill` and `bills-to-pay`, both end-to-end tests that add expenses, and `screens.mjs`: the same journeys through the popup.
- `services/entries` unit tests: `spent` in place of `month_total`.
- Changed while building, for the same rules: a 5th `add-groceries` test pinned a "+ pocket" choice; the `utils/entries` unit test of `paidFromValue` went with the function, which only the old bill form used.
- Changed after review (25 Dec): `money-given-card` and `you-hold-card` pin the links with the money they start from, and the `pay-a-bill` and `funds` journeys no longer choose it; the source filter reads Money given; the contact page's documents test finds the file by its name, as either upload can finish first.

## Group 11 — Funds in one place

Backend acceptance: `backend/tests/ledger/test_api.py::test_money_given_for_a_one_off_bill_pays_its_real_price_with_pocket_for_the_rest` (Rabbi, the owner, gives Maruf ৳800 of the home fund for "Plumber"; Maruf confirms it and reports the plumber's ৳1,000 from the money given and his pocket; Rabbi confirms → ৳200 from Maruf's pocket, none of the money given left, and To pay never lists Plumber)
Web acceptance: `web/tests/acceptance/move-money-test.ts` › the owner gives money for a plumber, and the member confirms it and reports the real price

### B62 — Each fund's cash and everyone who has some of it

- [x] T62.1 unit — `test_a_fund_says_what_it_refunded_in_the_month` ✅ (confirmed refunds only)
- [x] T62.2 unit — `test_spent_from_a_fund_counts_money_given_and_less_returns` ✅ (the fund's part of groceries and bills, from cash held and money given, less confirmed returns)
- [x] T62.3 unit — `test_money_with_members_says_what_it_was_last_given_for` ✅ (a bill, then words)
- [ ] T62.4 unit — the queries don't grow with the members _(not selected: an existing test covers it)_
- [x] T62.5 web integration — a card per fund: total, In, Spent, Refunded (home fund only), its holders, and members with what their money is for ✅
- [x] T62.6 web integration — a holder's handover that waits, and Running low ✅
- [x] T62.7 web acceptance — opening Funds reads only the funds and the money that moved ✅
- [x] T62.8 web integration — money given to me shows on Funds with Home's card, for every role _(added while building: agreed in the sketch, but no case covered it)_ ✅

### B63 — One list of the money that moved

- [x] T63.1 unit — `test_a_fund_lists_payments_in_waiting_whatever_their_month` ✅ (corrections too; nobody's cash is locked by them)
- [x] T63.2 web integration — each kind's What, Fund, From, To, Amount and Status; no expenses or returns ✅
- [x] T63.3 web integration — a waiting one of another month is listed; this month's are listed once ✅
- [x] T63.4 web integration — my turn is at the top with Confirm and Not received; my own has Withdraw ✅
- [x] T63.5 web integration — the fund tabs and the person filter work together ✅
- [x] T63.6 web integration — "added by Rabbi" when someone else recorded it ✅
- [x] T63.7 web integration — the entry page names money given, handed over, handed back and refunded, with ‹ Funds ✅
- [x] T63.8 web unit — service: a give or handover joins the moves on screen with no read ✅
- [x] T63.9 web acceptance — from Expenses to Funds and back, each page shows its own list ✅

### B64 — One + Move money form

- [x] T64.1 web integration — the choices for the owner, each kind of keeper, and a member with and without money given ✅
- [x] T64.2 web acceptance — Home's Move money opens it on this month; closing it clears the address ✅
- [x] T64.3 web acceptance — the members, and a home fund holder's bills, are read only when it opens ✅
- [x] T64.4 web acceptance — a choice in the address that I can't make opens Put money in ✅
- [x] T64.5 web acceptance — once saved, Funds says whose turn it is, or that it is in my cash ✅
- [x] T64.6 web integration — each form shows a refusal, keeps what was typed and sends the same id again ✅

### B65 — Put money in

- [x] T65.1 web integration — the fund comes first; only the home fund asks what it is for; the right fields are sent ✅
- [x] T65.2 web integration — Whose money is it? is asked of the owner, managers and fund keepers only ✅
- [x] T65.3 web integration — who confirms, for each giver and receiver ✅
- [x] T65.4 web integration — cash asks for no transaction ID and sends none ✅

### B66 — A payment in the member's own words

- [x] T66.1 unit — `test_a_general_payment_keeps_its_own_words` ✅ (the same id with other words → 409)
- [x] T66.2 unit — `test_a_payments_words_change_by_edit_or_correction_and_history_keeps_both` ✅
- [x] T66.3 integration — words with rent, or for the grocery fund → 422 (extends `test_bad_money_put_in_answers_422_and_saves_nothing`) ✅
- [x] T66.4 web integration — Something else asks for the words and sends them ✅
- [x] T66.5 web unit — the words replace "General payment" everywhere ✅
- [x] T66.6 web integration — Edit and a correction start from the words ✅

### B67 — Money given for a bill, another bill or something else

- [x] T67.1 unit — `test_money_given_from_the_home_fund_says_what_it_is_for` ✅ (no bill is added to To pay; naming nothing → 400 is a case of `test_a_give_that_cannot_pay_a_bill_is_refused`)
- [x] T67.2 unit — `test_grocery_money_names_nothing` ✅ (a bill, words or a new bill → 400)
- [x] T67.3 unit — `test_the_same_give_id_with_other_words_is_refused` ✅ (409)
- [x] T67.4 integration — two of a bill, words and a new bill → 422 (extends `test_a_bad_give_answers_422_and_saves_nothing`) ✅
- [ ] T67.5 integration — another home's bill → 404 _(not selected: already tested)_
- [x] T67.6 web integration — groceries for grocery fund holders; a bill or something else for home fund holders ✅
- [x] T67.7 web integration — a bill starts at what is left of it; another bill and something else send their words ✅
- [x] T67.8 web integration — To pay's Give money to a member opens it on that bill ✅

### B68 — The real price, with the pocket for the rest

- [ ] T68.1 unit — the split itself _(not selected: tested in B24; the acceptance test covers the one-off bill)_
- [x] T68.2 web integration — Home's Pay › carries the words ✅
- [x] T68.3 web integration — Add expense chooses our bill of that name, or fills in + Another bill ✅

### B69 — Save it to our bills while giving

- [x] T69.1 unit — `test_a_new_bill_is_saved_with_the_money_given_for_it` ✅ (sent twice, saved once)
- [x] T69.2 unit — `test_a_refused_give_saves_no_new_bill` ✅ (more than is held; a name already in our bills → 409)
- [x] T69.3 integration — a fund keeper → 403 (extends `test_a_member_or_fund_keeper_cant_save_a_new_bill`) ✅
- [x] T69.4 web integration — Save it to our bills is offered to the owner and managers; a 409 shows on the form ✅
- [x] T69.5 web unit — service: a bill saved with a give has our bills read again ✅

### B70 — Hand over cash and hand back

- [x] T70.1 web integration — cash goes to another holder, with a photo if wanted ✅
- [x] T70.2 web integration — money given goes back to a holder of its fund; Which fund? is hidden with one choice ✅
- [x] T70.3 web integration — the owner moves cash into the other fund; a keeper isn't offered it ✅

### B71 — A refund isn't an expense

- [x] T71.1 unit — `test_a_refund_is_not_in_what_was_spent` ✅ (the month's spent, the fund's spent, the cost per meal) _(passed on its first run, as built in group 8: counting refunds in the month's or the fund's spent made it fail)_
- [x] T71.2 web integration — a refund offers everyone but me, says it isn't an expense, and is sent ✅

### B72 — The old pages are gone

- [x] T72.1 web integration — the sidebar has Expenses and Funds; Bill types and Fund keepers are under Home settings, and are those pages' titles ✅
- [x] T72.2 web integration — Quick actions are the same three for every role ✅
- [x] T72.3 web integration — Home's fund cards open the right form on the right fund ✅
- [ ] T72.4 web integration — no link leads to an old page _(not selected: Ember fails to render a link to a missing page, so the tests above show it)_

### B73 — The wrong form

- [x] T73.1 web integration — each form links to the other, already open ✅

### Choices (approved at the sketch and Gate 2)

- A fund's `spent_total` counts its part of groceries and bills paid from cash held and from money given, less confirmed returns; it left out money given and returns before. The `spent` list stays held cash only.
- A fund's `waiting` also lists payments in that wait, of any month, corrections included. They lock nobody's cash.
- `put_in` and `spent` stay in `GET /funds`: Home's "Grocery fund in and out" reads them.
- Money given with `new_bill` keeps the bill's name as its words: only a bill the home owes can be linked to it, so no table changes. The bill is saved last, so a refused give saves none.
- The entry page learns the kinds of money that moves (it said "Grocery entry" for them).
- Pay › passes the words as `name`; Add expense looks for our bill of exactly that name.
- `fund` is in Funds' address too, so Home's cards open the form on the right fund.
- Hand over and hand back are one form.
- Each form's link to the other opens it, not just its page.
- People, bills, bill type and method are drop-downs; the first choice, the fund and the purpose are pills.
- My turn to confirm uses Home's words and buttons, and money given to me uses Home's card.
- No −/+ ৳50 buttons and no explanation boxes; the API refuses more than is held.

### Tests that change (approved at Gate 2)

Backend (`backend/tests/ledger/test_service.py`):

- `test_spent_from_the_fund_lists_spends_of_held_cash_only`: the total becomes ৳720; the list stays.
- `test_a_give_that_cannot_pay_a_bill_is_refused`: "no bill" reads "Say what this money is for."; its grocery fund case moves to T67.2.

Web (`web/tests/`), the pages that go:

- `funds-page` (13): T62.5, T62.6 and T63.2 to T63.6; "a spend of priced items" is already tested on Home.
- `give-money-page` (13): T64.6, T67.6 and T67.7; money with members is T62.5.
- `handover-page` (6): T64.6, T70.1 and T70.3; two deleted (below).
- `hand-back-dialog` (2): T64.6 and T70.2.
- `put-money-in` (3): T65.1 to T65.3.
- `record-payment-page` (8): T63.2, T64.5, T64.6, T65.1 to T65.3 and T71.2.
- `i-paid-page` (4): T63.2, T65.1 and T65.3.
- `payment-form` (4): stay, under the form's new name.

Web, new links, names or steps for the same behaviour:

- Components `app-shell`, `quick-actions`, `expenses-tabs`, `to-pay-tab`, `add-expense-dialog`, `money-given-card`, `you-hold-card`, `home-fund-card`, and the titles on both settings pages.
- Acceptance `funds`, `i-paid`, `record-payment`, `refund`, `one-request`, `choose-home`, and the Funds tab parts of `expenses` (three "lands on the Funds tab" tests become T64.4).
- Unit tests of helpers that no page uses any more go with them.
- Both money end-to-end journeys (`bills-and-payments.spec.ts`, `groceries-and-funds.spec.ts`) and `web/scripts/screens.mjs`.

Deleted with nothing in their place:

- The −/+ ৳50 buttons go.
- "More than I can hand over cannot be sent": the API refuses it, and T64.6 shows the refusal.
- "A member who holds no fund chooses whose money": a plain member now puts in only their own (B65). The API still accepts it, and its tests stay.

## Group 12 — Each page reads only what it shows

_Approved at Gate 2 on 27 Dec 2026._

Backend acceptance: `backend/tests/ledger/test_api.py::test_expenses_and_funds_each_get_only_their_own_money` (in November Rabbi, the owner, put ৳3,000 in the home fund, bought ৳800 of groceries from his pocket and added the cook's ৳2,500, not paid yet; Maruf sends `GET /entries`, which lists only the groceries, with ৳800 spent and 1 bill of ৳2,500 still to pay, then `GET /entries/moves`, which lists only the ৳3,000) ✅
Web acceptance: `web/tests/acceptance/expenses-test.ts` › the bills to pay are read only when To pay opens (Rabbi opens Expenses: one read of the entries and none of the bills to pay, yet Still to pay reads ৳21,000 and the tab To pay · 2; Groceries reads nothing; To pay reads the bills and lists them; opened again, it reads them again) ✅

### B74 — Expenses reads the bills to pay only when To pay opens

- [x] T74.1 unit — `test_a_months_entries_say_what_is_still_to_pay` ✅ (a bill part paid, an Estimated line and an earlier month's bill: `total` and `count` match what `bills_to_pay` answers)
- [x] T74.2 web acceptance — To pay opened directly (`/expenses?tab=to-pay`) reads the entries and the bills to pay, once each ✅
- [ ] T74.3 web integration — the card and the tab's number before To pay is opened _(not selected: the changed T53.4 and the acceptance test cover it)_
- [x] T74.4 web acceptance — with To pay open, picking another month reads that month's bills ✅ _(added while building: the route did this before, untested)_

### B75 — A list sends only what its rows need

- [x] T75.1 integration — `test_a_months_lists_send_only_what_their_rows_need`: each entry of `GET /entries` and of `GET /entries/moves` has exactly the fields of `EntryRowOut`: no history, receipt, returns or decision ✅
- [ ] T75.2 web integration — an entry opened from its row shows its whole page _(not selected: the page always reads its own entry, which `entry-test` covers)_

### B76 — Funds reads its own list

- [x] T76.1 unit — `test_a_months_entries_are_only_groceries_and_bills_paid` (money put in, given, handed over and refunded, and a return, are left out) ✅
- [x] T76.2 unit — `test_a_months_moves_are_only_money_still_at_home` (latest first, rejected ones included; a corrected payment in is listed once, as it is now; no groceries, bills or returns) ✅
- [x] T76.3 integration — `GET /entries/moves` for a month not offered returns 400 ✅
- [x] T76.4 integration — `GET /entries/moves` never lists another home's money ✅ _(passed on its first run: the home filter came with T76.1's query; taking it out made it fail)_
- [ ] T76.5 unit — the queries don't grow with the moves _(not selected: both lists use the helpers `test_reading_a_months_entries_takes_the_same_queries_however_many` covers)_

### B77 — Still to pay follows every change of a bill

- [x] T77.1 web acceptance — with To pay never opened, a bill added not paid yet changes the card and the tab's number; the bills to pay are read once and the entries not again ✅
- [x] T77.2 web unit — service: with Expenses on screen and To pay never opened, a bill paid that is confirmed, rejected or withdrawn has the bills to pay read, once ✅
- [x] T77.3 web unit — service: once a bill is added, a month read before is read again when next opened, so its `to_pay` isn't old ✅

### B78 — Amounts that don't count are struck through

- [x] T78.1 web integration — of a waiting, a confirmed, a rejected and a withdrawn expense, only the last two amounts are struck through ✅

### Choices (approved at Gate 2)

- A saved or decided entry still answers `EntryOut` with what it changed. It has every field of a row, so it joins the list on screen as it is.
- The test helpers answer lists with only a row's fields, so every existing test of a list also shows that its page needs nothing more.
- The struck-through amount is an `<s>` marked `data-test-not-counted`; the status tag beside it says why, for those who can't see the line.
- Funds' list isn't struck through: it has no total its amounts should add up to.
- `spent`, `to_pay` and `spendable_by` are left out of `GET /entries/moves`: Funds' cards read `GET /funds`.

### Tests that change (approved at Gate 2)

Backend (`backend/tests/ledger/test_service.py`, but for the last):

- `test_a_months_entries_are_listed_latest_first_with_the_confirmed_total`: loses its `months` line, as the field goes. `test_entries_of_a_month_the_page_doesnt_offer_answer_400` still covers which months are offered.
- `test_a_one_off_bill_not_paid_yet_shows_by_its_name`: reads the money given from `month_moves`.
- `test_entry_lists_carry_no_receipt_link` (now `test_the_entries_waiting_for_me_carry_no_receipt_link`) and `test_decisions_answer_the_entry_with_its_history`: check only the entries waiting for me and the answer; a row has no such fields (T75.1).
- In `test_api.py`, `test_a_bill_paid_is_listed_with_its_category_bill_and_paid_to` (now `…_with_its_category_and_bill_and_its_page_says_paid_to`): reads Paid to from the entry's own answer, as no row shows it. _(Found while building; the user agreed, 27 Dec 2026.)_

Web (`web/tests/`):

- Acceptance `expenses`: "the members, bills and contacts are read only when the form opens" and "Expenses opened directly asks only for what it shows" no longer expect `GET bills/to-pay` when Expenses opens; the first expects it each time the form opens, as the bills aren't on screen. "The tab and month are in the address, and changing tab reads nothing" (T52.4) is about All, Groceries and Bills and household; To pay is in the acceptance test above.
- Acceptance `funds`: "opening Funds reads only the funds and the month's entries" (T62.7) expects `GET entries/moves`; "from Expenses to Funds and back" (T63.9) answers each page from its own endpoint.
- `expenses-page`: the Still to pay card (T53.4) reads `to_pay` from the entries' answer; "All lists … and no other money" (T52.1) loses the other money, which the API no longer sends (T76.1).
- `funds-page` and the `services/entries` unit tests where money put in, given, handed over or refunded joins the month on screen (T63.8): the same checks on `moves`.
- `services/entries`: "a confirmed bill's save sets what the month spent …" also expects the bills to pay read once, as Still to pay is on screen (B77). _(Found while building; the user agreed, 27 Dec 2026.)_
- `to-pay-tab`: answers `GET /bills/to-pay` instead of setting the service, as the tab reads it when it opens.
- Helpers: a `movesApi` beside `entriesApi`, used by the acceptance tests that show Funds (`funds`, `move-money`, `put-money-in`, `refund`, `one-request`).

No behaviour loses its test. Any other test found to need a change while building is brought to the user first.

## Group 13 — The cards follow the filters

_Approved at Gate 2 on 28 Dec 2026._

Backend acceptance: `backend/tests/ledger/test_api.py::test_each_expense_says_how_much_of_it_counts` (in November Rabbi, the owner, bought ৳800 of groceries, of which ৳300 came back in a confirmed return, and Maruf's ৳450 wait; `GET /entries` says ৳500 of the first counts and none of the second, and ৳500 was spent) ✅
Web acceptance: `web/tests/acceptance/expenses-test.ts` › the first three cards follow the filters (December has Maruf's ৳450 of groceries and ৳360 of bulbs, and Hijam's ৳620 of groceries, all confirmed; Rabbi chooses Maruf: Spent this month ৳810, Groceries ৳450, Bills and household ৳360, Still to pay as it was; the same on the Groceries tab; nothing is read; back on Everyone, the month's own totals) ✅

### B79 — Each expense says how much of it counts

- [x] T79.1 unit — `test_only_a_confirmed_expense_counts_less_its_confirmed_returns` (confirmed, confirmed with a confirmed and a waiting return, waiting, rejected, withdrawn: together they come to `spent`) ✅
- [ ] T79.2 unit — money that moved has no `counted` _(not selected: Funds shows no such total)_

### B80 — The first three cards follow the filters

- [ ] T80.1 web unit — amounts are added exactly, paisa included _(not selected: `linesSum` does it, and has its test)_
- [x] T80.2 web integration — an expense with a confirmed return adds only what still counts of it ✅
- [x] T80.3 web integration — on To pay, whose filters are hidden, the cards show the whole month though a filter was on ✅
- [ ] T80.4 web integration — each filter on its own _(not selected: the cards add up the rows the filters keep, and which rows those are is tested in group 10)_
- [x] T80.5 web unit — service: once a return is recorded confirmed, or confirmed, the month on screen is read again and says what it spent now ✅ _(a bug since group 6, found while building; the user asked for the fix, 28 Dec 2026)_

### B81 — Amounts that aren't counted say so

- [x] T81.1 web integration — with Waiting, Rejected or Withdrawn chosen, the cards add up those amounts and their notes say they aren't counted (one test, looped) ✅

### Choices (approved at Gate 2)

- `counted` is worked out by the server, so the web never decides what counts; it only adds.
- With no filter the cards read the server's `spent`, so every earlier test of them stays as it is.
- A filter left on still applies when the tab changes from To pay back to another, as now.

### Tests that change (approved at Gate 2)

- Backend `test_a_months_lists_send_only_what_their_rows_need` (T75.1): `ROW_FIELDS` gains `counted`.
- Web helpers: `entry()` gains `counted` (0, as its ৳450 wait) and the row fields name it. No web test changes.

## Group 14 — A long month comes in pages

_Approved at Gate 2 (28 Dec 2026)._

Backend acceptance: `backend/tests/ledger/test_api.py::test_a_long_month_comes_in_pages_and_its_cards_apart` (November has 31 confirmed expenses of ৳100, 1 of them Maruf's and the oldest; Rabbi reads 30 and a cursor, then the last with none; filtered by Maruf, that one alone on the first page; the summary says ৳3,100, and ৳100 for Maruf) ✅
Web acceptance: `web/tests/acceptance/expenses-test.ts` › a long month comes in pages, and its cards from the server (Rabbi opens Expenses: the rows and the cards are asked for, once each; Show more asks only for the rows after the cursor and goes; Maruf chosen asks for his rows and his cards; Groceries asks only for rows) ✅

### B82 — Pages

- [x] T82.1 unit — `test_an_expense_added_meanwhile_neither_repeats_nor_skips_a_row` (rows of one day, made at different times; one is added on top between two pages) ✅
- [x] T82.2 unit — `test_rows_made_at_the_same_moment_are_split_between_pages` (the id decides) ✅
- [x] T82.3 integration — a cursor that isn't ours answers 400 ✅
- [x] T82.4 unit — `test_a_page_takes_the_same_queries_however_many_entries_follow_it` ✅
- [ ] T82.5 unit — the index is used _(not selected: Postgres chooses, and with few rows it doesn't; checked by hand with EXPLAIN in group 16)_

### B83 — Filters on the server

- [x] T83.1 unit — `test_each_filter_keeps_only_its_expenses` (parameterised: member, each source, status; pocket is all pocket, a part from a fund is the fund's, as the rows say) and `test_a_tab_keeps_only_its_kind` ✅
- [x] T83.2 unit — `test_filters_and_the_cursor_work_together` ✅
- [x] T83.3 integration — another home's member keeps nothing, in the list and in the summary ✅
- [x] T83.4 integration — `test_expenses_are_asked_for_by_type_paid_from_and_status` (the address's choices reach the list; a type or status the list doesn't have answers 422) ✅ _(added while building: nothing else sent these over HTTP)_

### B84 — The cards' own answer

- [x] T84.1 unit — `test_a_summary_counts_what_its_filters_keep` (parameterised: none, member, source, two together; a confirmed return lowers its entry's) ✅
- [x] T84.2 unit — `test_a_summary_of_a_status_that_doesnt_count_adds_the_amounts` (waiting, rejected, withdrawn) ✅
- [x] T84.3 unit — `test_a_summary_names_everyone_who_paid_whatever_the_filters` (A to Z; not someone whose only expense was deleted) ✅
- [ ] T84.4 integration — a month not offered answers 400 _(not selected: the same check as the list's, which has its test)_

### B85 — What each member can spend

- [x] T85.1 web acceptance — opening Expenses doesn't ask for it; + Add expense does, each time it opens ✅
- [ ] T85.2 unit — the amounts _(not selected: the tests that change below keep them)_

### B86 — Show more

- [x] T86.1 web integration — it can't be pressed while it reads, adds the rows under those on screen, and goes on the last page ✅
- [x] T86.2 web integration — when it can't read them, it says so, keeps the rows and can be pressed again ✅

### B87 — Tabs and filters ask the server

- [x] T87.1 web unit — service: two filters chosen quickly, whose answers come in the other order, show the last one's rows and cards ✅
- [x] T87.2 web acceptance — To pay opened directly asks for its bills and the cards, not for the expenses ✅
- [x] T87.3 web unit — service: rows of the next page that come once another filter is on are left out ✅ _(added while building: the same rule for Show more)_
- [x] T87.4 web integration — a filter that can't be read says so, and goes back to what is on screen ✅ _(added while building)_
- [x] T87.5 web acceptance — that message goes once another tab's rows are on screen ✅ _(added while building)_
- [x] T87.6 web integration — the payer chosen is still named in a month they paid nothing in ✅ _(added in group 17, asked for by the user)_

### B88 — After a save or a decision

- [x] T88.1 web unit — service: a saved expense the filters keep joins at its place with no read; one they don't keep, or older than the last row on screen with more to come, doesn't join ✅
- [x] T88.2 web unit — service: with a filter on, the cards are read again after it, once; with none, the answer's total shows ✅
- [x] T88.3 web integration — with Waiting chosen, a row confirmed leaves the list ✅

### Choices (approved at Gate 2)

- 30 rows is a constant of the server's; the web can't choose it.
- The list keeps the filters as a last check on the rows on screen, so a decided row leaves at once. The server decides what is read.
- The entry's page and the way back keep the pages already loaded, as the month is kept today.
- Next to the cards' answer, `spent` stays in a save's answer, so a save with no filter on still makes one request.

### Tests that change (approved at Gate 2)

Backend (same checks, read from the answer that has them now: `month_summary` for `spent` and `to_pay`, `spendable_by` for spendable money):

- `test_service.py`: `test_a_months_entries_are_listed_latest_first_with_the_confirmed_total`, `test_a_deleted_entry_leaves_the_months_list_and_total`, `test_a_months_entries_say_what_each_member_can_spend` (now `test_each_member_can_spend_the_cash_they_hold_and_were_given`), `test_a_change_answers_the_funds_as_a_fresh_read_does`, `test_groceries_from_the_pocket_answer_no_funds`, `test_a_months_spent_is_confirmed_groceries_and_bills_less_returns`, `test_a_bill_counts_in_the_month_it_was_paid`, `test_a_refund_is_not_in_what_was_spent`, `test_a_months_entries_say_what_is_still_to_pay` (now `test_a_months_summary_says_what_is_still_to_pay`).
- `test_api.py`: `test_a_member_reads_everyones_entries_of_the_month`, `test_giving_money_answers_the_funds_as_they_are_now`, `test_cash_held_in_another_home_is_never_in_this_homes_spendable`, `test_a_return_with_an_exchange_lowers_the_entry_and_the_pocket_part`, `test_a_members_correction_counts_only_once_confirmed`, `test_a_bill_not_in_our_bills_is_paid_and_saved_to_them_in_one_request`, `test_expenses_and_funds_each_get_only_their_own_money`, `test_a_months_lists_send_only_what_their_rows_need` (`ROW_FIELDS` loses `counted`; the answers' fields change).
- Deleted, as `counted` goes: `test_each_expense_says_how_much_of_it_counts` and `test_only_a_confirmed_expense_counts_less_its_confirmed_returns` (T79.1). T84.1 and T84.2 check the same rule.

Web:

- Helpers: `entriesMonth()` loses the cards' and spendable money's fields and gains `next_cursor`; new `summaryApi` and `spendableApi`; `entry()` loses `counted`; saves' answers lose `spendable_by`. Every test that gives those amounts gives them there, with the same checks.
- `expenses` acceptance: the tests that list the requests of opening Expenses, changing tab, month or filter, or opening the form expect the new ones. "Changing tab reads nothing" (T52.4) becomes "changing tab reads only its rows"; group 13's "the first three cards follow the filters" checks the cards the server answers.
- `expenses-page`: the cards' tests, T80.3 and T81.1 answer the cards from the summary. T80.2 is deleted: T84.1 checks returns.
- `bills-to-pay` acceptance, "the owner adds the cook’s bill, not paid yet, and marks it paid" (approved while building, 28 Dec 2026): the server lists the payment once it is paid, as All now reads it there after To pay. Its checks stay.
- `services/entries`: where a test reads `month.spent` or `month.spendable_by`, it reads the summary; T80.5 expects the list and the cards read again.

No behaviour loses its test. Any other test found to need a change while building is brought to the user first.

## Group 15 — Add expense reads and sends only what it needs

_Approved at Gate 2 (28 Dec 2026)._

Backend acceptance: `backend/tests/ledger/test_api.py::test_a_saved_bill_answers_what_is_still_to_pay_and_no_funds` (Cook's ৳2,500 is owed and Rabbi holds ৳3,000 of the home fund; who can pay names every current member, Rabbi with ৳3,000; he pays ৳1,000 of Cook from it: the answer says ৳1,000 spent on bills, ৳1,500 and 1 bill still to pay, and has no funds) ✅
Web acceptance: `web/tests/acceptance/add-expense-test.ts` › Add expense asks only for what the choice needs, and a save makes one request (Rabbi opens Expenses, then + Add expense: only who can pay is asked for; A bill asks for our bills, the contacts and the bills to pay; he pays Cook: one request, and the cards, the list and To pay's number are right; opened again on A bill, only the bills to pay are asked for, as he paid one) ✅

### B89 — One request to open the form

- [x] T89.1 unit — `test_each_member_can_spend_the_cash_they_hold_and_were_given` (changed: everyone is listed by name, A to Z, Babu with nothing) ✅
- [x] T89.2 unit — `test_someone_who_left_isnt_listed_among_who_can_pay` ✅
- [x] T89.3 integration — another home's cash and members are never in it (changed: `test_cash_held_in_another_home_is_never_in_this_homes_spendable`) ✅
- [ ] T89.4 web integration — Who paid? lists them, me first _(not selected: the form's own tests check it, and the acceptance test the request)_

### B90 — Each choice reads its own

- [x] T90.1 web acceptance — opening Expenses asks for none of the form's data; the form asks for who can pay; Household things for our bills only; A bill then for the contacts and the bills to pay; Something else for nothing more (replaces T54.5 and T85.1) ✅
- [x] T90.2 web integration — when A bill can't be read it says so, with Try again, and Groceries can still be used ✅

### B91 — Kept for a minute

- [x] T91.1 web unit — service: who can pay is read again after a save or a decision that moves a fund's cash, and not after one from the pocket (parameterised: groceries from the pocket, from a fund, a bill from the home fund, a confirm) ✅
- [x] T91.2 web unit — service: who can pay is read again once a member is added, renamed, deactivated, reactivated or back, as their leaving is undone (parameterised) ✅
- [x] T91.3 web acceptance — closed and opened again on the same choice, the form asks for nothing ✅
- [ ] T91.4 web — after a minute it opens at once and reads again behind it _(not selected: every cached read does, and `cache-test.ts` checks it)_
- [x] T91.5 web unit — service: the bills to pay are read again once one of our bills or a contact is renamed _(added while building: they were never kept before, so a new name always showed at once)_ ✅

### B92 — Bills to pay just read

- [x] T92.1 web acceptance — with To pay open on this month, named in the address, A bill doesn't ask for the bills to pay ✅

### B93 — A save makes one request

- [x] T93.1 unit — `test_a_bill_paid_answers_what_is_still_to_pay_as_a_fresh_read_does` (parameterised: toward an owed bill, on the spot, which takes away its Estimated line, edited, confirmed, rejected, withdrawn, corrected, sent twice) ✅
- [x] T93.2 unit — `test_a_saved_expense_answers_no_funds` (parameterised: groceries from the pocket and from a fund, a bill from the home fund, each sent twice) ✅
- [ ] T93.3 unit — groceries answer nothing about the bills to pay _(not selected: checked with T93.2)_
- [x] T93.4 web unit — service: after a bill paid is saved, confirmed, rejected or withdrawn, the card says what the answer does, with only that request (parameterised; with To pay opened before, and never opened) ✅
- [x] T93.5 web unit — service: a bill paid dated in another month has the cards on screen read again, once ✅
- [x] T93.6 web acceptance — an Estimated line marked paid from To pay sends the bill and its payment, then reads the list only ✅
- [x] T93.7 web acceptance — a bill added with To pay open shows there, with one read of the bills to pay _(added while building: the read moved from the save to the page)_ ✅

### B94 — Refused, as something changed meanwhile

- [x] T94.1 web integration — someone else paid the bill: the refusal shows, the amount and receipt stay, and the bill is no longer in Which bill? ✅
- [x] T94.2 web integration — someone else spent the fund: the refusal shows, what was typed stays, and Paid from says what is left (parameterised while building: some left, or none, when it goes back to the pocket) ✅
- [x] T94.3 web integration — an Estimated line whose payment is refused stays chosen, as the bill it became, and isn't added twice _(added while building: reading the bills again gives it a bill of its own)_ ✅

### B95 — Something else

- [x] T95.1 web integration — its fields: What was it?, Amount, Date, Who paid?, Paid from (extends "each choice of What was it for? shows only its own fields") ✅
- [x] T95.2 web integration — a member's "Locksmith" is sent under Household with its name, and saving it to our bills isn't offered ✅
- [x] T95.3 web integration — the owner saves "Eid party" to our bills in the same save, its type starting at Other ✅
- [ ] T95.4 unit — it shows by its own name, is refused with no name, and a name already in our bills is refused _(not selected: sent as + Another bill, which T55, T57.1 and T59 test)_

### Choices (approved at Gate 2)

- A saved expense keeps its answer and loses only the funds, instead of the row-only answer first written in the spec. Tried both on a copy: 13.9 KB becomes about 1.3 KB with 2 backend tests changed, or about 0.7 KB with 29 changed and a second kind of answer to keep.
- `member_id` becomes `id` in who can pay, as in every other list of people: the web's cache keeps records by `id`.
- Move money offers the same bills to pay, so it takes them from the cache for a minute too.
- After a refusal, the form's choices are read again without rebuilding the form, so nothing typed is lost.
- `BillForm` serves Something else: it starts on + Another bill's name, and hides Which bill?, Is it paid? and Paid to.

### Tests that change (approved at Gate 2)

Backend:

- `test_api.py`: `test_a_bill_paid_from_the_home_fund_answers_201_with_its_bill_and_fund` (now `…_with_its_bill`) reads Hijam's ৳5,620 from the funds instead of the answer. `test_giving_money_answers_the_funds_as_they_are_now` and `test_cash_held_in_another_home_is_never_in_this_homes_spendable` expect `id`, `name` and every current member.
- `test_service.py`: `test_each_member_can_spend_the_cash_they_hold_and_were_given`, as T89.1. `test_a_change_answers_the_funds_as_a_fresh_read_does` loses its "buy from the fund" case, and `test_groceries_from_the_pocket_answer_no_funds` goes: T93.2 checks both.

Web:

- Helpers: `spends()` has `id` and `name`; saves' answers gain `to_pay`; a new home's `GET /entries/spendable` answers its owner with nothing to spend, not an empty list.
- `expenses` acceptance: "the members, bills and contacts are read only when the form opens" is replaced by T90.1 and T91.3.
- `add-expense-dialog`: who can pay comes from `spendableApi`, no longer `membersApi`; the first test gains Something else (T95.1).
- `services/entries`: "a confirmed bill's save sets what the month spent from the answer…" no longer expects `GET bills/to-pay`. The two "a decision on a bill paid…" tests become T93.4. "groceries from the home fund have the bills to pay on screen read again…" (T60.8) goes: To pay reads them each time it opens, which its own test checks.

Any other test found to need a change while building is brought to the user first.

## Group 16 — Paid to on every expense, and a quicker To pay

_Approved at Gate 2 (28 Dec 2026). B96 to B98 are web only and built first._

Backend acceptance: `backend/tests/ledger/test_api.py::test_groceries_paid_to_someone_new_put_them_in_contacts` (Rabbi saves groceries paid to a new "Karim Store" with a phone: the entry names them, they are on Contacts as Other, and the same save sent again adds no one)
Web acceptance: `web/tests/acceptance/add-expense-test.ts` › an expense is paid to someone new (Rabbi adds groceries paid to + Someone new: one save, the entry's page names Karim Store, and the form then offers them)

### B96 — Give money for an Estimated line

- [x] T96.1 web integration — a home fund holder is offered it on this month's Estimated line, not on an earlier month's; a member isn't ✅
- [x] T96.2 web integration — the form starts on that bill at its estimate, with the hint, and sends its name as `note` ✅
- [ ] T96.3 web — Pay › opens on that bill _(not selected: B68's tests check it)_

### B97 — To pay is kept for a minute

- [x] T97.1 web acceptance — opened again, it asks for nothing ✅
- [x] T97.2 web unit — service: it is read again after our own fund move, groceries from a fund, rent change or fund keeper change (parameterised; the landlord renamed too, added while building) ✅
- [ ] T97.3 web — after a bill is added or paid _(not selected: T91 and T93 check it)_

### B98 — The next expenses load on scrolling

- [x] T98.1 web integration — near the end of the list the next page loads once, and the button goes on the last page ✅
- [x] T98.2 web integration — far from the end, nothing is asked for until it is scrolled to ✅
- [x] T98.3 web integration — after a failed read it says so and waits for a press ✅

### B99 — Every expense can name whom it was paid to

- [x] T99.1 unit — groceries keep the contact, or no one ✅
- [x] T99.2 unit — groceries refuse a contact who left (400) ✅
- [x] T99.3 integration — another home's contact on groceries is 404 ✅
- [x] T99.4 unit — a changed contact on groceries is in their history (parameterised: edit, correction) ✅
- [x] T99.5 unit — the database allows Paid to on groceries and bills only ✅
- [x] T99.6 web integration — each choice has Paid to and sends it ✅
- [x] T99.7 web integration — groceries' page shows whom they were paid to, and Edit starts with them ✅

### B100 — No one named is kept

- [x] T100.1 unit — a bill with a usual contact, sent `null`, names no one; left out, it names the usual one ✅
- [x] T100.2 unit — an edit and a correction take the contact off; left out, they keep it (parameterised) ✅
- [x] T100.3 web integration — No one named on a bill with a usual contact sends `null` ✅

### B101 — Someone new

- [x] T101.1 unit — they are saved as Other, from today, with or without a phone, and in the history ✅
- [x] T101.2 unit — a refused save adds no contact ✅
- [x] T101.3 integration — a member or fund keeper is refused (403) on groceries, a bill paid, an edit and a correction (parameterised) ✅
- [x] T101.4 integration — a contact and someone new together are 422 ✅
- [x] T101.5 web integration — the owner and managers are offered it, with Name and Phone; a member isn't ✅
- [x] T101.6 web integration — a bad phone shows under Phone, and what was typed stays ✅
- [ ] T101.7 web — the contacts are read again _(not selected: in the web acceptance test)_

### B102 — An unpaid bill keeps whom it is owed to

- [x] T102.1 unit — it starts as the usual contact, or the one or no one sent ✅
- [x] T102.2 unit — changing the usual contact later leaves it as it is ✅
- [x] T102.3 unit — its payment gets the bill's contact, or no one if they left ✅
- [x] T102.4 unit — an edit changes it, with history ✅
- [x] T102.5 integration — another home's contact on a new bill is 404 ✅
- [x] T102.6 web integration — Not paid yet asks and sends it ✅
- [x] T102.7 web integration — the bill's page changes it ✅
- [ ] T102.8 — the migration fills old bills _(not selected: checked by hand on a copy of the development database)_

### B103 — A saved bill's usual contact

- [x] T103.1 unit — saved with a payment or an unpaid bill, it keeps the contact, someone new included (parameterised) ✅
- [ ] T103.2 web _(not selected: the server does it; T99.6 checks the request)_

### Choices (approved at Gate 2)

- The form sends the contact it shows, so what is seen is what is saved. It leaves the field out only when no one is shown and it wasn't touched.
- Contacts load as Add expense opens, beside who can pay: every choice needs them.
- Give money for an Estimated line starts at the estimate, which can be changed.
- Two contacts may have the same name, as on Contacts.
- To pay's read, kept or not, says what Still to pay is, so the card and the table agree.

### Tests that change (approved at Gate 2)

- `test_models.py`: `test_the_database_refuses_bill_fields_on_other_kinds` uses money put in for Paid to, not groceries. Tests that make a `Bill` row directly may set its contact.
- `to-pay-tab-test.gts`: Give money to a member opens Move money on that bill (T96.1: Landlord rent has it too).
- `expenses-page-test.gts`: Show more reads the next page (T98.1: by itself); when Show more can't read (T98.3: the first read is by itself).
- `expenses-test.ts`: a long month comes in pages (no press); the bills to pay are read only when To pay opens (T97.1); Add expense asks for who can pay, and each choice for its own (the contacts at opening).
- `add-expense-test.ts`: Add expense asks only for what the choice needs (the same).
- `add-expense-dialog-test.gts`: each choice shows only its own fields (Paid to in each); when A bill can't be read (our bills fail, not the contacts).

## Group 17 — Funds' list comes in pages

_Approved at Gate 2 (29 Dec 2026)._

Backend acceptance: `backend/tests/ledger/test_api.py::test_a_long_month_of_moves_comes_in_pages` (November has 31 moves: Maruf's on the 1st, then 30 of Rabbi's today; Rabbi reads 30 and a cursor, then Maruf's with none; filtered by Maruf, that one alone on the first page) ✅
Web acceptance: `web/tests/acceptance/funds-test.ts` › a long month of moves comes in pages (opening Funds asks for the moves once; scrolling asks only for the rows after the cursor; a fund chosen, then a person, asks for only those rows) ✅

### B104 — Pages

- [x] T104.1 integration — a cursor that isn't ours answers 400 ✅
- [x] T104.2 unit — `people` names everyone who paid or got money that month, A to Z, whatever the filters or the page; not someone who only spent money ✅ _(corrected while building: it said "not someone whose only move was deleted", but only groceries can be deleted)_
- [ ] T104.3 unit — a row added meanwhile, rows made at the same moment, and the number of queries _(not selected: the paging function is shared; T82.1, T82.2 and T82.4 check it)_

### B105 — Filters on the server

- [x] T105.1 unit — each filter keeps only its moves (parameterised: a fund, money moved out of it or into it included; a person who paid; a person who got it; a fund and a person together) ✅
- [x] T105.2 integration — the moves are asked for by fund; an unknown fund answers 422 ✅
- [x] T105.3 integration — another home's member keeps nothing ✅
- [x] T105.4 web unit — service: two filters chosen quickly show the last one's rows, whichever answer comes last ✅
- [x] T105.5 web unit — service: rows of the next page that come once another filter is on are left out ✅
- [x] T105.6 web integration — a filter that can't be read says "Couldn't load the money moves. Try again.", and goes back to what is on screen ✅
- [x] T105.7 web acceptance — the filters stay when the month changes, and reset when Funds closes ✅
- [x] T105.8 web acceptance — after a save, the list is back on All with one read, and the person stays chosen ✅
- [x] T105.9 web unit — service: another month chosen, then at once the first again, shows the first ✅ _(added while building: the last choice wins for months too)_
- [x] T105.10 web integration — the person chosen is still named in a month they have no moves in ✅ _(added after building, asked for by the user)_

### B106 — The next rows, saves and decisions

- [x] T106.1 web unit — service: a saved move joins at its place with no read; one the filters leave out, or older than the last row loaded with more to come, doesn't join ✅
- [x] T106.2 web unit — service: after a save with a filter on or a second page loaded, Funds reads its list when next opened ✅
- [x] T106.3 web unit — service: a confirmed correction reads the first page again, with the filters kept ✅
- [x] T106.4 web integration — an older month's waiting move shows only once the last page is loaded; a later month's shows at the top ✅
- [ ] T106.5 web — loading once near the end, and trying again after a failure _(not selected: T98.1 to T98.3 check the shared Show more)_
- [ ] T106.6 web — a decided move stays at its place _(not selected: `funds-page-test.gts` › what waits for me is at the top with its buttons checks it)_

### Choices (approved at the sketch and Gate 2)

- Money that waits from another month keeps its place by date, so an older month's shows once the list reaches it. What waits for me is at the top of the page as before.
- After a save the list goes back to All, which reads it only if a fund was chosen. The person stays chosen.
- The filters reset when Funds closes, and stay when only the month changes.
- The answer names the month's `people`: the Person list can't be made from rows not loaded yet.
- The paging rule is shared on the server. On the web, Funds has its own copy: Expenses' also handles its cards and To pay, and this is only the second.

### Tests that change (approved at Gate 2)

- `test_api.py`: `test_a_months_lists_send_only_what_their_rows_need` (the moves' answer also has `next_cursor` and `people`).
- `funds-page-test.gts`: the fund tabs and the person filter work together (the mock server answers each filter, and names the people; same rows and names checked).
- Helper `movesMonth()` and `scripts/screens.mjs`: the two new fields.

Any other test found to need a change while building is brought to the user first.

## Group 18 — Expenses asks for less, and stays fast

_Approved at Gate 2 (29 Dec 2026). B117 is backend only and built first._

Backend acceptance: `backend/tests/ledger/test_api.py::test_add_expenses_choices_are_names_only_and_a_filter_says_what_it_comes_to` (the home has Rahima the cook, with a phone and a document, and the Cook bill usually paid to her; Maruf spent ৳450 and Hijam ৳620: the choices have exactly their agreed fields; Maruf's first page says ৳450, and the month's says nothing)
Web acceptance: `web/tests/acceptance/expenses-test.ts` › Expenses asks once for the form's choices and once for a filter, and a save reads no list (Rabbi, on Groceries, opens + Add expense: the choices and who can pay; Household things: nothing; he saves ৳360 of bulbs: one request, still on Groceries, and See it in All opens them; he chooses Maruf: one request, and the cards say ৳450)

### B107 — The choices

- [x] T107.1 unit — `test_the_choices_name_current_contacts_and_our_bills` (A to Z; not a contact who left nor a removed bill) ✅
- [x] T107.2 unit — `test_a_bill_whose_usual_contact_left_starts_with_no_one` ✅
- [ ] T107.3 integration — its exact fields _(not selected: in the acceptance test)_

### B108 — Who sees what

- [x] T108.1 unit — `test_the_landlord_is_a_choice_for_the_owner_and_managers_only` (parameterised over the three roles; Landlord rent still names them, as To pay does) ✅
- [x] T108.2 integration — another home's contacts and bills are never in it ✅

### B109 — What the form asks for

- [x] T109.1 web acceptance — opening asks for the choices and who can pay; Household things and Something else for nothing; A bill for the bills to pay (changes T90.1) ✅
- [x] T109.2 web integration — when the bills to pay can't be read, A bill says so with Try again, and Household things can still be used (changes T90.2) ✅
- [ ] T109.3 web — opened again within a minute it asks for nothing _(not selected: T91.3 checks it)_

### B110 — The kind

- [x] T110.1 web integration — Paid to lists "Rahima (Cook)"; someone who left since shows by name alone ✅

### B111 — Our own changes

- [x] T111.1 web unit — service: the choices are read again after our own change (parameterised: a contact added, renamed, ended, brought back; the landlord saved; a bill added, renamed, removed; someone new and a new bill saved with an expense) ✅

### B112 — The edit forms

- [x] T112.1 web integration — Edit on groceries, on a bill paid on the spot and on a bill not paid yet each ask only for the choices (parameterised) ✅

### B113 — One request for a filter

- [x] T113.1 unit — a filter's first page says what its expenses come to, whatever the kind asked for (T84.1's and T84.2's cases, moved here from the summary) ✅
- [x] T113.2 unit — `spent` is null with no filter, and on the pages after the first (parameterised) ✅
- [x] T113.3 web unit — service: two filters chosen quickly show the last one's rows and cards (changed: one answer each) ✅
- [ ] T113.4 web — a tab with a filter on makes one request _(not selected: "a long month comes in pages" checks it)_

### B114 — Saves with a filter on

- [x] T114.1 web unit — service: after a save the cards are read again once, with a second page loaded too, and the rows stay (changes "after a save, the cards are read again once, for the filter on"; its no-filter case is now a test of its own) ✅

### B115 — The tab stays

- [x] T115.1 web acceptance — a bill saved from Groceries: still on Groceries, the message links to All, and nothing is read (changes "once an expense is saved, Expenses says so and shows them all") ✅
- [x] T115.2 web integration — no link when the tab lists the expense, when a filter leaves it out, or when it is of another month (parameterised) ✅

### B116 — Paying from To pay

- [x] T116.1 web acceptance — two bills paid one after the other: each leaves the list, with one read of the bills to pay and none of the expenses ✅
- [x] T116.2 web acceptance — an Estimated line marked paid sends the bill and its payment, then reads the bills to pay only (changes T93.6) ✅
- [x] T116.3 web acceptance — groceries from my pocket saved with To pay open read nothing ✅
- [x] T116.4 web integration — the bills to pay can't be read after a payment: the message says it is saved, and the list says it couldn't load, with Try again ✅

### B117 — Queries don't grow

- [x] T117.1 unit — `test_what_is_still_to_pay_takes_the_same_queries_however_many_bills` (the cards and To pay; parameterised: earlier bills paid, not paid, and Estimated lines, added while building: they looked their payee up one by one too) ✅
- [x] T117.2 unit — `test_an_earlier_bill_is_listed_while_something_is_left` (parameterised: part paid, paid in full by a waiting payment, that payment rejected, removed) ✅ _(pins what it did before the change: every case passed on its first run)_
- [x] T117.3 unit — `test_reading_the_contacts_takes_the_same_queries_however_many` (each with phones, bills and documents) ✅
- [x] T117.4 unit — `test_reading_our_bills_takes_the_same_queries_however_many` ✅
- [x] T117.5 unit — the choices take the same queries however many contacts and bills _(built with B107, which adds them)_ ✅

### Choices (approved at Gate 2)

- The answer is named `choices`, and its lists `payees` and `bills`.
- The landlord stays out of a member's list, as today; Landlord rent still starts with them.
- "+ Someone new" is saved as Other, so it then shows as "Karim Store (Other)", as on Bill types.
- A bill not paid yet still opens To pay: that is where it is.

### Tests that change (approved at Gate 2)

Backend (same checks; the filtered total is read from the rows' answer):

- `test_service.py`: `test_a_summary_counts_what_its_filters_keep` and `test_a_summary_of_a_status_that_doesnt_count_adds_the_amounts` (T113.1). `test_a_summary_names_everyone_who_paid_whatever_the_filters` loses its filters, as the summary has none.
- `test_api.py`: `test_a_long_month_comes_in_pages_and_its_cards_apart` and `test_another_homes_member_keeps_no_expense` read `spent` from `GET /entries`; `test_a_months_lists_send_only_what_their_rows_need` (the answer also has `spent`).

Web:

- Helpers: `choicesApi` is new, and a new home answers it; `entriesMonth()` gains `spent`. Tests of the form, the entry page and the bill page that gave `contactsApi` or `billCategoriesApi` for the form's sake give `choicesApi`, with the same checks: `add-expense`, `bills-to-pay`, `pay-a-bill` and `expenses` acceptance, `add-expense-dialog`, `entry-page` and `bill-page`, and `services/{entries,bills}`.
- `expenses` acceptance: "a long month comes in pages, and its cards from the server" (a filter makes one request); "Add expense asks for who can pay, and each choice for its own the first time" (T109.1); "A bill doesn't ask for the bills to pay that To pay just read…" (it asks for nothing); "once an expense is saved…" (T115.1).
- `add-expense` acceptance: "Add expense asks only for what the choice needs, and a save makes one request" (the choices instead of the contacts and our bills).
- `bills-to-pay` acceptance: "the owner adds the cook's bill, not paid yet, and marks it paid" stays on To pay, where the bill is gone, then opens All, where the payment is; the Estimated line (T116.2).
- `services/entries`: T113.3 and T114.1.

Found while building, approved by the user (29 Dec 2026):

- `expenses` acceptance: "the first three cards follow the filters", and `expenses-page`: "with Waiting, Rejected or Withdrawn chosen…" and "on To pay, which hides the filters…". Same checks; the mock server sends a filter's total with the rows (B113).
- `add-groceries`: "someone new to pay is offered…" lists "Rahima Begum (Cook)" (B110).

Cases added while building: T116.3 also saves household things from the pocket, which change no bill to pay; T116.4 also has a bill added, whose message stands when the bills to pay can't be read.

Any other test found to need a change while building is brought to the user first.

## Group 19 — Funds asks for less

_Approved at Gate 2 (30 Dec 2026). The backend is built in the order B120, B121, B118, B119._

Backend acceptance: `backend/tests/ledger/test_api.py::test_funds_say_the_cash_now_and_the_moves_say_what_the_month_came_to` (Our Flat starts in October; Rabbi put ৳2,000 in the grocery fund on 31 October and ৳1,000 in November, gave Maruf ৳500 of it, who spent ৳300, and refunded Hijam ৳2,000 of the home fund's ৳5,000: the funds have exactly their agreed fields, ৳2,700 and ৳3,000, with ৳200 left with Maruf; November's moves say what each fund took in, spent and refunded, also with a person chosen; October's say its own)
Web acceptance: `web/tests/acceptance/funds-test.ts` › Funds opens with two requests, another month makes one, and a save on a fund's tab reads nothing (Rabbi opens Funds, then November, then December again; on the Grocery fund tab he puts ৳2,000 in the home fund: one request, still on that tab, the home fund's card says the new In, and See it in All lists the row)

### B118 — The cash now

- [x] T118.1 unit — `test_funds_list_only_members_with_money_left` (whatever month it was given; not someone who spent it all) ✅
- [x] T118.2 unit — `test_money_given_says_whether_any_was_spent_since_the_last_give` (parameterised: nothing spent; some spent; spent, then given more; a rejected spend) ✅
- [x] T118.3 integration — a waiting correction in the funds says the amount it replaces ✅
- [x] T118.4 web unit — service: after a save or a decision, the kept funds take its answer, so showing them again reads nothing ✅
- [ ] T118.5 integration — the exact fields _(not selected: in the acceptance test)_

### B119 — Queries don't grow

- [x] T119.1 unit — the funds take the same queries however many entries, holders, gives and waiting rows, and no more than the number reached (11, was 23) ✅
- [x] T119.2 unit — a month's moves take the same queries however many, and no more than the number reached (11, was 16) ✅
- [x] T119.3 unit — a save's answer takes the same queries however many entries, and no more than the number reached (23, was 45) ✅

### B120 — The month's totals

- [x] T120.1 unit — what went in, was spent and was refunded, by fund (six tests of the funds' totals, now read from the moves) ✅
- [x] T120.2 unit — the totals are the same whatever the filters (parameterised: fund, person) ✅
- [x] T120.3 unit — no totals on the pages after the first ✅
- [x] T120.4 unit — a save answers the totals of its entry's month, for the funds it changed; a new expense answers none ✅
- [x] T120.5 web integration — a fund's card reads its line from the month's totals ✅
- [x] T120.6 web unit — service: the totals on screen take a save's answer, stay as they are when it is of another month, and stay when more rows load (parameterised) ✅
- [x] T120.7 web unit — service: once the totals changed, Funds reads its moves when next opened (parameterised: money put in and confirmed; an expense paid from a fund) ✅
- [ ] T120.8 web — another month makes one request _(not selected: in the acceptance test)_

### B121 — Home's in and out

- [x] T121.1 unit — `test_a_funds_in_and_out_lists_this_month_latest_first` (on one day spends, then money put in, then money given; not last month's, nor a rejected one) ✅
- [x] T121.2 unit — a spend says its items, written out or priced, or its bill's name (parameterised) ✅
- [x] T121.3 integration — a member reads it: 200 with exactly its fields ✅
- [x] T121.4 integration — another home's fund answers 404 ✅
- [x] T121.5 integration — an id that isn't one answers 422 ✅
- [x] T121.6 web integration — the card says each row in words, with "৳50 left" or Settled ✅
- [x] T121.7 web acceptance — Home asks for it only for a member who keeps the grocery fund ✅
- [x] T121.8 web acceptance — the keeper rejects money put in on Needs you: the card is read again once, without that row ✅
- [ ] T121.9 web — the card can't be read _(not selected: the loading card's own tests check it)_

### B122 — The tab stays

- [x] T122.1 web acceptance — money saved from the Grocery fund tab with Maruf chosen: the tab and Maruf stay, nothing is read, and See it in All lists the row ✅
- [x] T122.2 web integration — the link shows only when All lists the row and the tab doesn't (parameterised: the tab lists it; the person chosen leaves it out; confirmed in another month; still waiting from another month) ✅

### B123 — Move money

- [x] T123.1 web acceptance — opening it asks for who can pay and nothing else; for nothing if Add expense just read it, or for a member who holds no fund ✅
- [x] T123.2 web integration — the bills to pay are asked for only for A bill (parameterised: Groceries, Something else, A bill, opened from a bill, a home fund keeper) ✅
- [x] T123.3 web integration — when they can't be read, Which bill? says so with Try again, and what was typed stays ✅

### Choices (approved at Gate 2)

- The new answers are built first (B120, B121), so no check is lost when the old fields go (B118).
- No 403 test: everyone in the home may read all three answers.
- The one query for the cash held and given needs no new test: the tests of the cash cover that rule, and stay as they are.
- Funds in the browser looks wrong from B118 until the web half is built, as it still expects the old answer.

### Tests that change (approved at Gate 2)

Removed, as the funds have no month:

- `test_api.py`: `test_funds_of_a_month_the_page_doesnt_offer_answer_400`; `test_moves_of_a_month_not_offered_answer_400` checks the moves.
- `services/funds`: "going back to a month shows that month's funds".
- `services/entries`: "with another month on screen, a save has its funds read again once"; the test after it covers it.

Backend:

- `test_service.py` and one test of `test_api.py`: the calls of `home_funds` lose the month and the time, with the same checks.
- Totals read from the moves (T120.1): `test_the_months_money_put_in_and_spends_are_listed_with_totals`, `test_spent_from_the_fund_lists_spends_of_held_cash_only`, `test_a_bill_paid_from_held_cash_shows_in_the_home_funds_spent`, `test_a_fund_says_what_it_refunded_in_the_month`, `test_spent_from_a_fund_counts_money_given_and_less_returns` and `test_a_refund_is_not_in_what_was_spent`. The rows the first three list move to the in and out (T121.1), and their names now say what is left: `test_a_months_totals_count_money_in_once_confirmed_and_spends_at_once`, `test_what_a_fund_spent_counts_cash_held_and_money_given` and `test_a_bill_paid_from_held_cash_counts_in_what_the_home_fund_spent`.
- `test_funds_show_money_with_shoppers` (T118.1), `test_reading_the_funds_takes_the_same_queries_however_many_entries_and_holders` (T119.1), `test_an_entry_dated_last_month_answers_that_months_funds` and `test_a_saved_expense_answers_no_funds` (T120.4).
- They lose a field that is gone: `test_money_with_members_names_the_bill_money_was_given_for`, `test_the_fund_total_counts_money_with_shoppers_and_running_low_reads_held` and `test_a_saved_correction_answers_with_the_total_and_funds_it_changed`.
- `test_api.py`, Maruf at ৳0 left is no longer listed: `test_a_holder_gives_money_the_shopper_spends_it_and_hands_the_rest_back`, `test_money_given_for_a_bill_pays_it_with_the_pocket_for_the_rest`, `test_a_return_with_an_exchange_lowers_the_entry_and_the_pocket_part` and `test_money_given_for_a_one_off_bill_pays_its_real_price_with_pocket_for_the_rest`.
- `test_api.py`, money put in read from the moves: `test_money_put_in_is_confirmed_by_its_holder_who_then_spends_it_on_groceries`, `test_funds_of_a_month_answer_its_money_put_in_and_the_cash_held` (now `test_the_funds_answer_the_cash_held_and_the_moves_the_money_put_in`), `test_a_manager_chooses_a_keeper_who_confirms_money_put_in_for_another_member` and `test_a_member_then_the_holder_confirm_money_someone_else_put_in`. `test_money_put_in_says_who_added_it_their_role_and_when` reads the entry's page.
- `test_a_months_lists_send_only_what_their_rows_need`: the moves also have `totals`.

Web:

- Helpers: the funds and `movesMonth()` take the new shape, and one for the in and out is new. Tests that open Move money give `spendableApi` instead of `membersApi`, with the same checks.
- `services/entries`: `GET funds` is no longer expected after a decision, a give, a hand-back, an edit or a delete; after a new expense it still is. "a save dated in another month than the funds on screen…" sends only its save.
- `funds` acceptance: "Move money reads what … chooses from only when it opens" (T123.1); "once money … got is saved, Funds says where it is" and "once money is saved, the list is back on every fund…" (T122.1); "Funds' filters stay when the month changes and go when it closes", if it needs the new answers.
- `home` acceptance: "Home asks only for what it shows (a fund keeper)" (T121.7).
- `funds-page`: "a card per fund shows its cash…" (T120.5). `you-hold-card`: the three tests of the in and out (T121.6). `give-form`: it reads the bills to pay itself, with the same checks.

Found while building, as the API lists only members with money left (T118.1) and says what a spend was (T121.2):

- `you-hold-card`: the in and out's third test, "names a spend's priced items", is removed, as T121.2 checks it. "All settled" now lists no one.
- `money-given-card`: the case with nothing left to spend is removed.

Any other test found to need a change while building is brought to the user first.

## Group 20 — A refund from any fund

_Approved at Gate 2 (30 Dec 2026). B125 and B126 are built before B124: one backend change, `fund_id`, makes both pass._

Backend acceptance: `backend/tests/ledger/test_api.py::test_a_manager_refunds_a_member_from_the_grocery_fund` (Hijam holds ৳3,000 of the grocery fund and ৳5,000 of the home fund; he refunds Maruf ৳1,000 from the grocery fund, and Maruf confirms it: the grocery fund goes to ৳2,000, the home fund stays at ৳5,000, and the month's moves say the grocery fund refunded ৳1,000)
Web acceptance: `web/tests/acceptance/refund-test.ts` › a manager refunds a member from the grocery fund (Hijam chooses "Grocery fund · you hold ৳3,000", Maruf and ৳1,000: one refund is sent, with the grocery fund's id; Funds lists it as Refund, Grocery fund, Waiting for Maruf)

### B124 — Which fund?

- [x] T124.1 web integration — it lists the funds I hold cash of, with how much, the first one chosen (parameterised: both; only the home fund; only the grocery fund; part of my cash locked by a handover) ✅
- [x] T124.2 web integration — the grocery fund chosen, the hint names it ✅
- [x] T124.3 web integration — with no cash in any fund, "You hold no cash to refund from." replaces the form ✅

### B125 — Never more than I hold of that fund

- [x] T125.1 unit — Rabbi holds ৳1,000 of the grocery fund and ৳5,000 of the home fund: ৳1,000 of the grocery fund is saved; a paisa more is refused, naming the fund (parameterised) ✅
- [x] T125.2 unit — the same id sent again with the other fund is refused (409) ✅
- [x] T125.3 integration — another home's fund answers 404, and nothing is saved ✅
- [ ] T125.4 integration — no `fund_id` answers 422 _(not selected: T47.6 is the endpoint's one 422)_
- [ ] T125.5 web — the form shows the refusal _(not selected: Move money's own test checks it)_

### B126 — It lowers that fund only

- [x] T126.1 unit — while it waits, it is locked in the payer's grocery fund cash, and their home fund cash stays the same ✅
- [x] T126.2 unit — once confirmed, only the grocery fund's refunded goes up; the groceries spent, which set the cost per meal, stay the same ✅
- [x] T126.3 web integration — Refunded shows on the grocery fund's card too ✅

No 403 test: T49.2 covers it.

### Tests that change (approved at Gate 2)

- Helpers `a_refund` (`test_service.py`) and `refund_body` (`test_api.py`) send the home fund's id; the tests using them stay as they are.
- `test_a_refund_is_never_more_than_the_payer_can_spend`: the refusal names the home fund.
- `refund-form`: "the owner refunds a member, which is not an expense" checks the fund's choice in place of the "You hold" line, the new hint, and `fund_id`.
- `refund` acceptance: "the owner refunds a member who confirms it on Home" reads the ৳3,000 left from the fund's choice.
- `funds-page`: "a card per fund shows its cash…" (T126.3).
- `services/entries`: "a refund sends only its save…" sends `fund_id`.

Any other test found to need a change while building is brought to the user first.

## Group 21 — New funds

_Approved at Gate 2 (30 Dec 2026), with B137 and the words in requirements.md → Screens._

Backend acceptance: `backend/tests/ledger/test_api.py::test_a_new_fund_is_made_with_its_money_moved_and_closed` (Rabbi puts ৳2,000 in and makes "New sofa"; Maruf puts ৳500 in it, and Rabbi confirms; Rabbi moves the ৳2,500 to the home fund and closes New sofa: it leaves `GET /funds`, and its entries still name it)
Web acceptance: `web/tests/acceptance/new-fund-test.ts` › the owner makes a fund while putting money in, moves its cash and closes it

### B127 — Made with its money

- [x] T127.1 unit — money put in with a new fund saves both, and the answer has the fund ✅
- [x] T127.2 unit — ৳3,000 of home fund cash handed into a new fund leaves the home fund and lands there ✅
- [x] T127.3 unit — a refused save leaves no fund (parameterised: a used receipt; more cash than held) ✅
- [x] T127.4 unit — Maruf named as who got the first money is refused: "Maruf doesn't hold New sofa." ✅
- [x] T127.5 integration — both or neither of `fund_id` and `new_fund`, or both of `to_fund_id` and `new_fund`, answers 422 (parameterised) ✅
- [x] T127.6 web integration — Put money in: + New fund asks its name and how it was paid, not what it is for, offers the owner and managers, and sends `new_fund` ✅
- [x] T127.7 web integration — Where does it go? lists the same fund, every other open fund, then + New fund, and sends the one chosen ✅
- [x] T127.8 web integration — with no name, "Name the new fund." and nothing is sent (parameterised: both forms) ✅
- [x] T127.9 web unit — a new fund joins Funds and the cached list with no GET ✅

### B128 — A retry

- [x] T128.1 unit — the same save again makes no second fund and no second entry (parameterised: put in; handed over) ✅
- [x] T128.2 unit — the same id with another fund name is refused (409) ✅

### B129 — Who may

- [x] T129.1 integration — a member and a fund keeper making, renaming or closing a fund get 403, and nothing is saved (parameterised) ✅
- [x] T129.2 web integration — a member can choose New sofa but isn't offered + New fund ✅
- [x] T129.3 web integration — a member sees its keepers in Settings, with no Rename or Close fund ✅
- [ ] T129.4 unit — a member puts money into an open one _(not selected: the backend acceptance test does it)_

### B130 — Names

- [x] T130.1 unit — the database refuses two open funds of a home with one name, in any letter case; a closed one's and another home's are free ✅
- [x] T130.2 unit — the database refuses a new fund with no name, a blank or 41-character one, and a name or closing date on a starting fund (parameterised) ✅
- [x] T130.3 unit — a name in use, "home FUND" or "Grocery fund" is refused (409), making and renaming (parameterised) ✅
- [x] T130.4 integration — `PUT /funds/{id}` with 0 or 41 characters answers 422 (parameterised) ✅
- [x] T130.5 web integration — the form shows the 409 and keeps what was typed ✅

### B131 — Works as the others

- [x] T131.1 unit — a handover, a move to another fund and a refund each change its cash per holder (parameterised) ✅
- [x] T131.2 unit — a keeper holding its cash can't be removed ✅
- [x] T131.3 integration — `GET /funds` lists the grocery fund, the home fund, then new funds A to Z, with their names ✅
- [x] T131.4 integration — moves by its id list the money into it and out of it; another home's fund id lists nothing ✅
- [x] T131.5 unit — reading Funds takes the same queries with 2 funds or 5 ✅
- [x] T131.6 web integration — its card and tab come after the home fund and the grocery fund, A to Z, and its tab asks for its id ✅
- [x] T131.7 web unit — moves, Needs you and "You hold" name it: "Rabbi moves ৳500 from the home fund to New sofa" ✅
- [x] T131.8 web integration — its keepers are chosen in Settings ✅

### B132 — Money put in

- [x] T132.1 unit — it counts in Home's I paid ✅
- [x] T132.2 unit — a purpose, or no method, is refused (400, parameterised) ✅

### B133 — Rename

- [x] T133.1 unit — an old entry shows the new name ✅
- [x] T133.2 integration — renaming or closing a starting fund answers 400; another home's fund, 404 (parameterised) ✅
- [x] T133.3 web integration — Rename fund saves and shows the new name, or the refusal ✅
- [x] T133.4 web unit — after a rename, kept moves are read again when next shown, and `/funds` isn't ✅

### B134 — Close

- [x] T134.1 unit — refused with money left, saying how much ✅
- [x] T134.2 unit — refused while a payment, or a move from another fund, waits to come in (parameterised) ✅
- [x] T134.3 unit — closed, it refuses money put in, handed over, corrected or sent again, new keepers, a rename and a second close (parameterised) ✅
- [x] T134.4 unit — its entries still name it, and offer no edit or correction ✅
- [x] T134.5 unit — closing ends its keepers' roles that day, kept in history ✅
- [x] T134.6 integration — closing answers 200, and the fund leaves `GET /funds` ✅
- [x] T134.7 integration — on two connections, a payment and a close at the same moment never leave money in a closed fund ✅
- [x] T134.8 web integration — the Close popup's words; the fund goes, or the refusal shows ✅
- [x] T134.9 web unit — a closed fund leaves Funds and the cached list with no GET ✅
- [ ] T134.10 unit — its name is free _(not selected: T130.1 covers it)_

### B135 — No giving yet

- [x] T135.1 unit — giving from a new fund is refused (400) ✅
- [ ] T135.2 web integration — Give money and Paid from don't offer it _(not selected: they name the home fund and the grocery fund only, so no code changes and no test could fail first)_

### B136 — History

- [x] T136.1 unit — making, renaming and closing each keep who, when, and the old and new values (parameterised) ✅

### B137 — The card

- [x] T137.1 unit — a month's `moved` is the confirmed moves in less the moves out; waiting ones and handovers within a fund don't count ✅
- [x] T137.2 web integration — "Moved in ৳3,000", "Moved out ৳500", or nothing; a new fund's card has no Spent ✅

T131.1, T131.2, T131.5 and T132.1 may pass as soon as new funds exist, as the code already goes by fund id. Each is seen failing by breaking its rule for a moment.

### Tests that change (approved at Gate 2)

No check is loosened; only how a fund is named changes.

- `test_service.py` (12 tests) and `test_api.py` (9 tests) that compare an entry's `fund` or `to_fund` with a kind compare its `kind`.
- `test_each_filter_keeps_only_its_moves` and `test_a_months_totals_are_the_same_whatever_the_filters` filter by a fund's id.
- `test_moves_are_asked_for_by_fund` sends ids; "savings" is still 422.
- `test_funds_say_the_cash_now_and_the_moves_say_what_the_month_came_to` has `moved`.
- Web sample data: entries name their fund with `{id, kind, name}` and funds have a `name` (the helpers and about 20 test files).
- Web selectors that pick a fund on Funds, the forms and Settings use its id (9 files, and `web/e2e/groceries-and-funds.spec.ts`).
- `settings/funds-page`: the note says "every fund".

Any other test found to need a change while building is brought to the user first.

## Group 22 — Clearer moves between funds

_Approved at Gate 2 (30 Dec 2026), with the design sketch. Web only: no backend or contract change._

Web acceptance: `web/tests/acceptance/move-money-test.ts` › the owner moves cash into a new fund, and Funds names both funds (Rabbi hands ৳1,000 of the home fund to + New fund "New sofa" and keeps it; the message, the row and the move's page name the home fund and New sofa)

### B138 — The row

- [x] T138.1 web integration — a move's row has both funds, "Grocery fund → Home fund"; any other row has one ✅

### B139 — The message

- [x] T139.1 web unit — a move saved at once names both funds (parameterised: into a new fund; out of one) ✅
- [ ] T139.2 web — one that waits, and money put in _(not selected: `funds-test.ts` covers their messages)_

### B140 — What a holder is free to use

- [x] T140.1 web integration — a holder with cash that waits has what is free, and who the rest waits for ✅
- [ ] T140.2 web — with nothing waiting, only the role _(not selected: the funds' cards tests cover it)_

### B141 — The move's page

- [x] T141.1 web integration — it names both funds, and who keeps the cash or who had it and has it now (parameterised) ✅

### Tests that change (approved at Gate 2)

No check is loosened; only the words change. Both are in `funds-page`:

- "the list says what each money that moved was…": the move's fund is "Grocery fund → Home fund" (T138.1).
- "a card says when a holder is handing cash over…": "৳40 free to use · ৳100 waiting for Rabbi" (T140.1).

Any other test found to need a change while building is brought to the user first.

## Group 23 — Money from any fund

_Approved at Gate 2 (30 Dec 2026), with the design sketch and its nine choices._

Backend acceptance: `backend/tests/ledger/test_api.py::test_money_given_from_a_new_fund_pays_a_bill` (Rabbi gives Maruf ৳500 of New sofa; Maruf confirms it and pays the cook's ৳700 with it, ৳200 from the pocket)

Web acceptance: `web/tests/acceptance/any-fund-test.ts` › a holder gives money from a new fund, and the member pays with it

### B142 — The Give form

- [x] T142.1 web integration — always three purposes; Which fund? lists the funds I hold cash of, and starts on the grocery fund for groceries, the home fund otherwise, else the first (parameterised) ✅
- [x] T142.2 web integration — a fund I picked stays when the purpose changes ✅
- [x] T142.3 web integration — "You hold no cash to give." ✅

### B143 — Giving from any fund

- [x] T143.1 unit — any fund gives for groceries, a bill or words (parameterised) ✅
- [x] T143.2 unit — more than I hold of that fund is refused (400), whatever I hold of others ✅
- [x] T143.3 unit — someone who doesn't hold New sofa is refused (403) ✅
- [x] T143.4 unit — a closed fund is refused (400) ✅
- [x] T143.5 web integration — with no bill or words, the form asks and sends nothing (parameterised) ✅

### B144 — Money given

- [x] T144.1 unit — it pays any expense, whatever it was given for (parameterised) ✅
- [x] T144.2 unit — two funds' money is counted apart (400) ✅

### B145 — A holder spends from any fund

- [x] T145.1 unit — groceries, a bill and household things from any fund held (parameterised) ✅
- [x] T145.2 unit — a payer who doesn't hold the fund is refused by name (400): new, edited, corrected (parameterised) ✅
- [x] T145.3 unit — an edit or the owner's correction moves an expense to another fund, and both funds' cash is right (parameterised) ✅
- [x] T145.4 unit — someone who no longer keeps the fund can still have their expense corrected ✅
- [x] T145.5 unit — a member's own correction can't name another fund (400) ✅
- [x] T145.6 unit — a closed fund can't pay a new expense (400) ✅
- [x] T145.7 integration — another home's fund is 404 for giving, groceries and bills (parameterised) ✅
- [x] T145.8 integration — a missing `fund_id`, or one with the pocket, is 422 (parameterised) ✅
- [ ] T145.9 unit — more than held of a new fund _(not selected: the cap's tests cover it)_

### B146 — Cost per meal

- [x] T146.1 unit — it counts groceries from New sofa, not a bill the grocery fund paid ✅

### B147 — Paid from

- [x] T147.1 unit — a row per fund with money, every member listed, in the same number of queries however many funds ✅
- [x] T147.2 unit — an entry's page counts its own part, and names the open funds ✅
- [x] T147.3 integration — the answer has open funds only ✅
- [x] T147.4 web unit — the choices, their order and words (parameterised) ✅
- [x] T147.5 web integration — both forms send the fund chosen (parameterised) ✅
- [x] T147.6 web unit — after closing or renaming a fund, Paid from is read again when next shown (parameterised) ✅
- [x] T147.7 web integration — a rejected expense sent again starts at the pocket once its new fund has nothing left, in both forms _(added while building)_ ✅
- [x] T147.8 web integration — an entry's page keeps a new fund's name as it was given, "paid from New sofa" _(added while building)_ ✅

### B148 — The filter

- [x] T148.1 unit — a fund keeps only what its held cash paid; Money given keeps every fund's (parameterised) ✅
- [x] T148.2 unit — the month's `funds`: closed ones too, not those that only gave money ✅
- [x] T148.3 integration — `source` and `fund` together are 422 ✅
- [x] T148.4 web integration — it lists the month's funds, and one chosen stays listed in another month ✅

### B149 — Money given to you

- [x] T149.1 web integration — a row per fund, its words and links (parameterised) ✅
- [x] T149.2 web integration — Hand over cash says "New sofa money given to you" ✅

### B150 — Cards

- [x] T150.1 unit — New sofa's Spent counts held and given, less returns ✅
- [x] T150.2 unit — Home's in and out names a bill the grocery fund paid ✅
- [x] T150.3 unit — Home's in and out says what money was given for, each once, latest first (parameterised) _(added after the group was built, asked for by the user)_ ✅
- [x] T150.4 web integration — the row says "Given for Cook, groceries", and the card says "for shopping" only when it is all for groceries (parameterised) _(added with T150.3)_ ✅

### B151 — Closing

- [x] T151.1 unit — refused while money given is left, naming the first member A to Z (400) ✅
- [x] T151.2 unit — a return, a delete, an edit and a correction are refused (400, parameterised) ✅
- [x] T151.3 unit — the page offers none of them and says why ✅
- [x] T151.4 integration — on two connections, a return and a close at the same moment never leave money in a closed fund ✅
- [x] T151.5 web integration — the page shows the sentence, with no buttons ✅

### B152 — History

- [x] T152.1 unit — both funds are named, by today's name after a rename ✅
- [x] T152.2 unit — changes kept before this group are still read (parameterised) ✅
- [x] T152.3 web unit — the words (parameterised) ✅

### B153 — To pay

- [x] T153.1 unit — `can_pay` for the owner, a keeper of any open fund, and someone who holds none (parameterised) ✅
- [ ] T153.2 web — the buttons, free to spend and Short by _(not selected: existing tests cover them)_

T146.1, T150.1 and T150.2 may pass at once, as the code already goes by fund. Each is seen failing by breaking its rule for a moment.

### Tests that change (approved at Gate 2)

Removed, as the user replaced their rule:

- `test_a_bill_paid_from_the_grocery_fund_is_refused` (now T145.1), `test_grocery_money_names_nothing` and `test_money_isnt_given_from_a_new_fund` (now T143.1).
- `test_a_give_that_cannot_pay_a_bill_is_refused`, the case "no bill" (now T143.5).

Still refused, with new words: `test_a_give_by_someone_who_holds_no_grocery_fund_is_refused`, `test_only_a_home_fund_holder_gives_money_for_a_bill`, and one case each of `test_a_bill_paid_edit_keeps_the_rules_of_a_new_one` and `test_the_owners_correction_follows_its_kinds_rules`.

What the web shows changes: `give-form` (who gives for what, the "You hold" line, a home fund keeper starts on Groceries), `bill-form` (the grocery fund too), `funds-page` (Spent on a new fund's card), `settings/funds-page` (the Close popup) and `unit/utils/entries` ("Grocery fund money given", the filter's choices).

Only the way a source is named changes, and no check is loosened: 59 tests of `test_service.py`, 17 of `test_api.py` and 8 helpers; about 60 web tests in 20 files, `web/tests/helpers/entries.ts` and both money journeys.

Approved while building: `test_spending_more_than_you_hold_is_refused_even_when_the_fund_has_enough` and `test_spending_more_home_fund_cash_than_you_hold_is_refused` (a payer who doesn't hold the fund is told so, B145), `test_a_split_at_the_edges_saves_as_fund_only_or_pocket_only` (its "holds nothing" is a keeper with ৳0) and `test_a_months_lists_send_only_what_their_rows_need` (the summary's `funds`, B148).

Any other test found to need a change while building is brought to the user first.

## Group 24 — Many funds on one page

_Approved at Gate 2 (31 Dec 2026), with the design sketch and its six choices. Web only: no backend or contract change._

Web acceptance: `web/tests/acceptance/any-fund-test.ts` › with five new funds, Funds lists them in one card and filters its list by one of them (the home and grocery funds keep their full cards; Trip opens to its month and holders; Trip chosen in the drop-down sends one request and lists only its money)

### B154 — Other funds

- [x] T154.1 web integration — new funds share one card after the two full ones, A to Z, with what they come to ✅
- [x] T154.2 web integration — with no new fund there is no Other funds card ✅

### B155 — A line

- [x] T155.1 web unit — who holds it: me first, one person, two, someone given money, nobody at ৳0 (parameterised) ✅
- [x] T155.2 web integration — a line starts closed; pressing it shows the month's money and everyone who has some ✅
- [x] T155.3 web integration — an open line stays open when its cash changes after a save ✅
- [ ] T155.4 web — opening it by keyboard _(not selected: the browser's own `<details>`; in the manual checks)_

### B156 — The drop-down

- [x] T156.1 web integration — All funds, the home fund, the grocery fund, then the new ones A to Z; it works together with the person ✅
- [x] T156.2 web acceptance — after a save the choice stays, and See it in All funds lists the row ✅
- [ ] T156.3 web — one request per choice _(not selected: the acceptance test covers it)_

T154.2 and T155.3 may pass at once. Each is seen failing by breaking its rule for a moment.

### Tests that change (approved at Gate 2)

No check is loosened: each chooses from the drop-down instead of pressing a tab.

- `funds-page`: "the fund tabs and the person filter work together" (now T156.1), "a filter that can't be read says so…", "money saved links to All only when…" (5 cases), "the funds the home made come last, A to Z…" (now T154.1: lines in one card, not a card each).
- `funds-test`: "Funds opens with two requests…", "a long month of moves comes in pages", "once money … got is saved, Funds says where it is", "Funds' filters stay when the month changes…", "once money is saved, Funds stays on its tab and person…" (now T156.2).
- `new-fund-test`: "the owner makes a fund while putting money in…": the closed fund is gone from the drop-down.

Any other test found to need a change while building is brought to the user first.

## Group 25 — An expense paid by several people

_Approved at Gate 2 (31 Dec 2026), with the design sketch and its ten choices._

Backend acceptance: `backend/tests/ledger/test_api.py::test_groceries_paid_by_two_people_are_one_expense` (Maruf adds fish for ৳150: ৳100 from his pocket and ৳50 from Hijam's; Rabbi confirms it once; the month lists one row of ৳150, and each is credited with their own part)

Web acceptance: `web/tests/acceptance/split-expense-test.ts` › a member adds fish paid by two people, and it is one row in Expenses

### B157 — Adding parts

- [x] T157.1 web integration — + Add another part turns the payer into rows, on both forms, starting from what was typed; the new amount is what is still to add (parameterised) ✅
- [x] T157.2 web integration — ✕ takes a row away; with one left the form is as before and sends one payer ✅
- [x] T157.3 web integration — an expense not paid yet offers no parts ✅
- [x] T157.4 web integration — with 10 parts no more can be added ✅

### B158 — Adding up

- [x] T158.1 integration — 422 and nothing saved: parts under or over the total, the same person and source twice, one part, 11 parts, both ways at once, `parts` on a bill not paid yet (parameterised) ✅
- [x] T158.2 web unit — what is still to add, exact to the paisa: under, over, equal, unreadable (parameterised) ✅
- [x] T158.3 web integration — the line's words, and Save waits until the parts add up (parameterised) ✅

### B159 — Saved together

- [x] T159.1 unit — every part has the same date, name, Paid to and receipt, in the order typed; groceries and a bill (parameterised) ✅
- [x] T159.2 unit — when one part is refused, nothing is saved ✅
- [x] T159.3 unit — sent twice it is saved once (200); other parts with the same id are 409 ✅
- [x] T159.4 unit — one person's pocket and one fund is saved as one entry ✅
- [x] T159.5 model — only groceries and bills can be in parts ✅
- [ ] T159.6 migration — the downgrade _(not selected: no user data is in parts yet; run by hand while building)_

### B160 — Whose money

- [x] T160.1 unit — a member naming another's fund cash or money given is refused (400, parameterised); the owner isn't ✅
- [x] T160.2 integration — a member's bill with no part of their own is 403 ✅
- [x] T160.3 integration — another home's member or fund is 404 (parameterised) ✅
- [x] T160.4 unit — a member who left is refused (400) ✅
- [x] T160.5 web integration — a row's Paid from: everything I have for me, only the pocket for others; everything for the owner (parameterised) ✅
- [ ] T160.6 web — the 403 for a bill with no part of mine _(not selected: the form shows any refusal the same way, tested already)_
- [x] T160.7 integration — a member's edit naming no parts can't leave the bill to its first payer, from their pocket or a fund's cash (parameterised): 403 _(found by group 26's security review)_ ✅

### B161 — Not more than they hold

- [x] T161.1 unit — a part over what its payer holds or was given is refused by name, "Hijam holds only ৳30 of the grocery fund." (parameterised) ✅
- [x] T161.2 unit — on two connections, two saves naming the same people in opposite order both finish, and the cash is spent once ✅

### B162 — One bill

- [x] T162.1 unit — parts pay a bill in full and it leaves To pay ✅
- [x] T162.2 unit — parts that together exceed what is left are refused (400) ✅

### B163 — Items and receipt

- [x] T163.1 unit — any part's page has the priced items and the receipt ✅
- [x] T163.2 unit — the receipt is refused on another expense ✅
- [x] T163.3 model — the database refuses it too, and lets the parts share it ✅

### B164 — One decision

- [x] T164.1 unit — confirm, reject, withdraw and delete from the second part's page act on every part (parameterised) ✅
- [x] T164.2 unit — an edit of any part since it was seen refuses the confirmation (409) ✅
- [x] T164.3 unit — delete is refused while any part has a return or a correction waiting (409, parameterised) ✅
- [x] T164.4 integration — Needs you's list has it once ✅
- [x] T164.5 unit — on two connections, a confirm and a reject from different parts: one wins, the other is 409 ✅
- [x] T164.6 web integration — Needs you's line, and Confirm takes it away with one request ✅
- [x] T164.7 web integration — the page says which buttons act on the whole expense ✅
- [x] T164.8 web unit — a decision, a correction or a delete from another part's page shows on the expense's row, with no list read _(added while building: the row is the first part's)_ ✅

### B165 — Editing the whole

- [x] T165.1 unit — an amount changed, a part added, a part taken away, one payer to several and back; each fund's cash is right (parameterised) ✅
- [x] T165.2 unit — the first part taken away: the receipt and items stay ✅
- [x] T165.3 unit — a part's own cash counts as free in its edit ✅
- [x] T165.4 unit — a rejected one is sent again with every part waiting ✅
- [x] T165.5 unit — every part's page shows the edit once, naming the parts before and after ✅
- [x] T165.6 web integration — Edit opens with the parts and sends them; back to one sends one part ✅
- [x] T165.7 web unit — the history's words ✅

### B166 — Told on Home

- [x] T166.1 unit — each person named has their own part in their updates, when added and when decided (parameterised) ✅
- [x] T166.2 unit — whoever added it has one line ✅
- [x] T166.3 web unit — the words (parameterised) ✅

### B167 — One row

- [x] T167.1 unit — the month lists it once, with its total and parts ✅
- [x] T167.2 unit — 30 rows count it once, and the next page repeats and misses nothing ✅
- [x] T167.3 web integration — "paid by 2 people"; it opens to the parts with no request ✅

### B168 — Filters

- [x] T168.1 unit — person, fund and pocket filters keep it when any part fits; `kept` and the month's spent have only the parts that fit (parameterised) ✅
- [x] T168.2 web integration — "৳50 of ৳150" ✅

### B169 — One part's return and correction

- [x] T169.1 unit — a return is capped by its part (400) ✅
- [x] T169.2 unit — a part's correction, a member's once confirmed and the owner's at once, changes that part and the total; the items stay (parameterised) ✅
- [x] T169.3 unit — a grocery or bill correction sent for a part, and `part` sent for an expense not in parts, are refused (400, parameterised) ✅
- [x] T169.4 unit — a correction that makes a person and source twice is refused (400) ✅
- [x] T169.5 unit — a part paid by a closed fund can't change, and an edit of its expense is refused (parameterised) ✅
- [x] T169.6 integration — a part's correction with no reason or amount is 422 (parameterised) ✅
- [x] T169.7 web integration — Paid by links to each part; a part's correction form has only amount, source, receipt and reason ✅

### B170 — Totals

- [x] T170.1 unit — credits, each fund's cash, the month's spent and the cost per meal count it once ✅

### B171 — Requests and queries

- [x] T171.1 unit — a page takes the same number of queries however many parts ✅
- [x] T171.2 web acceptance — a save makes one request with no filter, and reads the list once more with one ✅

T163.2, T165.3, T169.1 and T170.1 may pass at once. Each is seen failing by breaking its rule for a moment.

### Tests that change (approved at Gate 2)

No check is loosened:

- Backend: `ROW_FIELDS` in `test_api.py` gains `split`, used by `test_a_months_lists_send_only_what_their_rows_need` and the test of a fund's waiting rows.
- Web: the `entry()` helper in `web/tests/helpers/entries.ts` gains `split: null`.

Any other test found to need a change while building is brought to the user first.
