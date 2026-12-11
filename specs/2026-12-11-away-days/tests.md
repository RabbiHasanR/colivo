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
- [x] T8.2 unit — `test_a_blank_note_is_saved_as_none` ✅: "   " is stored as null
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
