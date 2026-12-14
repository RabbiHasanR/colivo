# Phase 4 — Groceries and Funds: Tests

## Group 2 — Groceries from your own pocket and the cost per meal

Backend acceptance: `backend/tests/ledger/test_api.py::test_a_member_records_groceries_and_once_confirmed_they_set_the_cost_per_meal`
Web acceptance: `web/tests/acceptance/groceries-test.ts` › a member adds groceries and the owner confirms them on Home

### B1 — A member records groceries from their own pocket; they wait

- [x] T1.1 unit — `test_a_members_groceries_wait_for_the_owner_or_a_manager` ✅ (waiting, pocket part = amount, created by them)
- [x] T1.2 integration — `POST /api/v1/entries/groceries` by a member answers 201 with the waiting entry, `can_withdraw` true ✅
- [x] T1.3 web integration — a member's Add groceries has no Bought by, says "The owner or a manager confirms it before it counts.", and sends date, amount, items, receipt and `paid_from: pocket` ✅
- [x] T1.4 web unit — a member's waiting save adds the entry to the cached month with no second read ✅

### B2 — The owner or a manager records for anyone; saved confirmed

- [x] T2.1 unit — `test_the_owners_and_a_managers_groceries_are_saved_confirmed` ✅ (parametrised: owner, manager; for themselves, for Maruf)
- [x] T2.2 unit — `test_groceries_for_a_member_who_left_are_refused` ✅ (400)
- [x] T2.3 web integration — the owner's form shows Bought by (current members, "me" first) and "As the owner your entry is saved right away." (a manager: "As a manager …") ✅
- [x] T2.4 web unit — a confirmed save reads the month again (its total changed) and marks the meal month stale ✅

### B3 — Confirm, or reject with a reason; nobody confirms their own

