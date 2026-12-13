# Phase 3c — Away Days: Tests

## Group 2 — I'm away: a member's own, today and later

Backend acceptance: `backend/tests/meals/test_api.py::test_a_member_goes_away_and_their_meals_are_not_eating`
Web acceptance: `web/tests/acceptance/away-days-test.ts` › a member says they're away and Home shows it

No earlier test changes: `away_until` is optional (default null), so
earlier answers, MSW fixtures and the generated types still match.

Design choices approved with the sketch (11 Dec 2026): `AwayChangedOut`
gains `away_until`; meals are written on every away day, the answer's
`month` covers this month only; a change request is still allowed on an
away day; a member can't move a past first day and ends away days before
today with Cancel; messages use `day_text` ("12 Dec 2026").

### B1 — A member adds away days and sees them in their list

- [x] T1.1 unit — `test_a_member_adds_away_days_from_today` ✅ (`test_away.py`): Maruf adds 12–15 Dec with "Visiting family" on 12 Dec; the row is approved, created by Maruf, and the answer's `away` has the dates and note
- [x] T1.2 integration — `GET /away-days` ✅ gives a member their own away days, latest first, with `added_by`; cancelled ones left out
- [x] T1.3 web integration — the away dialog lists my current and coming away days ✅ ("12–15 Dec · Visiting family") with Change and Cancel
- [x] T1.4 web integration — Home's My meals today has an **I'm away…** button beside Plan days that opens the dialog ✅

### B2 — Every session that is on becomes Not eating; guests stay; today's closed ones are skipped

