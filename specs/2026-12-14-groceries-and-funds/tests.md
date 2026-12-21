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
- [x] T2.4 web unit — a confirmed save reads the month again (its total changed) and marks the meal month stale ✅ _(rewritten as T37.4 in group 7: no second read)_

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
- [x] T13.9 unit — `test_chosen_keepers_are_saved_when_the_request_ends` ✅ _(added 16 Dec 2026 in step 7: the end-to-end journey found that saving keepers answered 200 but was never committed)_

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

## Group 4 — Money put in and spending from the fund

Backend acceptance: `backend/tests/ledger/test_api.py::test_money_put_in_is_confirmed_by_its_holder_who_then_spends_it_on_groceries`
Web acceptance: `web/tests/acceptance/funds-test.ts` › a member puts money in, the keeper confirms it and spends from the fund

Tests that change: T12.4 and T13.3 compare each fund's id, kind and keepers only (`FundOut` gains the cash fields); the setup calls of `ledger.home_funds` in `test_api.py` and `test_service.py` pass the month; `web/tests/acceptance/cache-test.ts` › each screen reads its data once lists `funds` (Home reads it). Approved at Gate 2, 14 Dec 2026. Approved while building, 15 Dec 2026: a member's Home reads `funds`, so `first-log-in-test.ts` and `settings-nav-test.ts` answer it with no funds, and `away-days-test.ts` › Home shows coming away days… lists `GET funds` among its reads. Changed with the contract, reported to the user: `add-groceries-test.gts` › a member's form… expects `with_pocket: false` in the body sent.

### B16 — A member puts money in, naming the holder; it waits for them

- [x] T16.1 unit — `test_money_put_in_waits_for_the_holder_named` ✅ (Maruf puts ৳2,000 in, Hijam got it: waiting, credited to Maruf, holder Hijam, grocery fund, pocket part = amount)
- [x] T16.2 unit — `test_money_put_in_counts_in_the_holders_cash_only_once_confirmed` ✅ (parametrised: waiting ৳0, confirmed ৳2,000, rejected ৳0, withdrawn ৳0)
- [x] T16.3 unit — `test_money_put_in_the_home_fund_is_refused` ✅ (400 "Money is put into the grocery fund.", nothing saved)
- [x] T16.4 unit — `test_money_put_in_dated_in_the_future_or_before_the_first_month_is_refused` ✅ (parametrised, 400 "Money put in can't be dated after today." …)
- [x] T16.5 integration — `POST /api/v1/entries/fund-in` by a member answers 201 waiting, with `fund` "grocery", the holder and `can_withdraw` true ✅
- [x] T16.6 integration — `POST /entries/fund-in` with amount 0, −1 or 1.234, or no receipt, answers 422 (parametrised) ✅
- [x] T16.7 integration — the same id sent again answers 200 with the saved entry, saved once ✅
- [x] T16.8 integration — another home's fund, holder, giver or receipt answers 404 (parametrised) ✅
- [x] T16.9 web integration — a member's Put money in lists the grocery fund's holders as Who got it chips, has no Who gave it, says it waits for the holder, and sends id, fund_id, holder_id, date, amount and receipt ✅
- [x] T16.10 web unit — a waiting money put in sends only the POST; the Grocery fund tab reads `funds` again when next shown ✅

### B17 — A holder records money a member gave them; saved confirmed

- [x] T17.1 unit — `test_money_a_holder_got_is_saved_confirmed_in_their_cash` ✅ (parametrised: the owner, a manager, a keeper; decided by them)
- [x] T17.2 unit — `test_money_put_in_to_someone_who_holds_no_fund_is_refused` ✅ (400, nothing saved; parametrised: a member, a keeper of the home fund only, a removed keeper, a manager who left)
- [x] T17.3 integration — a member naming another giver while not the holder answers 403 ✅
- [x] T17.4 web integration — a holder who picks themselves under Who got it sees Who gave it (current members A to Z) and "Saved right away"; the save sends member_id ✅

### B18 — Only the holder named confirms or rejects money put in