- [x] T3.1 unit — `test_confirming_a_waiting_entry_makes_it_count` ✅ (confirmed, decided by and when)
- [x] T3.2 unit — `test_rejecting_keeps_the_reason_and_the_note` ✅
- [x] T3.3 unit — `test_a_manager_never_confirms_an_entry_they_sent` ✅ (a member made manager while it waits: 403)
- [x] T3.4 unit — `test_entries_waiting_for_me_are_the_ones_i_can_confirm_oldest_first` ✅ (the owner sees Maruf's; Maruf sees none)
- [x] T3.5 integration — `GET /api/v1/entries/waiting` answers them with `can_confirm` true ✅
- [x] T3.6 web integration — Needs you lists waiting entries ("Maruf · ৳450 · Potatoes, onions, eggs") with meal and away requests, one count; Confirm takes the row away ✅
- [x] T3.7 web integration — the reject dialog sends the chosen reason and note ("Reject and tell Maruf"); Cancel sends nothing ✅
- [x] T3.8 web integration — a rejected row shows "Rejected · Amount doesn't match" and its note ✅
- [x] T3.9 web integration — a row shows Confirm and Reject when `can_confirm`, Withdraw when `can_withdraw`, nothing otherwise (loop over cases) ✅

### B4 — The sender withdraws; rejected and withdrawn count nowhere

- [x] T4.1 unit — `test_the_sender_withdraws_their_waiting_entry` ✅
- [x] T4.2 unit — `test_waiting_rejected_and_withdrawn_groceries_count_nowhere` ✅ (parametrised; the month's confirmed groceries)
- [x] T4.3 web integration — Withdraw on my waiting row shows it Withdrawn ✅
- [ ] T4.4 integration — entries are never edited or deleted _(not selected: there is no edit or delete endpoint to call; Phases 5 and 8 add them with their own tests)_

### B5 — The cost per meal from confirmed groceries; By member's Cost

- [ ] T5.0 unit — October 2026 to the paisa and 0 with no billable meals _(not selected: already pinned by Phase 3's `test_cost_per_meal_matches_october_2026_to_the_paisa` and `test_cost_per_meal_is_0_with_no_billable_meals`)_
- [x] T5.1 unit — `test_meal_month_shows_the_cost_per_meal_from_the_months_confirmed_groceries` ✅ (৳500 confirmed, ৳999 waiting, 3 billable meals: ৳166.67; Maruf 2 meals ৳333.33, Hijam 1 ৳166.67, all ৳500.00)
- [x] T5.2 unit — `test_groceries_count_in_the_month_of_their_date` ✅ (31 Oct in October, 1 Nov in November)
- [x] T5.3 web integration — the cost card shows ৳166.67 and "৳500 groceries ÷ 3 billable meals" (Phase 3's "—" test stays for no groceries) ✅
- [x] T5.4 web integration — By member shows each member's Cost and the All row ✅

### B6 — Expenses lists the month's groceries, filtered, with the total

- [x] T6.1 unit — `test_a_months_entries_are_listed_latest_first_with_the_confirmed_total` ✅ (another month's are left out)
- [x] T6.2 integration — `GET /api/v1/entries?month=` shows a member everyone's entries ✅
- [x] T6.3 integration — `GET /api/v1/entries` for a month the page doesn't offer is 400 ✅
- [x] T6.4 web unit — the filters keep the rows of the chosen member, source and status (loop over cases) ✅
- [x] T6.5 web unit — Paid from says "My pocket" for my entries, "Their pocket" for others' ✅
- [x] T6.6 web integration — the table shows Date, Items, By, Paid from, Amount, Status and "October total ৳10,430" ✅
- [x] T6.7 web acceptance — the month picker shows another month's groceries ✅

### B7 — A receipt is required; every member opens it; used once

- [x] T7.1 integration — `POST /api/v1/attachments` takes a member's receipt: a 10 MB PDF yes; 10 MB + 1 byte or a GIF refused (parametrised) ✅
- [x] T7.2 unit — `test_every_member_may_view_a_receipt_once_an_entry_uses_it` ✅ (before that, only its uploader)
- [x] T7.3 unit — `test_a_receipt_already_on_an_entry_is_refused` ✅ (400)
- [x] T7.4 unit — `test_a_receipt_not_uploaded_or_for_something_else_is_refused` ✅ (parametrised, 400)
- [x] T7.5 integration — another home's receipt answers 404 ✅
- [x] T7.6 unit (test_models) — `test_two_entries_never_share_a_receipt` ✅ (the unique rule)
- [x] T7.7 web unit — `checkFile` takes a 10 MB PDF receipt and refuses an 11 MB one ✅
- [x] T7.8 web integration — Save asks for the receipt until one is uploaded ✅
- [x] T7.9 web integration — a row's Open opens its receipt ✅

### B8 — Bad groceries and bad rejections are refused; nothing saved

- [x] T8.1 integration — `POST /api/v1/entries/groceries` is 422 for amount 0, −1, 1.234 and items empty, blank or 201 characters (parametrised) ✅
- [x] T8.2 unit — `test_groceries_dated_in_the_future_or_before_the_first_month_are_refused` ✅ (parametrised, 400)
- [x] T8.3 integration — `POST /api/v1/entries/{id}/reject` is 422 with no reason or a 201-character note ✅
- [x] T8.4 unit (test_models) — `test_entry_checks_refuse_impossible_rows` ✅ (parametrised: amount ≤ 0, pocket part out of range, note length, a decision half set, a reject reason without rejected, a grocery with no receipt)
- [x] T8.5 web integration — Add groceries shows the API's 422 field messages and the 400 date message (loop over cases) ✅
- [ ] T8.6 web integration — the reject dialog shows a 422 _(not selected: the dialog always sends a reason and caps the note at 200, so it can't be reached)_

### B9 — A retried save is saved once

- [x] T9.1 unit — `test_a_save_sent_twice_is_saved_once` ✅
- [x] T9.2 unit — `test_an_id_already_used_for_something_else_is_refused` ✅ (other values, another home's: 409, parametrised)
- [x] T9.3 integration — the repeat answers 200 with the saved entry ✅
- [x] T9.4 web integration — Save after a failed send sends the same id again ✅
- [x] T9.5 web integration — a 409 shows its message on the form ✅
- [x] T9.6 web integration — after a save the form is empty and the next groceries get a new id _(added while building: without it a second entry reused the first one's id)_ ✅

### B10 — Wrong person 403, not waiting 409, another home 404

- [x] T10.1 integration — a member recording groceries for someone else: 403 ✅
- [x] T10.2 integration — a member confirming or rejecting: 403 (parametrised) ✅
- [x] T10.3 integration — withdrawing another's entry: 403 ✅
- [x] T10.4 integration — confirm, reject or withdraw an entry no longer waiting: 409 (parametrised) ✅
- [x] T10.5 integration — another home's entry answers 404 on confirm, reject and withdraw and is never listed; another home's member as Bought by answers 404 ✅
- [x] T10.6 web integration — a row action shows the API's 403, 404 or 409 message (loop over cases) ✅

### B11 — Every decision is kept in history

- [x] T11.1 unit — `test_every_decision_is_kept_in_history` ✅ (parametrised: confirm, reject, withdraw; who, when, old and new status, the reason)

## Group 3 — Funds and fund keepers

Backend acceptance: `backend/tests/ledger/test_api.py::test_the_owner_chooses_the_grocery_fund_keepers`
Web acceptance: `web/tests/acceptance/funds-test.ts` › the owner adds a fund keeper on Settings → Funds

Tests that change: `web/tests/integration/components/layout/app-shell-test.gts` (the settings nav lists Grocery fund after Bills: seven Home settings pages, not six; approved at Gate 2, 14 Dec 2026).

### B12 — Every home has one grocery fund and one home fund

- [x] T12.1 integration — `test_sign_up_gives_the_new_home_a_grocery_fund_and_a_home_fund` ✅ (in `backend/tests/accounts/test_api.py`)
- [x] T12.2 integration — `test_migration_gives_existing_homes_a_grocery_fund_and_a_home_fund` ✅ (`backend/tests/ledger/test_migration.py`)
- [x] T12.3 unit — `test_a_home_has_only_one_fund_of_each_kind` ✅ (the partial unique index: a second grocery fund is refused)
- [x] T12.4 integration — `GET /api/v1/funds` answers both funds, grocery first, with their keepers, to every role (parametrised: owner, manager, member) ✅

### B13 — The owner adds and removes each fund's keepers

- [x] T13.1 unit — `test_setting_keepers_adds_the_new_ones_and_ends_the_missing_ones` ✅ (unchanged links are untouched; a duplicate id counts once)
- [x] T13.2 unit — `test_a_member_can_keep_both_funds` ✅
- [x] T13.3 integration — `PUT /api/v1/funds/{fund_id}/keepers` answers the fund with its keepers A to Z ✅
- [x] T13.4 web integration — the owner sees, per fund, "✓ name" for each keeper and "+ name" for each other current member (role member), the note, and Save; pressing a chip toggles it ✅
- [x] T13.5 web integration — Save sends only the funds whose keepers changed (ids), and nothing when nothing changed ✅
- [x] T13.6 web integration — a manager or member sees each fund's keepers with no chips to press and no Save ✅
- [x] T13.7 web unit — saving keepers updates the cached fund from the answer, with no second read ✅
- [ ] T13.8 integration — an empty list removes every keeper _(not selected: T13.1 covers ending the missing ones; an empty list is the same rule)_

### B14 — A removed keeper's link is ended, never deleted, and kept in history

- [x] T14.1 unit — `test_a_removed_keeper_is_ended_today_and_kept_with_its_history` ✅ (ended_on is the home's today; change_log has the add and the end, with who and when)
- [x] T14.2 unit — `test_a_member_keeps_a_fund_only_once_at_a_time` ✅ (the partial unique index)
- [x] T14.3 unit — `test_a_keeper_link_never_ends_before_it_starts` ✅ (the CHECK)
- [x] T14.4 unit — `test_a_keeper_added_again_gets_a_new_link` ✅ (removed, then added: two links, one ended)

### B15 — Only the owner chooses; current members of this home only

- [x] T15.1 integration — `PUT /api/v1/funds/{fund_id}/keepers` by a manager or a member answers 403 (parametrised) ✅
- [x] T15.2 unit — `test_a_keeper_who_is_not_a_current_member_is_refused` ✅ (400, nothing saved)
- [x] T15.3 integration — another home's fund, or another home's member as a keeper, answers 404 (parametrised) ✅
- [x] T15.4 integration — `PUT` without `membership_ids` answers 422 ✅
- [x] T15.5 web integration — the page shows the API's refusal (400, 403, 404) on Save and keeps the chosen chips ✅

### B1 — group 2 follow-up: a waiting save dated in another month

- [x] T1.5 web unit — a waiting save dated in a month other than the one on screen sends no read now, and that month is read again when next opened _(regression test for the gap found in group 2)_ ✅
