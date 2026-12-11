# Phase 3b — Member Details: Phones, Emails and Stays: Tests

## Group 2 — Phones and emails for everyone

Backend acceptance: `backend/tests/accounts/test_api.py::test_a_member_sees_current_members_phones_and_emails`
Web acceptance: `web/tests/acceptance/members-test.ts` › a member sees a housemate's phone on Members and their email on the member's page

Earlier tests changed for this group (B80 of Phase 2 reversed for phones
and emails, approved 10 Dec 2026), each to match the agreed rule, none
loosened:

- `test_members_answer_a_member_200_with_the_public_fields_only` (Phase 2
  T80.2): the exact field set gains `phone` and `email`; status and the ID
  document stay out. Becomes T3.1.
- `member-directory-test.gts` › lists each member with their room, role and
  join date (Phase 2 T80.3): each row's cells gain the phone, "—" for none.
  Becomes T1.2.
- `member-page-test.ts` › a member opens another's page, with nothing
  private and nothing to change: Phone and Email now show; still no ID,
  form or button. Becomes T2.2.
- `homes/test_api.py::test_member_reads_the_home_settings_without_private_details`
  (Phase 2, B79–B82; found while building, approved 10 Dec 2026): Maruf's
  phone moves from "in no answer" to "in Members only"; the landlord's
  phone and email are still in no answer.

### B1 — Members shows a Phone column to everyone

- [x] T1.1 unit — `test_a_member_sees_each_current_members_phone_and_email` ✅: Rabbi with a phone and an email, Maruf with a phone only; Hijam (a member) gets both of Rabbi's and Maruf's phone with email `None`
- [x] T1.2 web integration — the members' directory has Name, Phone, Room, Role and Joined; "—" for no phone (changed T80.3) ✅
- [x] T1.3 web integration — the staff's members list shows each phone after the name, "—" for none ✅

### B2 — A member's page shows their phone and email

- [ ] T2.1 backend _(not selected: the page reads the same `GET /members` answer as B1; T1.1 covers it)_
- [x] T2.2 web acceptance — a member opens another's page: Phone and Email show, "Not added yet" for a missing email; no ID, form or button (changed `member-page-test.ts`) ✅

### B3 — Past members and ID documents stay hidden from members