- [x] T18.1 unit — `test_only_the_holder_named_confirms_money_put_in` ✅ (parametrised: the owner, a manager and another keeper get 403; the holder confirming is T16.2)
- [x] T18.2 unit — `test_money_put_in_waits_for_its_holder_only` ✅ (`waiting_for`: Hijam sees it; the owner doesn't)
- [x] T18.3 integration — `POST /entries/{id}/reject` of money put in by anyone but its holder answers 403 ✅
- [x] T18.4 web integration — Needs you lists "Maruf put ৳2,000 in the grocery fund" with Confirm and Reject; Reject opens with "Money not received" chosen ✅
- [ ] T18.5 unit — rejecting keeps "not received" in history _(not selected: T3.2 and T11.1 already cover every reason and decision, whatever the kind)_

### B19 — A holder spends from the fund cash they hold; the cash drops at once

- [x] T19.1 unit — `test_groceries_from_the_fund_take_the_buyers_cash_at_once` ✅ (Shusil, a keeper, holds ৳2,000, spends ৳450: waiting, shared part ৳450, pocket ৳0, the grocery fund; he holds ৳1,550)
- [x] T19.2 unit — `test_rejected_or_withdrawn_fund_groceries_give_the_cash_back` ✅ (parametrised)
- [x] T19.3 unit — `test_the_owner_records_groceries_from_marufs_fund_cash` ✅ (confirmed; Maruf's cash drops, not the owner's)
- [x] T19.4 unit (test_models) — `test_fund_cash_checks_refuse_impossible_rows` ✅ (parametrised: a shared part with no `shared_from`, fund groceries with no fund, money put in with no fund, a holder on groceries, money put in with no holder, money put in with no receipt, an unknown `shared_from`)
- [x] T19.5 integration — `POST /entries/groceries` with `paid_from: grocery_fund` answers 201 with `shared_from`, `shared_part` and `fund` ✅
- [x] T19.6 web integration — Paid from offers "Grocery fund (৳1,550)" and "Grocery fund + my pocket" for a buyer who holds cash (changing Bought by changes the cash shown), only pocket for one who holds none, and sends `paid_from: grocery_fund` ✅
- [x] T19.7 web unit — saving, confirming, rejecting or withdrawing fund groceries marks the funds stale with no read now ✅
- [x] T19.8 web integration — the Groceries table shows Paid from "Grocery fund" or "Grocery fund + pocket", and the source filter has Grocery fund; money put in is not a Groceries row ✅
- [ ] T19.9 unit — a keeper's fund groceries wait for the owner or a manager _(not selected: T19.1 asserts waiting; T1.1 covers who confirms)_

### B20 — Nobody spends more than they hold

- [x] T20.1 unit — `test_spending_more_than_you_hold_is_refused_even_when_the_fund_has_enough` ✅ (400 "Can't save: not enough money.", nothing saved; parametrised: fund alone ৳450 with ৳140 held while the owner holds ৳500; a fund part of ৳200 with ৳140 held; holding nothing)
- [ ] T20.2 web integration — the form shows the refusal _(not selected: the existing loop "shows the API's refusal on the form" covers any 400)_

### B21 — Fund + pocket is one entry; the shared part defaults to all held

- [x] T21.1 unit — `test_fund_and_pocket_groceries_use_all_the_buyer_holds_first` ✅ (holds ৳140, ৳450 total: shared ৳140, pocket ৳310, one entry, one receipt)
- [x] T21.2 unit — `test_the_fund_part_can_be_lowered` ✅ (holds ৳900, ৳1,000 total, fund part ৳740: pocket ৳260)
- [x] T21.3 unit — `test_a_split_at_the_edges_saves_as_fund_only_or_pocket_only` ✅ (parametrised: holds ৳600 for ৳450 → fund only; fund part ৳0 → all pocket, no `shared_from`; holds nothing → all pocket)
- [x] T21.4 unit — `test_the_cost_per_meal_counts_the_whole_of_fund_groceries` ✅ (confirmed ৳140 fund + ৳310 pocket counts ৳450)
- [x] T21.5 integration — a fund part above the total, below 0, or sent without `grocery_fund` answers 422 (parametrised) ✅
- [x] T21.6 web integration — "Grocery fund + my pocket" shows "From the grocery fund (৳)" with "Up to ৳140"; sends `with_pocket` true and `shared_part` only when filled ✅

### B22 — Two spends at once can't both pass the cap

- [x] T22.1 unit — `test_two_spends_at_once_cannot_both_pass_the_cap` ✅ (Hijam holds ৳500; two sessions spend ৳400 each at the same moment: one saved, one "not enough money")

### B23 — Expenses → Grocery fund shows the totals, the holders' cash and the month

- [x] T23.1 unit — `test_funds_show_each_holders_cash_and_the_total` ✅ (holders A to Z with role and cash; owner ৳0 counted)
- [x] T23.2 unit — `test_the_months_money_put_in_and_spends_are_listed_with_totals` ✅ (waiting money put in listed, not in the total; waiting spends listed and in the total; another month's left out)
- [x] T23.3 unit — `test_running_low_when_the_grocery_fund_holds_under_500` ✅ (parametrised: ৳499.99 yes, ৳500 no)
- [x] T23.4 integration — `GET /api/v1/funds?month=` answers the figures; a month not offered answers 400 ✅
- [x] T23.5 web integration — the tab shows the cards (In the fund with Running low, Put in, Spent), Who holds the funds, Money put in "credited to Maruf", and spends with a Waiting tag ✅
- [x] T23.6 web acceptance (`expenses-test.ts`) — the Groceries and Grocery fund tabs keep the chosen month; November's tab reads `funds?month=2026-11-01` ✅

### B24 — Home: "Grocery fund · you hold ৳140" for holders; Needs you lists money put in

- [x] T24.1 web integration — a holder's card shows "Grocery fund · you hold ৳140", I spent from the fund (to Expenses), + Money put in (opens the dialog), this month's in and out, and Details › to the Grocery fund tab ✅
- [x] T24.2 web integration — a member who holds no fund sees no card; a holder with ৳0 sees "you hold ৳0" ✅
- [x] T24.3 web acceptance (`funds-test.ts`) — a keeper's Home reads `funds` and `entries/waiting` once; a member who keeps no fund reads `funds` and no `entries/waiting` ✅
- [x] T24.4 web unit — confirming money put in from Needs you shows the new cash on the card after one `GET funds` ✅
- [ ] T24.5 backend — _(not selected: Home uses `GET /funds` (T12.4, T23.4) and `entries/waiting` (T18.2); no new endpoint)_

## Group 5 — Give money for groceries and leftover

Backend acceptance: `backend/tests/ledger/test_api.py::test_a_holder_gives_money_the_shopper_spends_it_and_hands_the_rest_back`
Web acceptance: `web/tests/acceptance/funds-test.ts` › a keeper gives grocery money and the shopper hands the leftover back

Tests that change: T23.5's "In the fund" card shows `held` (the cash the holders hold), not `total`, which now counts money with shoppers too; the MSW fund fixtures gain `held`, `with_shoppers` and `with_shoppers_total`. Approved at Gate 2, 15 Dec 2026.

### B25 — A holder gives grocery money; it moves at once, with no confirmation

- [x] T25.1 unit — `test_a_give_moves_cash_from_the_giver_to_the_shopper_at_once` ✅ (Shusil holds ৳2,000, gives Maruf ৳500: confirmed, no decider; Shusil holds ৳1,500, Maruf can spend ৳500; the fund's total stays ৳2,000)
- [x] T25.2 unit (test_models) — `test_a_give_or_handover_names_two_different_people` ✅ (the CHECK; parametrised: give, handover)
- [x] T25.3 integration — `POST /api/v1/entries/give` by a keeper answers 201 confirmed, `kind` give, the shopper as `member`, the giver as `holder`, `can_confirm` and `can_withdraw` false ✅
- [x] T25.4 integration — the same give sent again answers 200 with the saved entry, saved once ✅
- [x] T25.5 unit — `test_an_id_sent_again_with_other_details_is_refused` ✅ (409; parametrised: give, hand-back)
- [x] T25.6 integration — `POST /entries/give` with amount 0, −1 or 1.234 answers 422 (parametrised) ✅
- [x] T25.7 integration — another home's fund or shopper answers 404 (parametrised) ✅
- [x] T25.8 web integration — Give money shows "Grocery fund cash you hold ৳1,500" and "you can give up to ৳1,500"; Who is shopping lists the current members other than me, A to Z; the button reads "Give ৳500 to Maruf"; it sends id, fund_id, member_id, today's date and amount ✅
- [x] T25.9 web integration — after a give the form is empty, the figures show the funds read again once, and the next give gets a new id ✅
- [x] T25.10 web integration — the Grocery fund tab's Give for groceries shows for holders only (loop: owner, keeper, member); the you-hold card has it too ✅
- [x] T25.11 web acceptance — a member who holds no fund opening `/expenses/give` lands on the Grocery fund tab ✅
- [x] T25.13 web integration — Give money's hint gives the rules, and starts "Hijam can spend up to ৳500 on groceries." once a shopper and amount are chosen (D2; added while matching the design) ✅
- [ ] T25.12 unit (test_models) — the new kinds and `given` in their CHECKs _(not selected: `test_every_check_matches_its_enum` already checks every enum value)_

### B26 — A give is refused above the cash held, to yourself, to a past member, or by a non-holder

- [x] T26.1 unit — `test_giving_more_than_you_hold_is_refused_even_when_the_fund_has_enough` ✅ (400 "You can't give more than the cash you hold.", nothing saved; Shusil holds ৳140, the owner ৳2,000, she gives ৳500)
- [x] T26.2 unit — `test_a_give_to_yourself_or_to_someone_not_current_is_refused` ✅ (400; parametrised: herself, a member who left)
- [x] T26.3 unit — `test_a_give_by_someone_who_holds_no_grocery_fund_is_refused` ✅ (403; parametrised: a member, a keeper of the home fund only, a removed keeper)
- [x] T26.4 unit — `test_a_give_from_the_home_fund_is_refused` ✅ (400)
- [x] T26.5 unit — `test_a_give_or_hand_back_dated_in_the_future_or_before_the_first_month_is_refused` ✅ (400; parametrised: both kinds, both dates)
- [x] T26.6 unit — `test_two_gives_or_hand_backs_at_once_cannot_both_pass_the_cap` ✅ (two sessions, one saved, one refused; parametrised: give, hand-back)
- [x] T26.7 web integration — Give money shows the API's refusal (400, 403, 404, 409) and keeps what was typed (loop over cases) ✅
- [ ] T26.8 integration — `POST /entries/give` by a non-holder answers 403 _(not selected: T26.3 raises the 403 in the service; the router adds nothing)_

### B27 — The shopper spends the money given, + their pocket above it

- [x] T27.1 unit — `test_groceries_from_money_given_take_the_shoppers_given_cash` ✅ (Maruf given ৳500 spends ৳420: waiting for the owner or a manager, `shared_from` given, the grocery fund, pocket ৳0; he can spend ৳80; Shusil's held cash doesn't change)
- [x] T27.2 unit — `test_given_money_and_pocket_use_all_the_given_money_first` ✅ (given ৳500, ৳620 total: shared ৳500, pocket ৳120, one entry)
- [x] T27.3 unit — `test_spending_more_than_was_given_is_refused` ✅ (400 "Can't save: not enough money."; parametrised: ৳620 from given alone, a given part of ৳600, nothing given)
- [x] T27.4 unit — `test_rejected_or_withdrawn_given_groceries_give_the_money_back` ✅ (parametrised)
- [x] T27.5 integration — `POST /entries/groceries` with `paid_from: given` answers 201 with `shared_from` given and `fund` grocery ✅
- [x] T27.6 web integration — Paid from offers "Grocery money given (৳500)" and "Grocery money given + my pocket" (with "Up to ৳500") to a buyer with money given, beside the grocery fund options for a holder, and none for a buyer with nothing given; it sends `paid_from: given` ✅
- [x] T27.7 web unit — Paid from reads "Grocery money given" or "Grocery money given + pocket", and the source filter has Grocery money given (loop over cases) ✅
- [ ] T27.8 unit — the cost per meal counts groceries paid from given money _(not selected: `confirmed_groceries` sums every source; T21.4 covers it)_

### B28 — The shopper hands the leftover back; the holder confirms it, or says Not received

- [x] T28.1 unit — `test_a_hand_back_stays_with_the_shopper_locked_until_the_holder_confirms` ✅ (Maruf given ৳500 spent ৳420 and hands ৳80 to Shusil: waiting; ৳80 left, ৳80 handing back, ৳0 to spend; confirmed: ৳0 left and Shusil holds ৳80 more; the fund's total never changes)
- [x] T28.2 unit — `test_not_received_gives_the_money_back_to_the_shopper` ✅ (rejected `not_received`: Maruf can spend ৳80 again)
- [x] T28.3 unit — `test_only_the_receiving_holder_confirms_a_hand_back` ✅ (403; parametrised: the owner, another keeper)
- [x] T28.4 unit — `test_a_hand_back_waits_for_its_receiver_only` ✅ (`waiting_for`: Shusil sees it; the owner doesn't)
- [x] T28.5 unit — `test_handing_back_more_than_is_left_is_refused` ✅ (400 "Can't send: more than you hold."; parametrised: above what is left, a second while the first waits)
- [x] T28.6 unit — `test_a_hand_back_to_yourself_or_to_someone_who_holds_no_grocery_fund_is_refused` ✅ (400; parametrised: himself as a holder, a member, a removed keeper)
- [x] T28.7 integration — `POST /api/v1/entries/handover` answers 201 waiting: `kind` handover, `shared_from` given, the holder, `can_withdraw` true ✅
- [x] T28.8 integration — `POST /entries/handover` with amount 0, −1, 1.234 or `from: held` answers 422 (parametrised) ✅
- [x] T28.9 integration — the same hand-back sent again answers 200, saved once ✅
- [x] T28.10 integration — another home's fund or holder answers 404 (parametrised) ✅
- [x] T28.11 web integration — the hand-back dialog lists the grocery fund's holders other than me as Give it to chips, takes the amount, reads "Hand back ৳80 to Shusil", and sends id, fund_id, holder_id, `from: given`, today's date and amount ✅
- [x] T28.12 web integration — the dialog shows the API's refusal (400, 404, 409) and stays open (loop over cases) ✅
- [x] T28.13 web integration — a member's Home shows "Money given to you": "For groceries · ৳500", "From the grocery fund", Spend › to Expenses and Hand back › opening the dialog; "৳80 handing back · waiting" while it waits; no card with nothing given ✅
- [x] T28.14 web integration — my own With shoppers row has Hand back; other rows don't ✅
- [x] T28.15 web integration — Needs you lists "Maruf Hasan hands back ৳80 of grocery money" with Confirm and Reject; Reject opens with "Money not received" chosen ✅
- [x] T28.16 web unit — a hand-back sent, confirmed or rejected reads the funds on screen again once, and marks them stale otherwise ✅

### B29 — Money with shoppers on the Grocery fund tab, Give money and Home

- [x] T29.1 unit — `test_funds_show_money_with_shoppers` ✅ (rows A to Z: the month's given and latest give day, spent with waiting, left, handing back, can spend; settled this month is listed with ৳0 left; nothing this month and nothing left is not listed; another month's gives are not in Given)
- [x] T29.2 unit — `test_the_fund_total_counts_money_with_shoppers_and_running_low_reads_held` ✅ (held ৳140 + ৳500 with Maruf: total ৳640, with shoppers ৳500, running low)
- [x] T29.3 unit — `test_spent_from_the_fund_lists_spends_of_held_cash_only` ✅ (a spend of given money is not in `spent` or `spent_total`)
- [x] T29.4 web integration — the Grocery fund tab shows In the fund ৳140, With shoppers "৳500 · Maruf", the shopper row "Given for groceries, not spent" under Who holds the funds, and With shoppers: "৳500 · 11 Oct", "৳450 (waiting)", ৳50, Settled, "৳80 handing back · waiting" ✅
- [x] T29.5 web integration — the you-hold card shows "Plus ৳500 given to Maruf for shopping", and no line when nobody holds given money ✅
- [x] T29.6 web integration — Home's Grocery fund in and out lists "Given for groceries · spent ৳1,450", by Rabbi, Settled, or "৳50 left" (D5) ✅
- [x] T29.7 web integration — Give money's Money with members now lists each shopper with money left: Member, Groceries, Grocery fund, Amount ✅
- [ ] T29.8 integration — `GET /funds` answers `with_shoppers` _(not selected: T23.4 covers the endpoint; the figures are the service's, T29.1)_

## Group 6 — Handovers, the home fund and removing a holder

Backend acceptance: `backend/tests/ledger/test_api.py::test_cash_is_handed_over_and_a_holder_is_removed_only_after`
Web acceptance: `web/tests/acceptance/funds-test.ts` › a keeper hands cash to the owner, who confirms, then removes the keeper

New behaviour: B36 (Home's stat cards show the home fund, the cost per meal and the month's groceries), added to `validation.md` with this section (sketch choice 8, agreed 16 Dec 2026).

Tests that change: `HolderOut.cash` now counts cash locked in a waiting handover, and spending reads the new `can_spend`; T19.x/T21.x Paid from labels, T25.8's "Grocery fund cash you hold", T27.6 and the MSW `holder()` fixture move to `can_spend` and gain `locked`, `can_spend` and `handing_to`. The MSW member fixtures gain `still_holds`. T28.15 and T18.x press **Not received** instead of Reject on a handover; money put in keeps Reject (sketch choice 5). Home's stat-card tests change for B36. Approved at Gate 2, 16 Dec 2026. While building: T28.8 loses its `from: held` case (it waited for group 6, as its docstring said), and T26.6 gains a handover case, renamed `test_two_gives_or_handovers_at_once_cannot_both_pass_the_cap`; Phase 1c's `test_members_list_says_whose_log_in_can_be_changed`, which pins the staff list's fields, gains `still_holds`. T27.7's pinned Source filter list gains Home fund (B33). For B36 Home reads the funds and the month's meals for every role: `newHomeSetup` answers `GET /meals`; the away-days acceptance's pinned Home reads, the WarpDrive cache test's read list, and first log-in's and settings nav's default handlers gain them. Approved at the end of the phase, 16 Dec 2026: Phase 0's `test_every_check_matches_its_enum` also checks nullable enum columns (it skipped `SharedFrom | None`, so `entry.shared_from` and `entry.reject_reason` were unchecked), and the end-to-end journeys run one at a time (`workers: 1`), since side by side they timed out.

### B30 — A holder hands cash to another holder of the same fund; locked until confirmed

- [x] T30.1 unit — `test_a_handover_stays_with_the_giver_locked_until_the_receiver_confirms` ✅ (Shusil holds ৳1,000 of the grocery fund (home fund cash needs B31), hands ৳1,000 to Rabbi: waiting; Shusil's cash ৳1,000, locked ৳1,000, can spend ৳0; Rabbi ৳0; confirmed: Shusil ৳0, Rabbi ৳1,000; the fund's total stays ৳1,000 throughout)
- [x] T30.2 unit — `test_not_received_releases_a_handover_to_the_giver` ✅ (rejected `not_received`: Shusil can spend ৳1,000 again)
- [x] T30.3 unit — `test_handing_over_more_than_you_can_spend_is_refused` ✅ (400 "Can't send: more than you hold."; parametrised: above the cash held, a second while the first waits, someone who holds nothing)
- [x] T30.4 unit — `test_only_the_receiving_holder_confirms_a_handover` ✅ (403 for the owner when it goes to a manager; `waiting_for` lists it for the receiver only)
- [x] T30.5 unit — `test_a_handover_photo_is_a_ready_receipt_used_once` ✅ (400 not uploaded or already on another entry; 404 another home's file)
- [x] T30.6 unit — `test_two_gives_or_handovers_at_once_cannot_both_pass_the_cap` ✅ (group 5's T26.6 gains a handover case and its new name; two sessions: one saved, one refused)
- [x] T30.7 integration — `POST /entries/handover` with `from: held` answers 201 waiting: `kind` handover, `shared_from` held, `to_fund` null, the receiver as `holder`, `can_withdraw` true, with the photo ✅
- [x] T30.8 integration — the same handover sent again answers 200, saved once; with other details 409 ✅
- [x] T30.9 integration — `POST /entries/handover` with `to_fund_id` and `from: given`, or into the same fund, answers 422 (parametrised) ✅
- [x] T30.10 unit (test_models) — `test_to_fund_is_for_handovers_to_another_fund` ✅ (the CHECK; parametrised: on a grocery entry, the same fund)
- [x] T30.11 web integration — Hand over cash shows Which fund (the funds I hold), Give it to (that fund's other holders), "You hold ৳1,000 of this fund" and "Send to Rabbi to confirm"; it sends id, fund_id, holder_id, `from: held`, today's date, amount and the photo id ✅
- [x] T30.12 web integration — an amount above what I can spend shows "You hold only ৳140 of the grocery fund, so you can't hand over more." and the button reads "Can't send: more than you hold" (disabled) ✅
- [x] T30.13 web integration — Hand over cash shows the API's refusal (400, 404, 409) and keeps what was typed (loop over cases) ✅
- [x] T30.14 web integration — − and + change the amount by ৳50, and the amount can be typed ✅
- [x] T30.15 web integration — the Grocery fund tab's Hand over cash shows for holders of either fund only (loop: keeper, home fund keeper, member); a holder's row reads "Fund keeper · handing ৳1,000 to Rabbi, waiting" ✅
- [x] T30.16 web acceptance — a member who holds no fund opening `/expenses/handover` lands on the Grocery fund tab ✅
- [x] T30.18 web integration — Give money counts only the cash I can spend: holding ৳1,500 with ৳1,000 locked reads "Grocery fund cash you hold ৳500" and "you can give up to ৳500" _(added while building, 16 Dec 2026: the approved move of T25.8 to `can_spend` needed its own red test)_ ✅
- [ ] T30.17 unit — a handover changes nothing in the cost per meal _(not selected: `confirmed_groceries` reads groceries only; T21.4 covers it)_

### B31 — The owner or a manager moves cash between the funds

- [x] T31.1 unit — `test_moving_cash_to_another_holder_of_the_other_fund_waits_for_them` ✅ (Rabbi holds ৳2,000 of the grocery fund, moves ৳300 to Hijam in the home fund: waiting, the grocery total ৳2,000; confirmed: grocery ৳1,700, home ৳300, Hijam holds ৳300 of the home fund)
- [x] T31.2 unit — `test_moving_cash_to_yourself_between_funds_is_saved_confirmed` ✅ (no decider; Rabbi holds ৳1,700 of the grocery fund and ৳300 of the home fund at once)
- [x] T31.3 unit — `test_a_handover_to_yourself_in_one_fund_or_to_a_non_holder_is_refused` ✅ (400; parametrised: herself in one fund, a member, a keeper of the other fund only, a removed keeper, into the home fund to a grocery keeper: "Shusil doesn't hold the home fund.")
- [x] T31.4 integration — `POST /entries/handover` with `to_fund_id` by a keeper or a member answers 403 (parametrised) ✅
- [x] T31.5 integration — `POST /entries/handover` with `to_fund_id` by the owner to themselves answers 201 confirmed with `to_fund` home ✅
- [x] T31.6 web integration — for the owner, Where it goes offers Same fund and "To the home fund"; between funds, Give it to lists the home fund's holders with me; to myself the button reads "Move ৳300 to the home fund"; it sends `to_fund_id` ✅
- [x] T31.7 web integration — a keeper sees no Where it goes ✅
- [x] T31.8 web unit — Needs you's words: "Hijam Shusil hands over ৳1,000 of the home fund", "Rabbi Hasan moves ৳300 from the grocery fund to the home fund", and the hand-back (loop over cases) ✅

### B32 — Removing a holder is refused while they still hold money

- [x] T32.1 unit — `test_still_holds_counts_cash_given_money_and_money_waiting_for_them` ✅ (parametrised: held cash, cash locked in a handover, money given left, a hand-back waiting, money put in waiting for them, a handover waiting for them; ৳0 once all are settled)
- [x] T32.2 unit — `test_ending_a_keeper_who_still_holds_is_refused` ✅ (400 "Shusil still holds ৳1,000.50. They hand it over first.", paisa shown only when there are any; the link stays open; after the handover is confirmed, ending works)
- [x] T32.3 integration — `PUT /members/{id}/role` to member answers 400 with the message while the manager still holds money; 200 after (in `tests/ledger/test_api.py`, beside the `funds` fixture) ✅
- [x] T32.4 integration — `POST /members/{id}/deactivate` answers 400 with the message while the member still holds money (parametrised: a keeper's cash, a shopper's money given); nothing changes (in `tests/ledger/test_api.py`) ✅
- [x] T32.5 integration — `GET /members` answers `still_holds` for each member ✅
- [x] T32.6 web integration — the deactivate dialog for a member who still holds shows "Maruf still holds ৳500." and "They hand it over first; you can deactivate them once it is confirmed.", and the button reads "Deactivate after the handover" (disabled); with ৳0 it is as before ✅
- [x] T32.7 web integration — Remove manager shows the API's refusal next to the button ✅
- [x] T32.8 web integration — a keeper chip reads "✓ Hijam Shusil · holds ৳140" and can't be pressed while they still hold; with ৳0 it can be ✅
- [ ] T32.9 web integration — Settings → Funds shows the API's refusal on Save _(not selected: the B15 refusal test covers the same 400 path)_

### B33 — A holder spends from the home fund cash they hold

- [x] T33.1 unit — `test_groceries_from_the_home_fund_take_the_buyers_home_fund_cash` ✅ (Rabbi holds ৳300 of the home fund, spends ৳200: `shared_from` held, the home fund, saved confirmed; he can spend ৳100; his grocery fund cash doesn't change)
- [x] T33.2 unit — `test_home_fund_and_pocket_use_all_the_home_fund_cash_first` ✅ (৳300 held, ৳500 total: shared ৳300, pocket ৳200)
- [x] T33.3 unit — `test_spending_more_home_fund_cash_than_you_hold_is_refused` ✅ (400 "Can't save: not enough money."; parametrised: alone above it, a member who holds none)
- [x] T33.4 unit — `test_home_fund_groceries_count_toward_the_cost_per_meal` ✅ (confirmed: in the month's `confirmed_groceries`)
- [x] T33.5 integration — `POST /entries/groceries` with `paid_from: home_fund` answers 201 with `fund` home ✅
- [x] T33.6 web integration — Paid from offers "Home fund (৳300)" and "Home fund + my pocket" to a buyer who can spend home fund cash, none to one who can't; it sends `paid_from: home_fund` ✅
- [x] T33.7 web unit — Paid from reads "Home fund" or "Home fund + pocket", and the source filter has Home fund (loop over cases) ✅

### B34 — Home: "Home fund · you hold"; Needs you lists handovers waiting for me

- [x] T34.1 integration — `GET /funds` answers each holder's `cash`, `locked`, `can_spend` and `handing_to` ✅
- [x] T34.2 web integration — a home fund keeper's Home shows "Home fund · you hold ৳1,000", All holders ›, Hand over cash (to `/expenses/handover?fund=home`), and while one waits "Handing to Rabbi · waiting" with "It stays with you, locked, until Rabbi confirms it."; no card for someone who doesn't hold the home fund ✅
- [x] T34.3 web integration — Needs you lists a handover waiting for me with Confirm and Not received; Not received opens the reject dialog with "Money not received" chosen ✅
- [ ] T34.4 web unit — a handover sent, confirmed or rejected reads the funds on screen again once, and marks them stale otherwise _(deselected while building, 16 Dec 2026: T28.16 already covers it; `handOver`, `confirm` and `reject` read the funds alike for every handover, held cash or a hand-back, so a second test would repeat it)_
- [x] T34.5 web acceptance — a home fund keeper (a member) sees handovers waiting for them on Needs you _(selected while building, 16 Dec 2026: Home reading what waits for a home fund keeper needed a red test)_ ✅

### B35 — group 6: another home's funds and members (404)

- [x] T35.1 integration — `POST /entries/handover` with another home's fund, `to_fund_id` or receiver answers 404 (parametrised) ✅
- [ ] T35.2 integration — `POST /entries/groceries` with `paid_from: home_fund` never takes another home's cash _(not selected: the fund is looked up from the recorder's home; T33.1 shows the right fund)_

### B36 — Home's stat cards: home fund, cost per meal, groceries

- [x] T36.1 web integration — Home shows the home fund's total ("Home fund ৳300"), the cost per meal ("৳97.48 · 107 meals") and the month's groceries ("৳10,430"), as the API answers them ✅
- [x] T36.2 web integration — with no groceries yet, the cost per meal keeps "—" and "Shows after the first groceries" ✅
- [ ] T36.3 unit — the figures themselves _(not selected: `GET /funds` and `GET /meals` already test them, B5 and B23)_

## Group 7 — No second read after saving

Backend acceptance: `backend/tests/ledger/test_api.py::test_saving_confirmed_groceries_answers_the_months_new_total`
Web acceptance: `web/tests/acceptance/groceries-test.ts` › the owner saves groceries and the total changes with no second read

Tests that change: T2.4 (`a confirmed save reads the month again and marks the meal month stale`, `web/tests/unit/services/entries-test.ts`) is rewritten as T37.4: a confirmed save no longer reads the month (approved at the group 7 sketch, 16 Dec 2026). The answer gains `month_total`, a new field, so no other test changes.

### B37 — Saving and confirming groceries answer the month's new total; no second read

- [x] T37.1 unit — `test_saving_groceries_answers_their_months_confirmed_total` ✅ (parametrised: ৳300 already confirmed in November; the owner saves ৳500, confirmed → ৳800; Maruf saves ৳500, waiting → ৳300; the owner's save sent again → ৳800)
- [x] T37.2 unit — `test_confirming_groceries_answers_the_new_total_of_their_month` ✅ (৳300 confirmed on 31 Oct and ৳1,000 on 1 Nov; Maruf's ৳450 dated 31 Oct, confirmed on 21 Nov → ৳750, October's, not November's)
- [ ] T37.3 unit — confirming money put in answers no `month_total` _(not selected: nothing reads it on other kinds; the field's default is none)_
- [x] T37.4 web unit — `a confirmed save shows the entry and the answer's total with no second read` ✅ (the month lists it first with the answer's `month_total`; Meals and the month are read again only when next shown; replaces T2.4)
- [x] T37.5 web unit — `confirming an entry of the month on screen sets its total from the answer, with no second read` ✅
- [ ] T37.6 web unit — a confirmed save dated in another month leaves the month on screen and makes that month read again when next opened _(not selected: `showSaved` is the code a waiting save already uses, pinned by "a waiting save dated in another month …")_
- [ ] T37.7 integration — `POST /entries/groceries` and `/confirm` answer `month_total` _(not selected: the backend acceptance test calls both endpoints and checks it)_
- [ ] T37.8 — 422, 403 and 404 _(not selected: no new endpoint or input; the existing tests of both endpoints stand)_

## Group 8 — Items with prices

Backend acceptance: `backend/tests/ledger/test_api.py::test_groceries_saved_as_priced_items_count_their_sum`
Web acceptance: `web/tests/acceptance/groceries-test.ts` › a member adds groceries as three priced items

Tests that change: none. `GroceryIn.amount` and `items` become optional (sent together, or `lines` instead), so the bodies existing tests send stay valid; `EntryOut` gains `lines`, a new field.

### B38 — Groceries as 1–50 priced items; the amount is their sum

- [x] T38.1 unit — `test_groceries_as_priced_items_are_saved_with_their_sum` ✅ (Maruf: Rice ৳300, Oil ৳180.50, Chicken ৳420: amount and pocket part ৳900.50, the items in that order, no note)
- [x] T38.2 unit — `test_a_split_of_priced_items_uses_their_sum` ✅ (Maruf holds ৳500 of the grocery fund; items of ৳900, grocery fund + his pocket: shared ৳500, pocket ৳400)
- [x] T38.3 unit — `test_priced_items_sent_again_answer_the_saved_entry_unless_they_differ` ✅ (parametrised: the same items → the saved entry, saved once; other items of the same total → 409)
- [x] T38.4 unit — `test_a_months_and_the_waiting_entries_carry_their_items` ✅ (parametrised: `month_entries`, `waiting_for`)
- [x] T38.5 unit (test_models) — `test_an_item_has_a_name_a_price_above_0_and_its_own_place` ✅ (the CHECKs and UNIQUE; parametrised: price 0, a blank name, two items in one place)
- [x] T38.6 integration — `POST /entries/groceries` `test_bad_priced_items_answer_422_and_save_nothing` ✅ (parametrised: both forms, neither, no items, an item without a price, a price of 0, a blank name, 51 items)
- [ ] T38.7 integration — another home's entry or 403 _(not selected: no new lookup or role; the existing tests of the endpoint stand)_

### B39 — The form's running sum; rows and Needs you name the items

- [x] T39.1 web unit — `linesSum adds the prices to the paisa` ✅: none → "0.00", "300" + "180.50" + "420" → "900.50", a blank or unreadable price adds nothing (loop over cases)
- [x] T39.2 web unit — `itemsText names an entry's items` and `Needs you's words name priced items` ✅: the note, or the items' names joined ("Rice, Oil, Chicken"); Needs you's `waitingText` uses it (loop over cases)
- [x] T39.3 web integration — `+ Add item turns the amount into the running sum of the items` ✅: + Add item adds a Name and a Price; while lines exist Items is hidden and Amount is read-only, showing their running sum; × removes a line, and removing the last brings Amount and Items back
- [x] T39.4 web integration — `saving with items sends them in order, and no amount or items text` ✅: saving with lines sends `lines` (name and price, in order) and no `amount` or `items`
- [x] T39.5 web integration — `a row with priced items names them` ✅: an Expenses row with items reads "Rice, Oil, Chicken"
- [ ] T39.6 web integration — the API's 422 for an item shows by the form _(not selected: the form's existing refusal test covers every 422 the same way)_
- [x] T39.7 web integration — `a spend of priced items names them` (Funds page) and `Home's in and out names a spend's priced items` ✅ _(added after group 8, 16 Dec 2026: both still showed the note, empty for priced items)_

## Group 9 — The entry page, editing and deleting

Backend acceptance: `backend/tests/ledger/test_api.py::test_a_waiting_entry_is_edited_then_deleted_and_its_history_keeps_both`
Web acceptance: `web/tests/acceptance/entry-test.ts` › a member opens their waiting entry, edits it and deletes it

Tests that change: T7.9 (a row's Open opens its receipt) becomes T40.9: Open opens the entry page, and the receipt opens from there. The MSW `entry()` fixture gains `delete_reason`, `delete_note`, `can_edit`, `can_delete`, `history` and `spendable`. `GroceryIn` is split into `GroceryFields` plus `id` and `member_id`, so the bodies existing tests send stay valid. `test_every_check_matches_its_enum` picks up `DeleteReason` and `EntryStatus.DELETED` with no edit. Agreed at the group 9 sketch (16 Dec 2026): the design's own header, an Open receipt box, an optional reason on an edit, a shorter side note, `history` on single-entry answers, `spendable` and `month_total` on the answers that need them.

### B40 — Anyone in the home opens an entry: its facts, status and history

- [x] T40.1 unit — `test_an_entry_is_read_with_its_items_status_and_history` (Maruf's priced items, rejected by Hijam with "Amount doesn't match" and a note: lines in order, the reject reason and note; history latest first: Rejected by Hijam with reason and note, then Created by Maruf) ✅
- [x] T40.2 unit — `test_decisions_answer_the_entry_with_its_history` (parametrised: confirm, reject, withdraw; each answer's history starts with that decision; a month's list answers `history` null) ✅
- [x] T40.3 integration — `GET /api/v1/entries/{id}` answers any member of the home the entry with `history`; `can_edit` and `can_delete` are false for a member looking at another's entry ✅
- [x] T40.4 web integration — the entry page shows "Grocery entry · October", the items as its title, the amount, "12 Oct 2026 · bought by Maruf · paid from their pocket", the priced items each with its price (or the description), Open receipt, and the status with its reason and note ✅
- [x] T40.5 web integration — History lists When, Who, Change and Reason: Created; Edited "Amount ৳1,420 → ৳1,240" with "typo"; Rejected "Amount doesn't match" with its note ✅
- [x] T40.6 web unit — `historyText` writes each change: amount, date, items, priced items ("Rice ৳300, Oil ৳180 → Rice ৳300, Oil ৳200"), "Receipt replaced", Paid from ("My pocket → Grocery fund + pocket"), the shared part (loop over cases) ✅
- [x] T40.7 web integration — the page shows Edit when `can_edit`, Delete when `can_delete`, Confirm and Reject when `can_confirm`, Withdraw when `can_withdraw`, and none otherwise (loop over cases) ✅
- [x] T40.8 web unit — opening an entry always reads it from the API; confirming, rejecting or withdrawing it on the page shows the answer, history included, with no second read ✅
- [x] T40.9 web integration — an Expenses row's Open goes to the entry page (replaces T7.9); Needs you's entry rows have Details › ✅
- [x] T40.10 web acceptance — an entry that answers 404 lands on Expenses ✅
- [ ] T40.11 unit — a deleted entry is still read with its history _(not selected: the backend acceptance test reads it after the delete)_

### B41 — The sender, the owner or a manager edits waiting groceries

- [x] T41.1 unit — `test_the_sender_edits_their_waiting_groceries_and_history_keeps_old_and_new` (Maruf's ৳450 "Rice, oil" becomes priced items Rice ৳300 and Oil ৳200, same receipt, reason "typo": still waiting, amount ৳500, items replaced, no note; one `change_log` update holding the old and new amount, items and lines, with the reason) ✅
- [x] T41.2 unit — `test_the_owner_or_a_manager_edits_a_members_waiting_groceries` (parametrised: owner, manager; still waiting, the buyer unchanged) ✅
- [x] T41.3 unit — `test_an_edit_checks_the_cap_without_counting_the_entry_itself` (Shusil holds ৳500, with ৳450 of fund groceries waiting: edited to ৳500 from the fund it saves; ৳501 is 400 "Can't save: not enough money." and nothing changes) ✅
- [x] T41.4 unit — `test_spendable_is_what_the_buyer_can_spend_not_counting_this_entry` (the same entry: `spendable.grocery_fund` ৳500; null when the viewer can't edit) ✅
- [x] T41.5 unit — `test_an_edit_that_changes_nothing_records_no_history` (a retried PUT) ✅
- [x] T41.6 unit — `test_an_edit_refuses_a_bad_date_or_receipt` (400; parametrised: after today, before the first month, a receipt already on another entry) ✅
- [x] T41.7 unit — `test_a_member_editing_anothers_entry_is_refused` (403) ✅
- [x] T41.8 unit — `test_editing_an_entry_not_waiting_or_not_groceries_is_refused` (409; parametrised: confirmed, rejected, withdrawn, money put in) ✅
- [x] T41.9 integration — `PUT /api/v1/entries/{id}` answers 200 still waiting, with `history` and `spendable`; an amount with items and priced items too answers 422 ✅
- [x] T41.10 web integration — Edit opens the form filled from the entry (date, amount and items or the priced items, Paid from, the shared part) with no Bought by, an optional "Why", and "Save changes"; it sends a PUT with no `id` or `member_id` ✅
- [x] T41.11 web integration — editing fund groceries offers Paid from from `spendable` ("Grocery fund (৳500)") ✅
- [x] T41.12 web integration — the edit form shows the API's refusal (400, 403, 409, 422) and stays open (loop over cases) ✅
- [x] T41.13 web unit — an edit puts the entry back in the month on screen at its place, or, moved to another month, takes it out and that month is read again when next opened; the page shows the answer; no second read ✅
- [x] T41.14 web unit — `paidFromValue` turns an entry into the form's Paid from (pocket, grocery_fund, grocery_fund+pocket, given, home_fund+pocket; loop over cases) ✅

### B42 — Groceries are deleted with a reason; they leave every total

- [x] T42.1 unit — `test_the_sender_deletes_their_waiting_groceries_with_a_reason` (deleted, "entered_twice" and a note, `decided_by` and `decided_at`; a `change_log` delete row with the old status, the reason and the note) ✅
- [x] T42.2 unit — `test_the_owner_or_a_manager_deletes_groceries_whatever_their_status` (parametrised: waiting, confirmed, rejected, withdrawn; a confirmed entry's confirmer stays in its history; found while building: deleting a rejected entry moves its reject reason and note to the history, as CHECK `rejected` allows a reason only on a rejected row) ✅
- [x] T42.3 unit — `test_a_deleted_entry_leaves_the_months_list_and_total` (৳500 confirmed then deleted: not in `month_entries`; the month's confirmed groceries ৳0; the answer's `month_total` ৳0) ✅
- [x] T42.4 unit — `test_deleted_fund_groceries_give_the_cash_back` (pins it; parametrised: held cash, money given) ✅
- [x] T42.5 unit — `test_a_member_deleting_anothers_or_a_decided_entry_is_refused` (403; parametrised: another's waiting entry, their own confirmed or rejected one) ✅
- [x] T42.6 unit — `test_a_deleted_entry_is_never_decided_edited_or_deleted_again` (409; parametrised: confirm, reject, withdraw, edit, delete; and deleting money put in is 409) ✅
- [x] T42.7 unit (test_models) — `test_a_delete_reason_goes_with_the_deleted_status_only` (the CHECKs; parametrised: deleted with no reason, a reason on a waiting entry, a 201-character note) ✅
- [x] T42.8 integration — `POST /api/v1/entries/{id}/delete` answers 200 deleted with `month_total` and `history`; no reason, or a 201-character note, answers 422 ✅
- [x] T42.9 web integration — the delete dialog offers Entered twice, Wrong amount, Wrong date and Other, a note, and "It leaves every total. Its history keeps it."; Delete sends the reason and note; Cancel sends nothing; the API's refusal (403, 404, 409) shows and the dialog stays open (loop over cases) ✅
- [x] T42.10 web unit — a delete takes the entry out of the month on screen and out of Needs you, sets the total from the answer, marks Meals stale, and shows the deleted entry on the page; no second read ✅
- [x] T42.11 web integration — a deleted entry's status reads "Deleted · Entered twice" with its note ✅
- [ ] T42.12 integration — 403 through the router _(not selected: the service raises it, T42.5; the router adds nothing)_

### B35 — group 9: another home's entries (404)

- [x] T35.3 integration — reading, editing or deleting another home's entry, or an unknown id, answers 404 and changes nothing (parametrised) ✅

## Group 10 — Home: quick add and Your entries

Backend acceptance: `backend/tests/ledger/test_api.py::test_my_rejected_and_deleted_entries_are_my_updates`
Web acceptance: `web/tests/acceptance/groceries-test.ts` › a member adds groceries from Home and later sees them rejected on Home

Tests that change: `newHomeSetup` (`tests/helpers/accounts.ts`) also answers `GET /entries/updates` with `[]`, as Home now reads it for every role. For the same reason (found while building): `first-log-in-test.ts` and `settings-nav-test.ts`, which set up Home without `newHomeSetup`, gain `entryUpdatesApi()`; the Home request lists in `away-days-test.ts` and `cache-test.ts` gain `entries/updates` (read fresh on every Home visit, like `entries/waiting`). Agreed at the group 10 sketch (17 Dec 2026): "my entries" are the ones I sent; the 30 days count back from now; Details › on grocery rows only; the members are read when the dialog opens (corrected while building, 17 Dec 2026: only for the owner and managers, as only they get Bought by in the form; Expenses reads them for a grocery fund holder's Who gave it, a different rule, so nothing is shared); the right column is Needs you → Your entries → Quick actions.

### B43 — Home's Quick actions → Add groceries opens the form in a dialog

- [x] T43.1 web integration — Quick actions shows **Add groceries**; it opens the Add groceries dialog; the owner or a manager gets Bought by from the members read on opening; a member, a grocery fund holder too, gets none and nothing is read (loop over cases) ✅
- [x] T43.2 web integration — saving sends the POST and closes the dialog; a refusal (400) shows in it and it stays open ✅
- [ ] T43.3 web unit — `choosesBuyer` _(dropped while building: Bought by is the form's own rule, owner and managers only, so there is no shared rule to extract; T43.1 covers who gets it)_
- [x] T43.4 web acceptance — the owner adds confirmed groceries from Home: the Groceries and Cost per meal stat cards show the month as `GET /meals` answers it again (read once) ✅
- [ ] T43.5 web unit — saving from Home reads the meals month again only when stale _(not selected: T43.4 and the web acceptance test count the `/meals` reads)_

### B44 — Your entries: my entries someone else rejected or deleted in 30 days

- [x] T44.1 unit — `test_my_entries_someone_else_rejected_or_deleted_are_my_updates_latest_first` (Maruf's three entries: rejected by Hijam on 21 Nov, deleted by Rabbi two days later, one still waiting: the deleted one, then the rejected one, each with `decided_by`, reason and note) ✅
- [x] T44.2 unit — `test_updates_leave_out_my_own_decisions_and_others_entries` (parametrised: my own waiting entry I deleted; Shusil's entry Hijam rejected; my withdrawn entry; my confirmed entry) ✅
- [x] T44.3 unit — `test_updates_go_back_30_days` (parametrised: rejected 30 days ago is listed; 30 days and 1 minute ago is not) ✅
- [ ] T44.4 integration — `GET /api/v1/entries/updates` answers 200 `list[EntryOut]` _(not selected: the backend acceptance test calls it through the router as a member, including the path's order before `/entries/{entry_id}`; it takes no input, so no 422)_
- [x] T44.5 web integration — Your entries lists "Rabbi rejected your groceries ৳450 · Amount doesn't match" with its note, and "Rabbi deleted your groceries ৳450 · Entered twice"; grocery rows have **Details ›** to `/expenses/entries/:id`, a money-put-in row none; no card when there are none ✅
- [x] T44.6 web unit — `updateText` writes each kind: groceries, money put in, a handover, a hand-back; rejected or deleted (loop over cases) ✅
- [x] T44.7 web unit — `readUpdates` always reads from the API: a second call reads again ✅

### B35 — group 10: another home (404 scoping)

- [x] T35.4 integration — my entries in another home are never among this home's updates (Rabbi's groceries rejected by Karim in Old Fort, his second home: `GET /entries/updates` with Our Flat's `X-Colivo-Home` leaves them out, with Old Fort's lists them) ✅

## Group 11 — Fixes, the entry page and I put in

Backend acceptance: `backend/tests/ledger/test_api.py::test_what_others_recorded_for_me_is_on_my_updates_and_my_put_in`
Web acceptance: `web/tests/acceptance/entry-test.ts` › the owner adds groceries for Maruf; Maruf sees them on Your entries, opens them, sees the receipt and goes back to Expenses

The backend acceptance test: GIVEN Rabbi records ৳450 of groceries bought by Maruf, Shusil (a grocery fund keeper) records ৳1,000 Maruf gave her, and Maruf puts ৳200 in to Rabbi (waiting); WHEN Maruf reads `GET /entries/updates` and `GET /funds`; THEN his updates are Shusil's money put in, then Rabbi's groceries, without his own ৳200, and the grocery fund's `put_in_by` has Maruf with ৳1,000 confirmed and ৳200 waiting.

Tests that change (approved at the group 11 sketch, 20 Dec 2026): `groceries-page-test.gts:153` and `e2e/groceries-and-funds.spec.ts:208,240` select the row's items link instead of `[data-test-open-entry]` (B46); `entry-test.ts:85` opens the entry the same way, and its delete steps (lines 103–111) land on Expenses at the entry's month with the row gone (B49); `delete-dialog-test.gts:69`'s `closed === 1` becomes `deleted === 1` (B49). The MSW fund builders gain `put_in_by: []` and the entry builders `receipt_url: null, receipt_type: null`, as the regenerated types require. Agreed at the sketch: B47's link and type come in the entry's own answer (`EntryOut.receipt_url`, `receipt_type`), not from the file link endpoint; the picture is `object-contain`; the delete dialog gains `@onDeleted`.

### B45 — Item lines keep the cursor while typing

- [x] T45.1 web integration — typing "Rice" and "300" into an item line character by character (`typeIn`) keeps the same name and price fields focused, with the full text (a regression test: it failed after the first character) ✅

### B46 — A click on an Expenses row opens its entry; no Open column

- [x] T46.1 web acceptance — on Expenses, a click on a row (away from its buttons) opens `/expenses/entries/:id` ✅
- [x] T46.2 web acceptance — a click on the row's own Withdraw withdraws it and stays on Expenses (the `onOwnControl` guard) ✅
- [x] T46.3 web integration — the row's items are a link to `/expenses/entries/:id`, and the row has no Open link (replaces the assertion at `groceries-page-test.gts:153`) ✅

### B47 — The entry page shows the receipt as a picture

- [x] T47.1 unit — `test_an_entrys_own_answer_carries_its_receipts_link_and_type` (a JPEG receipt: `receipt_url` set, `receipt_type` `image/jpeg`) ✅
- [x] T47.2 unit — `test_entry_lists_carry_no_receipt_link` (the month's entries and the waiting list: `receipt_url` and `receipt_type` null) ✅
- [ ] T47.3 integration — `GET /api/v1/entries/{id}` answers `receipt_url` _(not selected: no router change; T47.1 covers it and B40's tests call the endpoint)_
- [x] T47.4 web integration — the receipt box shows an `image/*` receipt as an `<img>` with the API's URL, and a PDF as a "PDF" tile (loop over cases) ✅
- [x] T47.5 web integration — a click on the picture opens the receipt in a new tab from a fresh link, as T7's Open receipt test does ✅

### B48 — "‹ Expenses" goes back to the entry's month

- [x] T48.1 web integration — for an entry dated 12 Oct, "‹ Expenses" links to `/expenses?month=2026-10-01` ✅

### B49 — A delete goes to Expenses

- [x] T49.1 web integration — the delete dialog calls `@onDeleted` after a successful delete, not `@onClose` (the changed test) ✅
- [x] T49.2 web acceptance — after Delete on the entry page, the URL is `/expenses?month=2026-11-01` and the row is gone (the changed `entry-test.ts` steps) ✅
- [ ] T49.3 web integration — a refused delete stays in the dialog _(not selected: `delete-dialog-test.gts`'s refusal case already covers it)_

### B50 — Your entries: what someone else recorded for me

- [x] T50.1 unit — `test_groceries_and_money_put_in_someone_else_recorded_for_me_are_my_updates` (Rabbi's groceries for Maruf on 21 Nov, Shusil's record of Maruf's ৳1,000 on 22 Nov, and Hijam's rejection of Maruf's own entry on 21 Nov at noon: latest first, by `created_at` for the recorded and `decided_at` for the rejected) ✅
- [x] T50.2 unit — `test_my_updates_leave_out_what_was_not_recorded_for_me` (parametrised: groceries I recorded myself; Rabbi's groceries for Shusil; money given to me; a handover to me) ✅
- [x] T50.3 unit — `test_recorded_for_me_goes_back_30_days` (parametrised: created 30 days ago is listed; 30 days and 1 minute ago is not) ✅
- [x] T50.4 unit — `test_an_entry_recorded_for_me_and_deleted_by_someone_else_reads_as_deleted` (Rabbi records Maruf's groceries, Hijam deletes them: one row, deleted, decided by Hijam) ✅
- [ ] T50.5 integration — `GET /api/v1/entries/updates` _(not selected: the endpoint is unchanged; the acceptance test calls it, and T44.4's reason stands)_
- [x] T50.6 web unit — `updateText` writes "Rabbi added groceries for you ৳450" and "Shusil recorded ৳1,000 you put in the grocery fund", waiting or confirmed (loop over cases) ✅
- [ ] T50.7 web integration — Your entries rows _(not selected: `your-entries.gts` doesn't change; T44.5 covers rows and Details ›, and the web acceptance test shows an added row)_

### B51 — Home's I put in

- [x] T51.1 unit — `test_put_in_by_is_each_members_confirmed_and_waiting_money_put_in_this_month` (Maruf ৳1,000 confirmed and ৳200 waiting, Shusil ৳500 confirmed; A to Z) ✅ _(replaced by T58.1 and T58.2 in group 13)_
- [x] T51.2 unit — `test_put_in_by_leaves_out_rejected_withdrawn_and_other_months` (parametrised) ✅ _(replaced by T58.3 in group 13)_
- [ ] T51.3 unit — the home fund's `put_in_by` _(not selected: nothing is put in the home fund in Phase 4)_
- [ ] T51.4 integration — `GET /api/v1/funds` answers `put_in_by` _(not selected: the acceptance test reads it through the router)_
- [x] T51.5 web integration — I put in shows my row's confirmed amount ("৳1,000") with "Grocery fund · December · ৳200 waiting"; with nothing waiting "Grocery fund · December"; with no row ৳0; the owner sees it too (loop over cases) ✅

### B35 — group 11: another home (404 scoping)

- [x] T35.5 integration — groceries Karim records for Rabbi in Old Fort never show in Our Flat's updates or `put_in_by`; with Old Fort's `X-Colivo-Home` they do ✅

## Group 12 — Keepers, whose money and the Funds name

Backend acceptance: `backend/tests/ledger/test_api.py::test_a_manager_chooses_a_keeper_who_confirms_money_put_in_for_another_member`
Web acceptance: `web/tests/acceptance/funds-test.ts` › a manager makes Maruf a keeper, then puts Shusil's money in to him (Hijam does both steps: the web test people are Rabbi, Hijam, Maruf and Shusil)

The backend acceptance test: GIVEN Hijam (manager), Maruf and Babu (members) and Shusil; WHEN Hijam sets Shusil as the grocery fund's keeper, Maruf records ৳500 of Babu's money that Shusil got, and Shusil confirms it; THEN the grocery fund's holders start with Shusil, Shusil holds ৳500, and `put_in_by` has Babu with ৳500 confirmed. The web acceptance test doesn't check the holders' order: in MSW it is the mock's; T53.1 proves it.

Tests that change (approved at Gate 2, 20 Dec 2026):

1. `test_api.py` T15.1: the manager case goes; a member only (403). It is T52.2.
2. `test_api.py:1640` T17.3 (`…someone_else_gave_another_answers_403`): replaced by T54.2.
3. `test_service.py:1594` (`test_funds_show_each_holders_cash_and_the_total`): the holders are Shusil (keeper), then Hijam and Rabbi, not A to Z. Found while building (20 Dec 2026), the same change, reported to the user: groups 4 and 5's acceptance tests (`test_money_put_in_is_confirmed_by_its_holder_who_then_spends_it_on_groceries`, `test_a_holder_gives_money_the_shopper_spends_it_and_hands_the_rest_back`) list the keeper first.
4. `put-money-in-test.gts:44` (T16.9): "there is no Who gave it" goes; Whose money is T54.4.
5. `put-money-in-test.gts:99` (T17.4): rewritten as T54.4; Whose money is for everyone.
6. `funds-page-test.gts` T23.5 and T29.4: the first card reads Grocery fund.
7. `app-shell-test.gts:121`: the settings nav reads Funds (T55.2).
8. Acceptance and cache tests where a plain member opens Expenses answer `GET members` (MSW fails a request with no handler). Done in one place while building (20 Dec 2026): `newHomeSetup` answers `GET members` with only Rabbi, as it answers `funds` since group 4, so the 11 tests that open Expenses keep working unchanged. Found while building, the same change as 5, reported to the user: `choose-home-test.ts` › … lists that home's members in Who gave it, and `funds-test.ts` › … chooses who gave money put in from Home's card, read Whose money, me first.
9. Wording only: T13.6's name "a manager or member sees…" reads "someone who can't change keepers…" (the component takes `@canChange`); "Grocery fund tab" in test names and comments reads "Funds tab".

### B52 — The owner and every manager choose fund keepers

- [x] T52.1 integration — `PUT /api/v1/funds/{fund_id}/keepers` by a manager answers 200 with the fund and its keepers ✅
- [x] T52.2 integration — the same by a member answers 403 (T15.1 changed) ✅
- [ ] T52.3 unit — a manager removing a keeper who still holds is refused _(not selected: B32's test covers the rule; who removes doesn't change it)_
- [ ] T52.4 web integration — chips and Save by role _(not selected: the component takes `@canChange`; T13.4 and T13.6 cover both states)_
- [x] T52.5 web acceptance — a manager opening Settings → Funds sees the "+ name" chips and Save ✅

### B53 — A fund's holders are listed keepers first

- [x] T53.1 unit — `test_a_funds_holders_are_its_keepers_then_the_owner_and_managers_each_a_to_z` (keepers Shusil and Babu, manager Hijam, owner Rabbi: Babu, Shusil, Hijam, Rabbi) ✅
- [ ] T53.2 web integration — Who got it in the API's order _(not selected: the web doesn't sort; T16.9 shows the chips in the order given, none chosen)_

### B54 — Anyone records any current member's money put in

- [ ] T54.1 unit — money put in for another member is credited to them and waits for the holder _(not selected: the service already does it, covered by T16.1 and T17.1; only the router's 403 changes, which T54.2 tests)_
- [x] T54.2 integration — `POST /api/v1/entries/fund-in` by Maruf naming Babu as the giver and Shusil as the holder answers 201 waiting, `member` Babu, `can_withdraw` true (replaces T17.3) ✅
- [x] T54.3 unit — `test_money_put_in_for_a_member_who_left_is_refused` (400 "Maruf isn't a current member.", as groceries' Bought by; nothing saved) ✅
- [x] T54.4 web integration — Put money in shows Whose money to a member: me first and chosen, then the others A to Z; choosing Nurul sends `member_id`; leaving me sends none (replaces T17.4) ✅
- [x] T54.5 web acceptance — a plain member opening Expenses → Funds gets the home's members under Whose money ✅

### B55 — The tab and the settings page are called Funds

- [x] T55.1 web integration — Expenses' tabs read Groceries and Funds (new `expenses-tabs-test.gts`) ✅
- [x] T55.2 web integration — the settings nav lists Funds at `/settings/funds` (`app-shell-test.gts:121` changed) ✅
- [x] T55.3 web integration — Settings → Funds' title reads Funds, and its card Fund keepers (the heading added 21 Dec 2026) ✅

### B56 — The Funds tab shows the home fund

- [ ] T56.1 web unit — `homeFundNote` _(not selected: moving it to `utils/funds.ts` is a refactor; `home-stats-test.gts` covers its wording and keeps passing)_
- [x] T56.2 web integration — the Funds tab's Home fund card shows the total and "Rabbi ৳200 · Maruf ৳100"; with nobody holding any, ৳0 and "No payments yet" (loop over cases) ✅

### B35 — group 12: another home (404 scoping)

- [ ] T35.6 integration — another home's fund or member _(not selected: T15.3 and T16.8 answer 404 for another home's fund, keeper and giver; the role change doesn't touch scoping)_

422: neither request shape changes; T15.4 (keepers) and T16.6 (money put in) cover it.

## Group 13 — Who paid what

Backend acceptance: `backend/tests/ledger/test_api.py::test_home_summary_adds_my_money_put_in_and_my_pocket`
Web acceptance: `web/tests/acceptance/home-test.ts` › Home shows what I paid, from the fund and my pocket

The backend acceptance test: GIVEN Maruf's confirmed ৳2,000 put in the grocery fund, and confirmed groceries of ৳1,240 paid ৳800 from money given and ৳440 from his pocket; WHEN he reads `GET /home/summary`; THEN `i_paid` is total ৳2,440, fund ৳2,000, pocket ৳440, waiting ৳0. The web acceptance test also checks that Home doesn't send `GET /meals`.

Agreed at the group 13 sketch (21 Dec 2026): a fund the buyer can spend nothing of reads "Home fund (৳0 to spend)", not "you hold ৳0" (cash locked in a handover is held but can't be spent); the summary is read from the API each time Home opens and again after a save on Home; it has no `month` (nothing reads it); the entry page shows the source line also when one source paid everything.

Tests that change (approved at Gate 2, 21 Dec 2026):

1. `test_service.py` T51.1 (`test_put_in_by_is_each_members_confirmed_and_waiting_money_put_in_this_month`): replaced by T58.1 and T58.2.
2. `test_service.py` T51.2 (`test_put_in_by_leaves_out_rejected_withdrawn_and_other_months`): replaced by T58.3.
3. `test_api.py` › `test_what_others_recorded_for_me_is_on_my_updates_and_my_put_in`: reads `i_paid` from the summary; renamed `…_is_on_my_updates_and_in_what_i_paid`.
4. `test_api.py` › `test_what_is_recorded_for_me_in_another_home_is_never_this_homes`: the same; it is T35.7.
5. `test_api.py` › `test_a_manager_chooses_a_keeper_who_confirms_money_put_in_for_another_member`: Babu's ৳500 is checked in the fund's `put_in`.
6. `home-stats-test.gts`: T51.5 becomes T58.9; T36.1 and T36.2 keep what they check, with data from the summary.
7. `add-groceries-test.gts`: the four tests that list Paid from's exact options (the grocery fund, T27.6, T33.6 and the edit) gain the fund options that can't be chosen.
8. `groceries-test.ts` › the owner adds groceries from Home…: one `GET home/summary` instead of `GET meals`.
9. `choose-home-test.ts` › choosing a home shows its home fund on Home: the ৳300 comes from the summary.
10. `away-days-test.ts` (what Home asks for when it opens) and `cache-test.ts` (the list of all reads): `home/summary`.
11. `newHomeSetup` answers `GET home/summary`, so the other tests that open Home keep working.
12. `confirm-meals-test.ts` › manager confirms today from Home, and `groceries-test.ts` › a member adds groceries and the owner confirms them on Home: a confirm on Home also sends `GET home/summary` (approved while building, 21 Dec 2026).

### B57 — The entry page lists what each source paid

- [x] T57.1 web unit — the source lines (loop over cases): a fund and the pocket give two lines, "My pocket" or "Rabbi's pocket"; money given; the home fund; one source gives one line ✅
- [x] T57.2 web integration — the page shows "Grocery fund ৳800" and "My pocket ৳440" under the amount ✅

### B58 — Home's I paid card

- [x] T58.1 unit — `test_paid_by_adds_my_confirmed_money_put_in_and_my_pocket_parts` (another member's money is not in it) ✅
- [x] T58.2 unit — `test_paid_by_counts_waiting_money_apart` (waiting money put in and the pocket part of waiting groceries) ✅
- [x] T58.3 unit — `test_paid_by_leaves_out_what_did_not_count` (parametrised: rejected, withdrawn, deleted, another month) ✅
- [x] T58.4 unit — `test_home_summary_shows_the_home_fund_the_cost_per_meal_and_groceries` (৳300 held by two; the cost to the paisa) ✅
- [x] T58.5 unit — `test_home_summary_has_no_cost_per_meal_until_groceries` ✅
- [x] T58.6 integration — `GET /api/v1/home/summary` answers 401 when nobody is logged in (a case of `test_endpoints_need_a_log_in`) ✅
- [ ] T58.7 integration — 403 by role _(not selected: every role may read it)_
- [ ] T58.8 integration — 422 _(not selected: it takes no input)_
- [x] T58.9 web integration — I paid shows the total and "Fund ৳2,000 · Pocket ৳1,000", with " · ৳200 waiting" only while some waits; ৳0 is grey (loop over cases, owner and member) ✅
- [x] T58.10 web acceptance — after confirming a meal session on Home, the cost per meal card shows the new summary ✅

### B59 — Paid from always lists both funds

- [x] T59.1 web integration — a buyer with nothing to spend sees "Grocery fund (৳0 to spend)" and "Home fund (৳0 to spend)", neither can be chosen, with no "+ my pocket" option and no hint about two places ✅

### B35 — group 13: another home (404 scoping)

- [x] T35.7 integration — what I paid in another home is never in this home's summary (`test_what_is_recorded_for_me_in_another_home_is_never_this_homes`, changed) ✅

## Group 14 — Fewer, faster requests

Backend acceptance: `backend/tests/ledger/test_api.py::test_giving_money_answers_the_funds_as_they_are_now`
Web acceptance: `web/tests/acceptance/one-request-test.ts` › putting money in shows the new cash with one request

The backend acceptance test: GIVEN Maruf keeps the grocery fund and holds ৳2,000; WHEN he gives Hijam ৳500; THEN the answer's `funds` show him with ৳1,500 and Hijam with ৳500 left, and `spendable_by` says the same. The web acceptance test: the save sends one `POST` and no `GET`, and the Funds tab shows the new cash.

Agreed at the group 14 sketch (21 Dec 2026): the cash rule is written once, in the grouped sums, which the per-person cap reads under its lock; `LoadingCard` uses WarpDrive's `getPromiseState`; the placeholder (no design) is the card with its heading and soft grey bars, a stat card keeps its label; a card that can't load says "Couldn't load this." with **Try again**, the stat cards sharing one; cards that are often empty (the fund cards, Your entries) show no placeholder but do show the error; an answer that arrives after Home closed is ignored; reading another month marks the funds read before as out of date; a save's funds go on screen and the cached copy is marked out of date.

Tests that change (approved at Gate 2, 21 Dec 2026):

1. `add-groceries-test.gts`: the four tests passing `@holders`, `@homeHolders` or `@shoppers` pass `@spendableBy`.
2. `unit/services/entries-test.ts`: money put in, the "moves" cases, confirming money put in, the hand-backs, the edit cases and the delete: the answers carry the funds, so no `GET funds` follows while they show.
3. `give-money-page-test.gts` › after a give the form is empty…: the `POST` only.
4. `funds-test.ts`: the three acceptance journeys' saves answer with funds, and `GET entries` says what Shusil can spend; "a member's Home reads the funds, and what waits for them only if they hold one" is replaced by T64.1.
5. `away-days-test.ts` › Home shows coming away days…: the requests gain `GET entries/waiting`.
6. `cache-test.ts` › each screen reads its data once: the owner's list loses `funds`.
7. `quick-actions-test.gts`: opening the form also reads the entries; a member reads no members.
8. `you-hold-card-test.gts` › the test that presses + Money put in answers `GET members`.
9. `home-page-meals-test.gts`: Home loads its own cards, so the data comes from MSW.

Setup only: shared helpers gain the new fields, empty; tests that fake Home's requests themselves answer `GET entries/waiting`.

### B60 — Expenses doesn't ask for the funds

- [x] T60.1 unit — `test_a_months_entries_say_what_each_member_can_spend` ✅ (cash locked in a handover isn't counted; a member with nothing isn't listed)
- [x] T60.2 web acceptance — opening Expenses asks for the entries and the members, not the funds; opening Funds asks once; switching tabs asks for nothing more ✅
- [x] T60.3 web unit — going back to a month shows that month's funds ✅
- [ ] T60.4 web integration — Paid from from `@spendableBy` _(not selected: the four changed Add groceries tests cover it)_

### B61 — A save answers with the changed funds

- [x] T61.1 unit — `test_a_change_answers_the_funds_as_a_fresh_read_does` ✅ (parametrised: money put in, a give, a handover, fund groceries, confirm, reject, withdraw, delete, a save sent twice)
- [x] T61.2 unit — `test_an_edit_answers_every_fund_it_changed` ✅ (the grocery fund to the home fund: both; a fund to the pocket: the old fund)
- [x] T61.3 unit — `test_a_move_between_the_funds_answers_both` ✅
- [x] T61.4 unit — `test_groceries_from_the_pocket_answer_no_funds` ✅ (`funds` and `spendable_by` null)
- [x] T61.5 unit — `test_an_entry_dated_last_month_answers_that_months_funds` ✅
- [x] T61.6 web unit — with another month on screen, the funds are read again once ✅
- [x] T61.7 web unit — after a give, the entries on screen say the new amounts each can spend, with no read ✅
- [ ] T61.8 integration — 403, 404 and 422 _(not selected: the rules and requests don't change; existing tests cover them)_

### B62 — A fixed number of queries

- [x] T62.1 unit — `test_reading_the_funds_takes_the_same_queries_however_many_entries_and_holders` ✅ (1 entry and 1 holder; 20 entries, 5 holders and shoppers)
- [x] T62.2 unit — `test_reading_a_months_entries_takes_the_same_queries_however_many` ✅ (1 and 20, some with priced items)

### B63 — Home opens at once

- [x] T63.1 web integration — `LoadingCard` shows its placeholder, then its content ✅
- [x] T63.2 web integration — a failed load says "Couldn't load this."; Try again loads it ✅
- [x] T63.3 web integration — a card that may be empty shows no placeholder, but shows the error ✅
- [x] T63.4 web integration — an answer that arrives after the card closed is ignored ✅
- [x] T63.5 web acceptance — with every card's request held back, Home shows its heading and card labels; the numbers appear once they arrive ✅
- [x] T63.6 web acceptance — when the summary fails, the other cards still show, and Try again fills it in ✅

### B64 — Home asks only for what it shows

- [x] T64.1 web acceptance — the exact requests Home sends (loop: the owner, a manager, a member, a fund keeper) ✅
- [x] T64.2 web integration — Quick actions reads what each member can spend, and the members for the owner and managers, only when opened ✅

### B35 — group 14: another home (404 scoping)

- [x] T35.8 integration — cash held in another home is never in this home's `spendable_by` ✅

## Group 15 — Money given and others' money, confirmed

Backend acceptance: `backend/tests/ledger/test_api.py::test_a_member_then_the_holder_confirm_money_someone_else_put_in`
Web acceptance: `web/tests/acceptance/funds-test.ts` › Maruf confirms money given to him on Home, then spends it

The backend acceptance test: GIVEN Shusil keeps the grocery fund; WHEN Hijam records ৳1,000 of Maruf's money that Shusil got, Shusil tries to confirm it, Maruf confirms it, then Shusil does; THEN her first try is refused, it waits for her after Maruf, and only then does she hold ৳1,000.

Agreed at the group 15 sketch (21 Dec 2026): one function, `waits_for`, says whose turn it is; the Funds tab's money put in rows have Confirm, Reject and Withdraw, and a **Waiting to be confirmed** card (not in the design) lists its gives and handovers, from a new `FundOut.waiting`; money I'm asked to confirm shows only on Needs you, so Your entries keeps only money its holder recorded; "Waiting for you" when it is my turn; the reject dialog names who recorded the entry, and starts at "Amount doesn't match" for my own money put in; deactivating keeps today's "still holds" words; a member's own meal request leaves their Needs you; `entry-status.gts` is unchanged (groceries never wait for one named person).

Tests that change (approved at Gate 2, 21 Dec 2026):

1. `test_a_give_moves_cash_from_the_giver_to_the_shopper_at_once`: replaced by T65.1 and T65.2.
2. `test_a_keepers_give_answers_201_confirmed`: becomes `…_201_waiting`; the giver can withdraw it.
3. `test_a_holder_gives_money_the_shopper_spends_it_and_hands_the_rest_back`: the shopper confirms first.
4. `test_a_manager_chooses_a_keeper_who_confirms_money_put_in_for_another_member`: Babu confirms, then Shusil.
5. `test_giving_money_answers_the_funds_as_they_are_now`: ৳500 is locked, and Hijam has nothing to spend yet.
6. `test_a_member_records_another_members_money_put_in_waiting_for_its_holder`: waits for Babu first.
7. Setup only: 27 backend tests about money given confirm the give before they start; their checks stay the same.
8. `needs-you-test.gts` › the first test says it is the owner looking.
9. `unit/services/entries-test.ts` › after a give…: Maruf can't spend it yet.
10. `funds-test.ts` › a keeper gives grocery money…: the give answers `waiting`.
11. `unit/utils/entries-test.ts` › `updateText`…: one more case, money given.
12. `e2e/groceries-and-funds.spec.ts`: Maruf confirms before spending.

Setup only: shared web helpers gain the new fields, empty.

### B65 — Money given waits for its shopper

- [x] T65.1 unit — `test_money_given_waits_locked_with_its_giver_until_the_shopper_confirms` ✅
- [x] T65.2 unit — `test_confirmed_money_given_is_the_shoppers_to_spend` ✅
- [x] T65.3 unit — `test_not_received_or_withdrawn_money_given_goes_back_to_the_giver` ✅ (parametrised)
- [x] T65.4 unit — `test_only_the_shopper_confirms_money_given` ✅ (the giver, the owner: 403)
- [x] T65.5 unit — `test_a_fund_lists_its_gives_and_handovers_still_waiting` ✅ (any month; decided ones leave the list)
- [x] T65.6 web integration — Needs you says "Hijam Shusil gave you ৳500 for groceries", with Confirm and Not received; the reject dialog names Hijam ✅
- [x] T65.7 web integration — the Waiting to be confirmed card lists gives and handovers; Withdraw takes the row away with no read; no card when nothing waits ✅
- [x] T65.8 web integration — Give money says who confirms, before and after a shopper is chosen ✅
- [ ] T65.9 unit — two gives at once _(not selected: an existing test covers it)_

### B66 — Not spendable before confirming

- [x] T66.1 unit — `test_money_given_cant_be_spent_or_handed_back_before_its_confirmed` ✅ (both 400)
- [ ] T66.2 integration — an earlier give stays confirmed _(not selected on its own: T69.3 checks it)_

### B67 — Who it waits for

- [x] T67.1 unit — `test_a_waiting_entry_says_who_it_waits_for` ✅ (parametrised; none once decided)
- [x] T67.2 web integration — money put in says "Waiting for Maruf", or "Waiting for you" with Confirm and Reject; its sender has Withdraw ✅

### B68 — Someone else's money: the member, then the holder

- [x] T68.1 unit — `test_the_members_confirmation_leaves_it_waiting_for_the_holder` ✅ (in nobody's cash, credited to nobody)
- [x] T68.2 unit — `test_only_the_member_confirms_their_money_first` ✅ (the holder, the sender, the owner: 403)
- [x] T68.3 unit — `test_after_the_member_only_the_holder_confirms` ✅ (the member again, the owner: 403)
- [x] T68.4 unit — `test_the_member_or_the_holder_rejects_it_on_their_turn` ✅
- [x] T68.5 unit — `test_the_sender_withdraws_it_until_the_holder_confirms` ✅
- [x] T68.6 unit — `test_money_i_am_asked_to_confirm_is_not_on_my_updates` ✅
- [x] T68.7 unit — `test_only_money_put_in_has_a_members_confirmation` ✅ (CHECK)
- [x] T68.8 web integration — Needs you says "Hijam Shusil recorded ৳1,000 you put in the grocery fund"; Reject starts at "Amount doesn't match" and names Hijam ✅
- [x] T68.9 web integration — Put money in says who confirms (my money, someone else's, theirs when they also got it, money I got) ✅

### B69 — Only who is needed is asked

- [x] T69.1 unit — `test_a_member_who_is_also_the_holder_confirms_once` ✅
- [x] T69.2 unit — `test_both_confirmations_are_in_the_history` ✅
- [x] T69.3 integration — `test_migration_leaves_money_already_waiting_to_its_holder` ✅ (my own waiting money and a confirmed give don't change)
- [ ] T69.4 unit — my own money, and money the holder records _(not selected: existing tests cover both)_

### B70 — Leaving

- [x] T70.1 unit — `test_still_holds_counts_money_waiting_for_the_member_to_confirm` ✅ (a give, money put in, ৳0 after their confirmation, the giver's locked money)
- [x] T70.2 integration — `test_deactivating_a_member_with_money_given_waiting_answers_400` ✅

### Fix — a member's Needs you

- [x] TF.1 web integration — a member's own meal request isn't listed with Approve and Decline ✅

### B35 — group 15: another home (404 scoping)

- [ ] T35.9 integration — another home's give or money put in _(not selected: the existing 404 tests cover confirm, reject and give)_

## Group 16 — Who added it, and requests only where needed

Backend acceptance: `backend/tests/ledger/test_api.py::test_money_put_in_says_who_added_it_their_role_and_when`
Web acceptance: `web/tests/acceptance/funds-test.ts` › reloading Funds asks only for the funds, and money put in says who added it

The backend acceptance test: GIVEN Hijam, a manager, recorded ৳1,000 of Maruf's money that Shusil got; WHEN Maruf reads the funds; THEN that money put in says it was added by Hijam, a manager, and when.

The web acceptance test: GIVEN the owner, and ৳1,000 of Maruf's that Hijam recorded; WHEN the owner opens `/expenses/funds` directly; THEN only `/me` and `/funds` are asked for, and the row says "Hijam · Manager" and the time.

Agreed at the group 16 sketch (21 Dec 2026): the funds service says which month is on screen after a save; switching tabs asks for nothing new; the log-in page a log-out or an ended session opens asks nothing, and any later page asks as before (found while building: staying on log-in until a reload would miss a log-in from another tab); Give money's subtitle goes under its title, as on Hand over cash.

Tests that change (approved with the sketch, 21 Dec 2026):

1. `expenses-test.ts` › Expenses reads the funds only once the Funds tab opens…: a member's Groceries asks for no members.
2. `funds-page-test.gts` › the Money put in row: gains Added by.
3. `groceries-page-test.gts` › the headings: Bought by and Added by.
4. `groceries-page-test.gts` › spends from the grocery fund…: Paid from is now the 5th cell (approved 22 Dec 2026).

`cache-test.ts` was approved to change too; it didn't need to.

Setup only: shared web helpers gain `created_by_role` and `created_at`.

### B71 — Each page asks only for what it shows

- [x] T71.1 web acceptance — opened directly, each page sends only its own requests (Groceries as the owner, Give money, Hand over cash, an entry) ✅
- [x] T71.2 web acceptance — Put money in reads the members when it opens, and Whose money lists them ✅
- [x] T71.3 web unit — a save on Funds, with no entries read and November on screen, reads November's funds again ✅
- [x] T71.4 web acceptance — after a role change found by a 403 on Groceries, its entries are read again ✅
- [ ] T71.5 web acceptance — a member's Groceries, and switching tabs _(not selected: changed test 1 covers both)_
- [ ] T71.6 web acceptance — Funds opened directly _(not selected: the acceptance test covers it)_

### B72 — The month picker

- [x] T72.1 web unit — `monthsFrom` lists the first month to this month in the home's time zone (one month, across a new year, late on a month's last day in UTC) ✅
- [x] T72.2 web acceptance — Funds opened at `?month=2026-11-01` offers November and December, November chosen ✅
- [ ] T72.3 web acceptance — choosing a month and keeping it across tabs _(not selected: existing tests cover both)_

### B73 — Back from Give money

- [x] T73.1 web acceptance — "‹ Funds" on Give money opens Funds at the month chosen ✅

### B74 — Who added money put in

- [x] T74.1 unit — `test_an_entry_says_the_role_its_recorder_has_now` ✅
- [ ] T74.2 web integration — the row's Added by _(not selected: changed test 2 covers it)_
- [ ] T74.3 unit — the same number of queries _(not selected: the B62 tests cover it)_

### B75 — Who added groceries

- [x] T75.1 web integration — groceries Hijam added for Maruf say Maruf under Bought by and Hijam under Added by ✅

### B76 — No `/me` after logging out

- [x] T76.1 web acceptance — Log out sends only the log-out request and shows log-in ✅
- [x] T76.2 web acceptance — a page's request answered 401 opens log-in with no `/me` ✅
- [ ] T76.3 web acceptance — logging in again after either _(not selected: `log-out-test.ts` and `cache-test.ts` cover it)_
- [ ] T76.4 web acceptance — opening the site logged out goes to log-in _(not selected: `access-test.ts` covers it)_

### B35 — group 16: another home, permission and bad input

- [ ] No new tests _(no new endpoint, input or permission)_

## Group 17 — Confirming what was seen

Backend acceptance: `backend/tests/ledger/test_api.py::test_groceries_edited_after_the_manager_saw_them_are_not_confirmed`
Web acceptance: `web/tests/integration/components/home/needs-you-test.gts` › groceries edited since are not confirmed, and the row shows them as they are now

The backend acceptance test: GIVEN Rabbi's Needs you shows Maruf's ৳500 of groceries, and Maruf then edits them to ৳5,000; WHEN Rabbi confirms what he saw; THEN it is 409 and still waits; read again, it confirms.

The web acceptance test: GIVEN Needs you shows Maruf's ৳450, since edited to ৳5,000; WHEN Confirm is pressed; THEN the row says why, shows ৳5,000 and still offers Confirm, which now confirms ৳5,000.

Tests that change (approved 22 Dec 2026): every test that confirms an entry sends the version it saw, through one helper each in the backend's service and API tests; web answers gain `updated_at`.

### B77 — Confirming what was seen

- [x] T77.1 unit — `test_groceries_edited_since_they_were_seen_are_not_confirmed` (the amount; only an item's name) ✅
- [x] T77.2 integration — `test_confirming_without_the_version_seen_is_422` ✅
- [x] T77.3 web unit — Confirm sends the version on screen, and one refused as changed shows on the entry's page as it is now ✅
- [ ] T77.4 unit — another home's entry, another confirmer _(not selected: the tests of B3 and B35 cover them)_