- [x] T2.1 unit — `test_away_days_write_own_0_with_the_mark_and_keep_guest_meals` ✅: Lunch and Dinner on, Breakfast off; Maruf planned eating on 13 Dec with 1 guest; after 12–14 Dec, every Lunch and Dinner is own 0 ✗, 13 Dec Lunch keeps 1 guest, nothing in Breakfast
- [x] T2.2 unit — `test_away_days_skip_todays_closed_and_confirmed_sessions` ✅: at 1 pm on 12 Dec, Lunch closed and Dinner confirmed are left as they were and listed as `locked` and `confirmed`
- [x] T2.3 unit — `test_away_days_answer_todays_and_this_months_change` ✅: `today` has Maruf's meals and Cook for after; `month` has this month's cells only when the days run into January; `away_until` is 14 Dec
- [x] T2.4 web integration — saving away days shows the skipped list ✅ ("Lunch today was already closed: ask to change")
- [x] T2.5 web unit — `daysText` ✅ (`utils/meals.ts`: Plan days' run text, now exported, as away days read the same): "21–23 Nov", "30 Nov – 2 Dec", "21 Nov" for one day

### B3 — A default never counts on an approved away day

- [x] T3.1 unit — `test_no_default_counts_on_an_away_day` ✅ (`test_service.py`): an away day with no entry (a session turned on after the away days were added) counts nothing for Maruf in `meals_between`
- [x] T3.2 unit — `test_confirming_writes_no_default_on_an_away_day` ✅: confirming that session writes no entry for Maruf; others' defaults are written
- [ ] T3.3 unit — billable meals leave out the away day _(not selected: billable meals and Cook for read `meals_between`; T3.1 covers them)_

### B4 — Home shows who is away today

- [x] T4.1 unit — `test_todays_meals_give_away_until_for_those_away_today` ✅: Maruf away 10–15 Dec gets `away_until` 15 Dec on 12 Dec; Sadia, away from 14 Dec, and Karim get null
- [x] T4.2 web unit — `awayTodayText` ✅: one member, two members ("Maruf, until 15 Dec; Sadia, until 13 Dec"), first names
- [x] T4.3 web integration — Today's meals shows "Away today: …" when someone is away and no line when nobody is ✅
- [x] T4.4 web integration — after saving away days from today, the line and my meals change from the answer with no second read ✅

### B5 — Change dates and note, cancel; days taken out go back to the usual meals

- [x] T5.1 unit — `test_shortening_away_days_puts_the_days_taken_out_back` ✅: 12–15 → 12–13 Dec; 14 and 15 Dec entries are removed (Undo), a saved guest meal stays with own back at the default rule
- [x] T5.2 unit — `test_lengthening_away_days_writes_only_the_days_added` ✅: 12–13 → 12–15 Dec writes 14 and 15 Dec only
- [x] T5.3 unit — `test_changing_only_the_note_changes_no_meal` ✅; `note: null` clears it
- [x] T5.4 unit — `test_cancelling_started_away_days_keeps_the_past_part` ✅: 8–15 Dec cancelled on 11 Dec becomes 8–10 Dec, still approved; 11–15 Dec go back, today's default counts again
- [x] T5.5 unit — `test_cancelling_away_days_not_started_sets_cancelled` ✅: 14–15 Dec cancelled on 12 Dec is `cancelled`, kept; its meals go back
- [x] T5.6 unit — `test_a_member_cant_change_days_before_today` ✅ (400 `AWAY_PAST_DAYS`): an earlier or later first day when it is past, and a new last day before today (parameterised)
- [x] T5.7 integration — `PATCH` ✅ 409 for cancelled away days; `POST …/cancel` 409 when already cancelled (parameterised)
- [x] T5.8 web integration — Change in the dialog saves new dates; Cancel asks first, then removes the row and updates Home from the answer ✅

### B6 — A member's own meal change on an away day is refused; Plan days skips it

- [x] T6.1 unit — `test_a_member_cant_change_their_own_meals_on_an_away_day` ✅ (400 "You're away on 13 Dec 2026. Shorten your away days first."), for a count, ✓ and ✗ (parameterised)
- [x] T6.2 unit — `test_the_owner_still_changes_an_away_members_meal` ✅
- [x] T6.3 unit — `test_plan_days_and_undo_skip_away_days_with_away` ✅ (`test_eating.py`): Plan days 12–16 Dec with away 13–14 skips those two as `away`; Undo too
- [x] T6.4 unit — `test_a_member_can_still_ask_to_change_on_an_away_day` ✅ (a change request isn't refused)
- [x] T6.5 web integration — when I'm away today, My meals today shows "You're away until 15 Dec. Shorten your away days first." instead of the steppers ✅
- [ ] T6.6 web — Plan days shows "away" in its skipped list _(not selected: the skipped list shows each reason the API gives; T6.3 checks the reason)_
- [x] T6.7 unit — `test_a_member_away_asks_to_change_an_open_meal` ✅: away, a member asks for an open meal too (added 11 Dec 2026: guests while away go through a request)
- [x] T6.8 web integration — when I'm away today, each session shows Ask to change, and the note is only "Bringing a guest? Ask to change." ✅

### B7 — Bad dates are refused and nothing is saved

- [x] T7.1 unit — `test_away_days_are_refused_and_nothing_saved` ✅ (parameterised): starts before today (400 `AWAY_FROM_TODAY`); 93 days (400 `AWAY_TOO_LONG`; 92 is allowed: `test_away_days_of_92_days_are_allowed` ✅); a day outside the stay (400 `OUTSIDE_STAY` naming the first such day); each leaves no absence, no meal and no history
- [x] T7.2 unit — `test_overlapping_away_days_are_refused` ✅: 12–14 Dec exists; 14–16 Dec is 409 "Maruf is already away 12–14 Dec 2026."; a change into another's dates too; 15–16 Dec (back to back) is allowed
- [x] T7.3 integration — `POST /away-days` ✅ with the last day before the first is 422 (the endpoint's one 422)
- [x] T7.4 unit — `test_absence_last_day_not_before_first_day` ✅ (`test_models.py`): the database refuses it (CHECK)
- [x] T7.5 web integration — the dialog shows the API's 400 and 409 messages and keeps what was typed ✅

### B8 — Note: 200 characters, blank is none, seen only by the member and staff

- [x] T8.1 integration — `PATCH /away-days/{id}` ✅ with a 201-character note is 422 (the endpoint's one 422)
- [x] T8.2 unit — `test_a_blank_note_is_saved_as_none` ✅: " " is stored as null
- [x] T8.3 unit — `test_absence_note_check` ✅ (`test_models.py`): the database refuses a blank and a 201-character note
- [x] T8.4 unit — `test_todays_meals_never_carry_a_note` ✅: `/meals/today` gives Hijam the dates only (`away_until`), no note anywhere
- [ ] T8.5 web — the note limit in the form _(not selected: the API's 422 is shown as any refusal, as T7.5)_

### B9 — History is kept

- [x] T9.1 unit — `test_away_days_history` ✅: add, change and cancel each make an `absence` change-log row with who, the old and new `first_day`, `last_day`, `note` and `status`; the cancelled row is still there
- [x] T9.2 unit — `test_meals_written_and_put_back_are_in_meal_history` ✅: one `meal_entry` create on adding, one delete on cancelling, `changed_by` Maruf

### B10 — Another member's away days 403; another home's 404

- [x] T10.1 integration — `GET` ✅ and `POST /away-days` with another member's `membership_id` from a member: 403 (parameterised)
- [x] T10.2 integration — `PATCH` ✅ and cancel on another member's away days from a member: 403 (parameterised)
- [x] T10.3 integration — another home's member on `GET`/`POST`, and another home's away days on `PATCH`/cancel ✅: 404, and nothing changed (parameterised)
- [x] T10.4 integration — `PATCH` ✅ and cancel with an unknown away id: 404

## Group 3 — The owner and managers manage anyone's

Backend acceptance: `backend/tests/meals/test_api.py::test_owner_adds_past_away_days_and_confirmed_meals_become_not_eating`
— GIVEN Maruf eats Lunch and Dinner by default and 18 Nov Lunch is confirmed;
WHEN Rabbi adds Maruf's away days 18–19 Nov; THEN 201, and the November grid
shows Maruf 0 ✗ in every Lunch and Dinner on 18–19 Nov, the confirmed one
included, with nothing skipped.
Web acceptance: `web/tests/acceptance/away-days-test.ts` › the owner adds
away days on a member's page — Rabbi opens Maruf's page, presses Add away
days, picks 18–19 Nov, saves; the Away days card shows "18–19 Nov 2026" and
"Added by Rabbi".

Design choices approved with the sketch (11 Dec 2026): the owner or a
manager's Cancel cancels the whole away days, past days included; the form
is taken out into `meals/away-form.gts`; away days reaching before today's
month mark the grids to read again; confirmed days that come back get the
default through `put_entry`; the card's words are Away days, Added by …,
Add away days, No away days., "Add/Change Maruf's away days".

### B11 — The Away days card on a member's page

- [x] T11.1 integration — `GET /away-days?membership_id=` ✅ from Hijam gives Maruf's away days, latest first, with `added_by`
- [x] T11.2 web integration — the card lists the member's away days latest first ✅ ("18–19 Nov 2026 · Visiting family", "Added by Rabbi") with Change and Cancel; none reads "No away days."
- [x] T11.3 web integration — Add away days opens "Add Maruf's away days" with no earliest date; Save sends `membership_id`, `first_day`, `last_day`; the new row shows from the answer with no read ✅
- [x] T11.4 web integration — Change fills the form from the row and sends only what differs; the row shows the answer ✅
- [x] T11.5 web integration — Cancel asks "Cancel Maruf's away days 18–19 Nov?", Cancel them sends the cancel, and the row goes with no read ✅
- [x] T11.6 web unit — `withAway(list, away)` ✅ (`utils/away.ts`): adds latest first, replaces the same id, drops a cancelled one
- [x] T11.7 web acceptance — the owner's visit to a member's page reads `away-days?membership_id=` once, with the stays; a member on anyone's page sees no card and reads no away days ✅

### B12 — Past days by the owner or a manager are Not eating, confirmed sessions included

- [x] T12.1 unit — `test_staff_away_days_write_past_and_confirmed_meals` ✅ (`test_away.py`): Rabbi adds Maruf's 18–19 Nov; every Lunch and Dinner is own 0 ✗, confirmed 18 Nov Lunch included; `skipped` is empty
- [x] T12.2 unit — `test_staff_past_away_days_change_billable_meals_at_once` ✅: Maruf's November billable meals drop by the confirmed meal 18 Nov Lunch
- [x] T12.3 unit — `test_a_manager_moves_away_days_into_the_past` ✅: Hijam changes Maruf's 21–23 Nov to start 18 Nov; 18–20 Nov become Not eating, confirmed 18 Nov Lunch included
- [x] T12.4 web unit — away days reaching before today's month mark the grids to read again ✅ (meals service); within this month, the grid takes the answer and reads nothing
- [ ] T12.5 unit — each meal changed is in history _(not selected: `put_entry` writes it, T9.2 checks it)_
- [ ] T12.6 unit — a member is still refused before today _(not selected: T7's existing test holds)_

### B13 — Days taken out go back to the usual meals

- [x] T13.1 unit — `test_a_confirmed_day_taken_out_gets_the_default_written` ✅: Rabbi shortens Maruf's 18–19 Nov to 19 Nov; confirmed 18 Nov Lunch is own 1 (his default) with no mark (no guest: one with a guest already came back through `put_back`, so it couldn't fail first)
- [x] T13.2 unit — `test_an_unconfirmed_past_day_taken_out_counts_the_default_again` ✅: 18 Nov Lunch's entry is removed and Maruf's default counts in it
- [x] T13.3 unit — `test_staff_cancel_cancels_the_whole_away_days` ✅: Rabbi cancels Maruf's 18–23 Nov on 21 Nov; the row is cancelled and every day comes back (18 Nov Lunch with the default written)
- [ ] T13.4 unit — a later day counts what is planned _(not selected: `put_back`, T5's existing test holds)_

### B14 — The owner and every manager manage anyone's, the owner's included

- [x] T14.1 integration — Hijam adds, changes and cancels Rabbi's away days, and Rabbi does Hijam's ✅: 201, 200, 200 (parameterised)

No new 403, 404 or 422 tests: no endpoint is added, and T10.1–T10.4 and
T8.1 still cover them.

## Group 4 — Past days by request

Backend acceptance: `backend/tests/meals/test_api.py::test_a_member_asks_for_past_away_days_and_a_manager_approves`
— GIVEN Maruf eats Lunch and Dinner by default and 18 Nov Lunch is confirmed;
WHEN Maruf adds 18–19 Nov (201, waiting, no meal written), Hijam reads the
away requests and approves his; THEN 200, the away days are approved and
decided by Hijam, November's grid shows Maruf 0 ✗ in every Lunch and Dinner
on 18–19 Nov, the confirmed one included, and the requests list is empty.
Web acceptance: `web/tests/acceptance/away-days-test.ts` › a manager
approves an away request on Home — Hijam on Home sees Needs you with "Maruf ·
Away 18–19 Nov", presses Approve; one approve is sent and the row goes with
nothing read again.

Design choices approved with the sketch (12 Dec 2026): a request row names
the member through `added_by`; a request blocks overlapping away days;
changing a request or declined days is 409; the words "Days before today
wait for the owner or a manager." and "Maruf · Away 18–19 Nov · note".
`test_away_days_are_refused_and_nothing_saved` loses its "before today" case
(B7 said 400 "until B15"), and `AWAY_FROM_TODAY` goes.

### B15 — A member's past days are a request: nothing changes until answered

- [x] T15.1 unit — `test_a_members_past_days_are_a_request_with_nothing_written` ✅ (`test_away.py`): Maruf adds 18–23 Nov on 21 Nov; the row is pending, no meal is written, the answer has no `today` or `month` change and nothing skipped
- [x] T15.2 unit — `test_a_request_blocks_overlapping_away_days` ✅: with Maruf's request 18–19 Nov, adding 19–22 Nov is 409 "Maruf is already away 18–19 Nov 2026."
- [x] T15.3 unit — `test_a_member_cancels_their_request` ✅: the request is cancelled whole; no meal changes
- [x] T15.4 unit — `test_waiting_or_declined_away_days_cant_be_changed` ✅ (parameterised): 409 "These away days wait for the owner or a manager. Cancel them and ask again." / "These away days were declined."
- [x] T15.5 unit — `test_a_request_doesnt_make_anyone_away` ✅: with Maruf's request covering today, his default counts and he can still change today's meals
- [x] T15.6 web integration — I'm away has no earliest day and says "Days before today wait for the owner or a manager." ✅
- [x] T15.7 web integration — the dialog's rows ✅: "Waiting for the owner or a manager" with Cancel only; "Declined" with no buttons
- [x] T15.8 web integration — the Away days card shows the same tags and buttons ✅

### B16 — The owner and managers approve or decline away requests

- [x] T16.1 integration — `GET /away-days/requests` ✅ from Hijam: the home's waiting requests only, oldest first, each with `added_by`
- [x] T16.2 unit — `test_approving_writes_the_meals_in_the_same_save` ✅: Hijam approves Maruf's 18–19 Nov; approved, decided by Hijam at 10:00; every Lunch and Dinner 0 ✗, confirmed 18 Nov Lunch included; nothing skipped
- [x] T16.3 unit — `test_declining_keeps_the_request_and_writes_nothing` ✅: declined, decided by Hijam; no meal written
- [x] T16.4 unit — `test_answers_are_kept_in_history` ✅ (parameterised approve/decline): an `absence` update with the old and new status, by Hijam
- [x] T16.5 unit — `test_a_member_asks_again_after_a_decline` ✅: declined 18–19 Nov doesn't block a new request for the same days
- [x] T16.6 unit — `test_absence_decided_checks` ✅ (`test_models.py`): the database refuses `decided_by` without `decided_at`, and a pending row with `decided_at`
- [x] T16.7 web integration — Change requests lists away requests under meal requests ✅ ("Maruf · Away 18–19 Nov · Visiting family", Approve, Decline); the count tag counts both
- [x] T16.8 web integration — Approve or Decline ✅ (parameterised) sends one request and the row goes; an approval's answer shows on Home (Maruf away until …) with nothing read again; the member's away days are read again when next shown (added while building: a declined request's cached list would still say waiting)
- [x] T16.9 web acceptance — Home and Meals read the away requests on every visit for the owner and managers; a member's Meals reads none ✅

### B17 — Answered, cancelled or overlapping requests are refused; members can't answer

- [x] T17.1 unit — `test_answering_a_request_no_longer_waiting_is_refused` ✅ (parameterised approve/decline × approved/declined/cancelled): 409 "This away request was already answered or cancelled.", nothing changed
- [x] T17.2 unit — `test_approving_a_request_that_now_overlaps_is_refused` ✅: approved away days 19 Nov saved straight in the database; approving 18–19 Nov is 409 and nothing changes
- [x] T17.3 integration — a member's `GET /away-days/requests`, approve and decline ✅: 403 (parameterised)
- [x] T17.4 integration — another home's request, and an unknown id, on approve and decline ✅: 404 (parameterised)
- [x] T17.5 integration — approve and decline with an id that isn't a UUID ✅: 422 (each endpoint's one 422; `GET /away-days/requests` takes no input)
- [x] T17.6 web integration — a refused Approve (409) shows the message on the card and keeps the row ✅

## Group 5 — Guests over the range, Members tag and grid shading

Backend acceptance: `backend/tests/meals/test_api.py::test_away_days_show_on_members_and_the_grid`
— GIVEN Maruf eats Lunch and Dinner by default and today is 21 Nov; WHEN
Hijam adds Maruf away 20–22 Nov with 1 guest meal at Dinner; THEN Rabbi's
`GET /members` shows Maruf `away_until` 22 Nov and the others null, and
November's grid lists Maruf's away days 20–22 Nov with Dinner 0 ✗ and 1
guest on each of those days.
Web acceptance: `web/tests/acceptance/away-days-test.ts` › everyone sees who
is away on Members and the meal grid — Maruf, a member, sees "Away until
22 Nov" on his row in Members, and on Meals his cells on 20–22 Nov are
shaded and read "away".

Design choices approved with the sketch (12 Dec 2026): a request refuses
guest meals with 400; a change's guests cover every away day (for a member,
today and later); `away_until` is filled in `member_out` and
`member_public_out`; the grid's away days carry `id`; the form reads
sessions through the cached `readSessions()`; shading uses the `bg-page`
tint.

### B18 — Guest meals per session over every away day

- [x] T18.1 unit — `test_away_days_set_guest_meals_on_every_day` ✅ (`test_away.py`): Hijam adds Maruf 20–22 Nov with Dinner 1; every Dinner is own 0 ✗ with 1 guest; 21 Nov Lunch keeps its saved 2 guests
- [x] T18.2 unit — `test_a_change_sets_guest_meals_on_every_away_day` ✅: Hijam changes only the guests of Maruf's 18–22 Nov; every day gets Dinner 1, past and confirmed days included
- [x] T18.3 unit — `test_a_members_guest_meals_start_today` ✅: Maruf changes the guests of his 19–23 Nov on 21 Nov; 21–23 Nov get Dinner 1, 19–20 Nov keep theirs, and nothing before today is listed as skipped
- [x] T18.4 unit — `test_a_request_cant_set_guest_meals` ✅: Maruf adds 18–19 Nov (a request) with guests: 400 "Guest meals can't be set on days that wait for the owner or a manager.", nothing saved
- [x] T18.5 unit — `test_guest_meals_in_an_off_or_unknown_session_are_refused` ✅ (parameterised): off is 400 "Breakfast is off in this home."; another home's or an unknown session is 404; nothing saved
- [x] T18.6 integration — `POST /away-days` ✅ and `PATCH` with a bad guest count (-1, 0.3) or a session twice: 422 (parameterised)
- [ ] T18.7 unit — left empty, saved guest meals stay _(not selected: T2.1 and T18.1 cover it)_
- [x] T18.8 web integration — the away form has a Guest meals field per session that is on; Save sends only the typed ones, on add and on change ✅ (parameterised)
- [x] T18.9 web integration — a member's From before today hides the guest fields ✅
- [ ] T18.10 web — a refused guest count shows in the form _(not selected: the form's refusal line is T7.x's, the same code)_

### B19 — Members shows "Away until 15 Dec" to everyone

- [x] T19.1 integration — `GET /members` ✅ gives `away_until` (Maruf 22 Nov, the others null) to a member and to Hijam (parameterised by viewer)
- [x] T19.2 integration — changes Phase 3b T3.1 ✅ (`test_members_answer_a_member_200_with_the_public_fields_only`): the exact field list gains `away_until`
- [x] T19.3 web integration — the members' directory shows "Away until 22 Nov" on Maruf's row only ✅
- [x] T19.4 web integration — the staff members list shows the same tag ✅

### B20 — The grid shades away days, read "away", and an answer updates them

- [x] T20.1 integration — `GET /meals?month=2026-11` ✅ gives Maruf's grid `away` days that touch November (30 Oct–2 Nov and 20–22 Nov, each with `id`); his cancelled, waiting and declined ones are left out; Hijam's list is empty
- [x] T20.2 web integration — the grid shades Maruf's cells on his away days, with "away" for screen readers; other cells aren't shaded ✅
- [x] T20.3 web unit — `gridWithAway` ✅ (parameterised): adds new away days, replaces changed ones by `id`, removes cancelled ones
- [x] T20.4 web acceptance — Hijam adds away days on Maruf's page, then opens Meals: the cells are shaded, and the month is not read again ✅

### End of phase

- [x] E2E — `web/e2e/away-days.spec.ts` ✅, as in plan.md

## Group 6 — Home shows away days and plans

Backend acceptance: `backend/tests/meals/test_api.py::test_today_lists_coming_away_days_and_my_last_planned_day`
— GIVEN today is 21 Nov; Maruf is away 20–22 Nov, Hijam 26–27 Nov, and
Sadia's 24 Nov waits as a request; Rabbi planned Not eating on 25 Nov;
WHEN Rabbi reads `GET /meals/today`; THEN `away` is Maruf 20–22 Nov then
Hijam 26–27 Nov (each with `id`), and `my_planned_until` is 25 Nov.
Web acceptance: `web/tests/acceptance/away-days-test.ts` › Home shows
coming away days and my away days and plans on the buttons — Maruf, away
20–22 Nov with a plan on 25 Nov, sees "Away: Maruf, 20–22 Nov; Hijam,
26–27 Nov", "I'm away · until 22 Nov" and "Plan days · until 25 Nov".

Design choices approved with the sketch (13 Dec 2026): `away` items are
`id`, `membership_id`, `first_day`, `last_day` (the name comes from
`today.members`); the line reuses `daysText` ("30 Nov – 2 Dec"); each away
days listed on its own; the plan, undo and away answers carry
`my_planned_until`, and a grid save of my own later day marks `today`
stale; the buttons show their state in words and tint, no `aria-pressed`.
No new endpoint or input: no new 403, 404 or 422.

### B21 — Home's line lists away days from today to the month end

- [x] T21.1 unit — `test_todays_meals_list_away_days_from_today_to_the_month_end` ✅ (`test_service.py`): Maruf 20–22 Nov and Hijam 26 Nov–2 Dec are listed, earliest first, with `id`; Sadia's 10–15 Nov, Karim's 1–3 Dec, a cancelled one and a pending one are not
- [x] T21.2 unit — `test_todays_meals_leave_out_away_days_of_members_not_living_here_today` ✅: Lina, who moves in on 25 Nov with away days 27–28 Nov, isn't listed
- [x] T21.3 web unit — `awayText` ✅ (parameterised): one ("Away: Maruf, 20–22 Nov"), two in turn, one day ("Hijam, 26 Nov"), across months ("Hijam, 30 Nov – 2 Dec"), none → null. **Changes T4.2** (`awayTodayText` is replaced)
- [x] T21.4 web integration — Today's meals shows the line, and no line when `away` is empty. **Changes T4.3** ✅ (the words)
- [x] T21.5 web unit — `todayWithAway` ✅ (parameterised): adds new approved ones, replaces by `id`, drops cancelled and next month's ones, sorts earliest first
- [x] T21.6 web integration — after I save away days on Home, the line comes from the answer with no second read. **Changes T4.4** ✅ (the words)
- [x] T21.7 — **changes** the words only, in the group 2 web acceptance test (`away-days-test.ts`), group 4's approval test (`change-requests-test.gts`) and the e2e (`away-days.spec.ts`) ✅

### B22 — I'm away… shows I'm away today

- [x] T22.1 web integration — My meals today's button reads "I'm away · until 22 Nov" while `away_until` is set, and "I'm away…" when it isn't ✅ (parameterised)
- [ ] T22.2 backend _(not selected: `away_until` is built and tested, T4.1)_

### B23 — Plan days… shows my last planned day

- [x] T23.1 unit — `test_my_planned_until_is_my_last_answered_day_after_today` ✅ (`test_service.py`): Rabbi answered eating on 21 Nov (today), Not eating on 24 Nov and eating on 26 Nov; the answer is 26 Nov
- [x] T23.2 unit — `test_my_planned_until_counts_my_answers_in_sessions_on_off_my_away_days` ✅ (parameterised): only answers on my away days, only in an off session, only saved but not answered, only another member's answers, or nothing → null
- [x] T23.3 unit — `test_my_planned_until_is_null_for_someone_not_living_here_today` ✅
- [x] T23.4 unit — `test_a_plan_and_an_undo_answer_my_planned_until` ✅ (`test_eating.py`, parameterised): a plan on 26 Nov → 26 Nov; undoing it → null
- [x] T23.5 unit — `test_away_days_answer_my_planned_until` ✅ (`test_away.py`): Rabbi planned 26 Nov; adding his away days 25–27 Nov answers null
- [x] T23.6 web integration — Plan days… reads "Plan days · until 25 Nov" while `my_planned_until` is set, and "Plan days…" when it isn't ✅ (parameterised)
- [x] T23.7 web integration — after a Plan days save, the button shows the answer's date with no second read ✅
- [x] T23.8 web integration — after I save away days, the button shows the answer's `my_planned_until` ✅
- [x] T23.9 web acceptance — the owner saves their own cell on a later day on the grid, then opens Home ✅: today is read again (the only time)