- [x] T3.1 integration — `GET /members` answers a member with exactly `id`, `name`, `role`, `joined_on`, `room`, `photo_url`, `phone` and `email`: no status or ID document (changed T80.2) ✅
- [ ] T3.2 unit — a past member's phone isn't in a member's answer _(not selected: Phase 2's T80.1, `test_a_member_sees_only_current_members`, already shows a past member is left out of a member's list entirely)_
- [ ] T3.3 web — no Status or ID column for a member _(not selected: T1.2 pins the directory's exact columns)_

## Group 3 — Stays and changed dates

Backend acceptance: `backend/tests/accounts/test_api.py::test_owner_moves_a_stay_start_and_the_member_gets_the_meals_of_the_days_added`
Web acceptance: `web/tests/acceptance/member-stays-test.ts` › owner changes a stay's dates and sees the meals written

No earlier backend test changes: `test_join_date_cannot_be_after_the_end_of_the_first_stay`
checks only the 400, which the shared date rule keeps.

Earlier web tests changed (approved 10 Dec 2026): a member's page now reads
their stays once, so four tests that list every request expect
`GET members/<id>/stays` too: `cache-test.ts` › editing a member's name
shows it in the list with no members request; `member-page-test.ts` ›
owner changes a member's name, phone and email in one save;
`profile-test.ts` › what you change on your own row on Members shows in the
app at once; `room-month-test.ts` › owner removes a member from a room,
then includes them in the rent. The shared `membersApi` helper answers the
stays read with one stay from the join date.

### B4 — The Stays card lists a member's stays, latest first

- [x] T4.1 unit — `test_stays_are_listed_latest_first` ✅: Maruf left on 2 Dec and came back on 3 Dec gets two, the open one first; the owner who doesn't live there gets none
- [x] T4.2 integration — `GET /members/{id}/stays` answers the owner 200 "Stays" with `editable` and each stay's `id`, `starts_on` and `ends_on` ✅
- [x] T4.3 web unit — `stayText`: "3 Dec 2026 – now" for an open stay, "1 Sep 2026 – left 2 Dec 2026" for an ended one ✅
- [x] T4.4 web integration — the Stays card shows one row per stay in the order given, and "No stays" for none ✅

### B5 — A member sees no Stays card, and asking for stays is refused

- [x] T5.1 integration — a member's `GET` and `PATCH` of stays answer 403 (parametrised) ✅
- [x] T5.2 web acceptance — a member opening another's page sees no Stays card and sends no stays request ✅

### B6 — The owner or a manager changes a stay's dates, kept in history

- [x] T6.1 unit — `test_owner_changes_a_stays_dates_and_history_keeps_both` ✅: an ended stay's start and the day they left move; a `membership_period` change row has the old and new dates
- [x] T6.2 web integration — Change dates opens with the stay's dates, sends only the changed field, and the card shows the answer's dates ✅

### B7 — A change that doesn't fit is refused, and touching stays are fine

- [x] T7.1 unit — `test_a_stay_change_that_doesnt_fit_is_refused` (parametrised) ✅: the day they left before the start, after today, given for the open stay, and overlapping the next stay; each 400 with its message, the stay unchanged
- [x] T7.2 unit — `test_a_stay_may_end_on_the_day_the_next_starts` ✅
- [x] T7.3 web integration — a 400 shows its message in the dialog, which stays open ✅

### B8 — The first stay's start is the join date, on both forms

- [x] T8.1 unit — `test_moving_the_first_stays_start_moves_the_join_date` ✅: the members list's `joined_on` follows
- [x] T8.2 unit — `test_a_later_join_date_on_the_edit_form_removes_the_meals_before_it` ✅: the Edit form's Joined on goes through the same rule
- [x] T8.3 web acceptance — after changing the first stay's start, Members shows the new Joined date (the members read is stale, read once more) ✅

### B9 — A manager can't change a manager's or the owner's stays

- [x] T9.1 unit — `test_who_may_change_a_stay` (parametrised) ✅: the owner changes the owner's, a manager's and a member's; a manager changes a member's; a manager gets 403 for a manager's (their own included) and the owner's
- [x] T9.2 unit — `test_stays_say_whether_the_viewer_may_change_them` ✅: `editable` matches T9.1 for each pair
- [x] T9.3 web integration — no Change dates when `editable` is false ✅

### B10 — Days added get the default meals on confirmed sessions

- [x] T10.1 unit — `test_days_added_to_a_stay_get_the_default_on_confirmed_sessions` (meals) ✅: with 2 Dec's lunch confirmed and dinner not, closing the gap writes Maruf's default for lunch only (count 1, in `change_log`); dinner counts his default live; his billable meals include the lunch
- [ ] T10.2 unit — a meal already on an added day is kept _(not selected: a day outside a stay can't hold a meal, B6 of Phase 3)_
- [x] T10.3 web integration — after a save the card says "1 meal written"; nothing is said when both counts are 0 ✅

### B11 — Days removed lose their meals and pending requests

- [x] T11.1 unit — `test_days_removed_from_a_stay_lose_their_meals_and_pending_requests` (meals) ✅: Maruf's meals on the removed days are deleted (each a `delete` change row) and his pending request there is declined; count returned; his billable meals drop
- [x] T11.2 web integration — the dialog shows "Meals on days outside the new dates are removed."; after a save the card says "2 meals removed" ✅
- [x] T11.3 web acceptance — after a stay change, Meals reads the grid and today's meals once more (both stale) ✅ _(added while building, approved 10 Dec 2026)_

### B12 — Moving the day they left moves the room stay and shares with it

- [x] T12.1 unit — `test_moving_a_leaving_moves_the_room_stay_and_shares_that_ended_with_it` ✅: left 10 Dec, moved to 12 Dec: the room stay and the rent share that ended on 10 Dec now end on 12 Dec; an older room stay is untouched

### B13 — Another home's member or stay is 404

- [x] T13.1 integration — `GET` and `PATCH` for another home's member, and `PATCH` for a stay that isn't this member's, answer 404 and change nothing (parametrised) ✅

### B14 — A change with no date or a bad date is 422

- [x] T14.1 integration — `PATCH` with `{}` or `{"starts_on": "2 Dec"}` answers 422 (parametrised) ✅

## Group 4 — Undo a leaving

Backend acceptance: `backend/tests/accounts/test_api.py::test_owner_undoes_a_mistaken_leaving_and_the_two_stays_become_one`
Web acceptance: `web/tests/acceptance/member-stays-test.ts` › owner undoes a leaving and sees one stay
End-to-end (the phase's one): `web/e2e/member-details.spec.ts` › the owner deactivates
Maruf from yesterday, reactivates him from today, undoes the leaving and sees one
stay; Maruf logs in and sees the owner's phone on Members

`check_name_free` moved to `accounts/members.py` unchanged; Reactivate's name
test keeps passing.

Added while building (approved 10 Dec 2026): Deactivate and Reactivate change
the stays too, so they mark them stale and the member's page reads them again.

- [x] T4.5 web acceptance — after Deactivate and Reactivate on the page, the Stays card reads the stays again and shows them ✅
- T7.1's overlap case now expects "… If they never left, use Undo leaving." (changed with the user, 11 Dec 2026)
- The change and undo answers carry `member` (as the members list has them) in place of `status`, so the web needs no second read (agreed with the user, 11 Dec 2026): the group 3 and group 4 backend acceptance tests check `member`; T16.1 checks the membership's status only.
- T8.3 now expects no members read (the page sets Maruf's row from the answer), and T11.3 no `GET members` (agreed with the user, 11 Dec 2026).
- The Stays card shows each stay to its last day here and the days away as their own line, with Undo leaving on it; Change dates asks for "Last day here" (agreed with the user, 11 Dec 2026, after the manual check). T4.3 now tests `stayRows` (stays, away days, touching stays, a stay left the day it began); T4.4, T6.2, T7.3, T9.3, T17.2 and T4.5 expect the new dates; T18.2 is now "Undo leaving shows on the days away, not on a stay".
- [x] T15.5 unit — `test_undoing_one_of_several_leavings_joins_only_the_stays_around_it` (meals) ✅: four stays, three times away; undoing the middle one joins only its two stays, the others stay, and only its days get meals _(added 11 Dec 2026: any number of stays)_
- T4.3 gains the case "several stays and times away" (29–30 Nov, away 1–4 Dec, 5–7 Dec, away 8–10 Dec, since 11 Dec)
- Days added take the meals entered (agreed with the user, 11 Dec 2026): T10.1 is now `test_days_added_to_a_stay_get_the_meals_given`, T15.2 `test_undoing_a_leaving_writes_the_meals_given_for_the_days_between`, T16.5 `test_undoing_the_last_leaving_writes_the_meals_given_up_to_today`, T15.5 sets a meal on one day; both backend acceptance tests send meals (3, unlike the usual 2); the undo calls send `{"meals": []}`.
- [x] T10.4 unit — `test_meals_outside_the_days_that_come_back_are_refused` (parametrised: a day he was here, a session that is off) ✅
- [x] T10.5 integration — `test_undoing_a_leaving_answers_422_for_a_meal_count_off_the_half_steps` ✅
- [x] T10.6 web unit — `daysAdded` and `daysAway`: the days a change adds (earlier start, later day they left, never after today) and the days an undo brings back ✅
- The dialogs ask for the meals of the days added (own and guests per day and session that is on): T6.2, T15.4 and T16.3 now fill the table and check what is sent; opening Change dates or Undo leaving reads the meal sessions, so T8.3 and T11.3 expect `GET meal-sessions`.
- Meals are asked for only on days before today (agreed with the user, 11 Dec 2026): T16.5 is now `test_undoing_the_last_leaving_writes_the_meals_given_before_today`; T10.4 refuses a meal after today and today; T10.6 and T16.3 stop the days before today.
- [x] T11.4 unit — `test_deactivating_from_a_past_day_removes_meals_and_requests_from_that_day` (meals) ✅ _(found in the manual check, 11 Dec 2026: Deactivate from a past day left the meals, still billed)_
- [x] T11.5 web acceptance — after deactivating a member from a past day, Meals reads the grid and today once more ✅
- [x] T7.6 web acceptance — `rooms-test.ts` › a refused room keeps the rooms table, and on Rooms next time ✅ _(found 11 Dec 2026: a refused room save crashed Rooms; a save that replaces a cached read is now kept under a key of its own, and only a success becomes the read)_
- `refused-saves-test.ts`: Home rules, meal sessions and default meals keep their read after a refused save. These passed before the fix too (those pages were not affected); kept as guards for the shared save path.
- The "Away" line is now "Moved out" (agreed with the user, 11 Dec 2026): T4.3 expects "Moved out", T4.4 and T18.2 use `data-test-moved-out`; `daysAway` is `daysMovedOut`.
- B20 (validation.md → From the manual check) is T7.4 (the Stays card) and T7.6 (Rooms), with the guards in `refused-saves-test.ts`.
- [x] T7.4 web acceptance — a refused change keeps the stays on the card, and on the page next time ✅ _(found in the manual check, 11 Dec 2026: a refused save emptied the cached stays read)_

Earlier web test changed (approved with the above): `member-page-test.ts` ›
deactivating a member on their page shows them as past, in one request, now
also expects `GET members/<id>/stays` after the save.

### B15 — Undo leaving joins a stay with the later one

- [x] T15.1 unit — `test_undoing_a_leaving_joins_it_with_the_next_stay` ✅: Maruf 1 Sep–2 Dec, back 3 Dec (open) → one open stay from 1 Sep; `change_log` has a `delete` row with the later stay and an `update` row on the earlier one
- [x] T15.2 unit — `test_undoing_a_leaving_writes_the_default_only_on_the_days_between` ✅ (meals): 2 Dec's lunch confirmed → 1 meal written; a confirmed 3 Dec lunch whose entry was undone stays empty
- [ ] T15.3 integration — `POST …/undo-leaving` answers 200 _(not selected: the backend acceptance test is this call and checks its answer)_
- [x] T15.4 web integration — Undo leaving says the two stays become one and asks for the meals of the day between; Confirm sends one POST with them; the card shows the answer's one stay and "2 meals written." ✅

### B16 — Undo leaving on the last stay reopens it

- [x] T16.1 unit — `test_undoing_the_last_leaving_reopens_the_stay_room_and_shares` ✅: Maruf left Room B on 10 Dec while sharing a bill → active, stay open, the room stay and share that ended on 10 Dec open again, an older room stay untouched, a status row in `change_log`
- [ ] T16.2 unit — they can log in again _(not selected: log-in reads the status, which T16.1 checks; the end-to-end test logs Maruf in)_
- [x] T16.3 web integration — on the last stay the dialog says "Maruf is active again and can log in."; after Confirm the card shows the open stay ✅
- [ ] T16.4 web — the page shows him Active _(not selected: the members are read again by the same step as T8.3)_
- [x] T16.5 unit — `test_undoing_the_last_leaving_writes_the_default_up_to_today` (meals) ✅: 12 Nov's confirmed lunch is written, as days added in B10 _(added while building: the agreed meals rule applies to a reopened stay too)_

### B17 — Undoing the last leaving is refused when the room is full or the name is taken

- [x] T17.1 unit — `test_undoing_the_last_leaving_is_refused_when_the_room_is_full_or_the_name_is_taken` ✅ (parametrised): Room B (1 bed) now has Sumi → 409 "Room B is full now."; an active member named Maruf → 409 "Someone in this home already has that name."; each time nothing changes (stay ended, inactive, room stay ended, no meals)
- [x] T17.2 web integration — a 409 shows its message in the dialog, which stays open ✅

### B18 — Undo leaving is only for an ended stay

- [x] T18.1 unit — `test_undoing_a_stay_that_hasnt_ended_is_refused` ✅: 409 "This stay hasn't ended."
- [x] T18.2 web integration — Undo leaving shows on the ended stay and not on the open one ✅

### B19 — Who may undo a leaving

- [x] T19.1 unit — `test_a_manager_cant_undo_a_managers_leaving` ✅: 403, nothing changed (the owner-may-undo cases are T15.1 and T16.1; the rule is `may_change`, pinned by T9.1)
- [x] T19.2 integration — a member's `POST …/undo-leaving` answers 403 ✅
- [x] T19.3 integration — `POST …/undo-leaving` answers 404 for another home's member, or a stay that isn't theirs (parametrised) ✅
- [ ] T19.4 integration — 422 _(not selected: there is no body, and the ids are path UUIDs that FastAPI checks)_
- [x] T19.5 web integration — no Undo leaving when `editable` is false ✅
