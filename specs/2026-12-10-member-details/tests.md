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
