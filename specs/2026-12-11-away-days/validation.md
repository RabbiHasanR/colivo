# Phase 3c — Away Days: Validation

Setup from a clean checkout: `cp .env.example .env`, `docker compose up -d`,
`cd backend && uv sync && uv run alembic upgrade head`,
`cd web && pnpm install --frozen-lockfile`. `alembic upgrade head` must
apply this phase's migrations cleanly to a Phase 3b database that has a
member who left and came back, a past member, an owner who doesn't live in
the home, planned meals, and confirmed meal sessions.

## Behaviours

**Gate 1** of [testing-workflow.md](../testing-workflow.md#spec-time-feature-spec).
No money moves in this phase, so nothing is checked against the October
2026 spreadsheet; billable meals change only through B2, B12 and B13.
Phase 1, 1b, 1c, 2, 3 and 3b behaviours still hold, except where B6 adds a
refusal to a member's own meal change and to Plan days.

### I'm away: a member's own (group 2)

- B1 — A member adds away days for themselves, from today or later to a
  last day, with an optional note, and sees them in their I'm away list.
  [backend] [web]
- B2 — On those days every session that is on becomes Not eating for them
  (own 0, ✗); guest meals already saved stay. Today's sessions already
  closed or confirmed are left as they are and listed ("Lunch today was
  already closed: ask to change"). Home's Cook for and the grid change
  from the answer, with no second read. [backend] [web]
- B3 — A default meal never counts on an approved away day: not in the
  live count, not when the session is confirmed, and not in a session
  added or turned on while the member is away. [backend]
- B4 — Home shows "Away today: Maruf, until 15 Dec" to everyone, one line
  for everyone away today; nobody away, no line. [backend] [web]
- B5 — The member changes the dates and note of their away days, or
  cancels them, for today and later only; the past part stays (cancelling
  8–15 Dec on 11 Dec leaves 8–10 Dec). Days that stop being away go back
  to the usual meals: the default counts again on today, later days count
  what is planned, saved guest meals stay. [backend] [web]
- B6 — On an away day a member's own meal change, ✓ I'm eating and ✗ are
  refused with "You're away on 12 Dec. Shorten your away days first.", and
  Plan days skips those days with the reason "away". [backend] [web]
- B7 — Away days are refused with a clear message, and nothing is saved,
  when the last day is before the first (422), they are longer than 92
  days (400), a day is outside the member's stay (400), a member's start
  is before today (400, until B15), or they overlap that member's other
  away days or request (409 "Maruf is already away 12–14 Dec."). [backend]
  [web]
- B8 — A note over 200 characters is refused (422); a blank note is saved
  as none. Only the member, the owner and managers see the note; others
  see the dates. [backend] [web]
- B9 — Every add, change and cancel is kept in history (who, when, the old
  and new dates, note and status), and every meal it writes or puts back
  is in the meal's history. Cancelled away days are kept, not deleted.
  [backend]
- B10 — A member naming another member, or changing another member's away
  days, is refused (403); another home's member or away days answer 404,
  and nothing of them is shown or changed. [backend]

### The owner and managers manage anyone's (group 3)

- B11 — On a member's page the owner and managers see an Away days card,
  latest first, with who added each and the note, and add, change and
  cancel that member's away days, past days included; a member sees no
  card on anyone's page. [backend] [web]
- B12 — Past days added by the owner or a manager are Not eating in every
  session that is on, confirmed sessions included; the month's billable
  meals change at once, and each meal changed is in history. [backend]
  [web]
- B13 — Days the owner or a manager takes out of away days go back to the
  usual meals: on a confirmed day the member's default is written as their
  meals, as confirming would have; on an unconfirmed day today or earlier
  the default counts again; later days count what is planned. [backend]
- B14 — The owner and every manager manage anyone's away days, the owner's
  and managers' included, as they change anyone's meals (FR-09). [backend]
  [web]

### Past days by request (group 4)

- B15 — Away days a member adds that start before today are a request:
  nothing changes until it is answered, the dialog says "Waiting for the
  owner or a manager", and the member can cancel it. [backend] [web]
- B16 — The owner and managers see away requests on Home's Needs you and
  Meals' Change requests, and approve them, which writes the meals as in
  B12 in the same save, or decline them; the member sees "Declined" and
  can ask again. [backend] [web]
- B17 — Answering a request already answered or cancelled, or approving
  one that now overlaps other away days, is refused (409) with nothing
  changed; a member can't see or answer requests (403). [backend] [web]

### Guests over the range and everyone sees it (group 5)

- B18 — Adding or changing away days can set guest meals per session for
  every away day (a member: today and later; the owner and managers: any
  day); left empty, saved guest meals stay; a bad count is refused (422).
  [backend] [web]
- B19 — Members shows an "Away until 15 Dec" tag on the row of anyone away
  today, to everyone. [backend] [web]
- B20 — The meal grid shades a member's cells on their away days, read
  "away" by a screen reader, and a change's answer updates the shading
  with no second read. [backend] [web]

### Home shows away days and plans (group 6)

_Added on 13 Dec 2026, after the manual checks: Home shows coming away days
too, and a member's own away days and plans on its buttons. Changes B4._

- B21 — Home shows everyone one line, "Away: Maruf, 12–15 Dec; Hijam,
  20–22 Dec", for each member's approved away days from today to the end
  of this month, earliest first (one day: "Maruf, 12 Dec"; across months:
  "30 Dec – 2 Jan"); waiting requests don't show; nobody away, no line. It
  comes with today's meals, with no other read. Changes B4. [backend]
  [web]
- B22 — On my Home, **I'm away…** is pressed and reads "I'm away · until
  15 Dec" while I'm away today; otherwise it is the plain button. [web]
- B23 — On my Home, **Plan days…** is pressed and reads "Plan days · until
  20 Dec" when I answered a meal on a day after today this month, away
  days not counted; the date is the last such day. It comes with today's
  meals, with no other read. [backend] [web]

## Automated checks

| Check                     | Command                                                                                           | Pass criteria                                                                 |
| ------------------------- | ------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| Fast tests                | `make test-fast`                                                                                  | All pass; backend under 60 s, web under 90 s                                  |
| All tests with end-to-end | `docker compose up -d && make test`                                                               | All pass, every earlier journey and `web/e2e/away-days.spec.ts`; none skipped |
| Lint                      | `make lint`                                                                                       | Ruff, pyright, ESLint, ember-template-lint, Stylelint, Glint clean            |
| Format                    | `make format-check`                                                                               | Ruff format and Prettier report no changes                                    |
| No missing migration      | `make backend-migrations-check` (back up the dev database first)                                  | "No new upgrade operations detected"                                          |
| Migrations up and down    | `cd backend && uv run alembic downgrade base && uv run alembic upgrade head` on the test database | Both succeed                                                                  |
| Phase 3b data migrates    | `alembic downgrade 4d733c08d8b1` (Phase 3b's head), seed the homes above, `alembic upgrade head`  | Succeeds; every meal entry, default and stay is unchanged                     |
| Value sets match enums    | `test_every_check_matches_its_enum`                                                               | Passes, with `AbsenceStatus` and `ChangeEntity.ABSENCE`                       |
| Contract and web types    | `make api-export api-types && git diff --exit-code api/ web/app/data/types/`                      | No diff                                                                       |
| Web build                 | `cd web && pnpm build`                                                                            | Succeeds                                                                      |
| CI                        | `CI OK` on the pull request                                                                       | Green                                                                         |

## TDD record

Every group's section in `tests.md` (groups 2–6) is complete: each selected
test is ✅, each unticked test has its reason, and no `xfail` or
`test.todo` mark is left. Every earlier test this phase changes (Phase 3b's
T3.1, which pins a member's `GET /members` fields, and T1.2 if the
directory's columns change) is named in `tests.md` with what changed and
why, and was approved at Gate 2. Group 1 is groundwork and has no tests.

## Manual checks

1. **End-to-end walkthrough against the design.** As Rabbi (owner,
   Room A), with Hijam (manager) and Maruf (member) in Room B:
   - Log in as Maruf: on Home (`WebMemberHome.html`) press **I'm away…**,
     from today for three days, note "Visiting family". Today's open
     sessions show ✗ 0; a session already closed today is listed as
     skipped. Cook for drops by Maruf's meals.
   - Log in as Hijam: Home shows "Away today: Maruf, until …" without the
     note; Members (`WebMembers.html`) shows the "Away until …" tag; the
     meal grid (`WebMeals.html`) shades Maruf's three days.
   - As Maruf, ✓ I'm eating on today's dinner: refused, pointing to
     shortening. Cancel the away days: today's default counts again.
   - As Maruf, add away days from two days ago: "Waiting for the owner or
     a manager"; nothing on the grid changes.
   - As Hijam, approve it on Home's Needs you: the confirmed sessions of
     those days show Maruf 0, the month's billable meals drop.
   - As Rabbi, on Maruf's page (`WebMemberDetail.html`), the Away days
     card lists the approved days and who added them; take a confirmed
     day out: Maruf's default is written back there.
   - Add away days with 1 guest at dinner: every away day's dinner shows
     0 + 1.
   - Group 6: with Maruf away today and Hijam away later this month,
     Home reads "Away: Maruf, …; Hijam, …" for everyone; Maruf's I'm
     away… reads "I'm away · until …"; after Plan days for next week,
     Plan days… reads "Plan days · until …".
2. **Responsive:** Home with the I'm away dialog, a member's page with the
   Away days card, Members with the tag and the meal grid with shaded
   days, at **320 px / 768 px / 1280 px**, in light and dark: nothing
   overflows, the dialog fits, the tag wraps under the name on a phone.
3. **Keyboard only:** Tab to I'm away…, fill and save the dialog, Change
   and Cancel an away day, Approve and Decline a request; Escape closes
   the dialog and focus returns to the button.
4. **Polish:** Lighthouse accessibility 100 on Home, Members, a member's
   page and Meals; a screen reader reads "away" on shaded cells and the
   "Away today" line as one sentence; empty states (no away days, no
   requests) read well.

## Done means

- Every automated check above passes and every manual check is done.
- `specs/data-model.md` (`absence` marked _built_ and matching the
  migrations), `specs/tech-stack.md` (**Decided in Phase 3c**, known
  limitations), `README.md` if setup changed, `specs/roadmap.md`
  (Phase 3c complete), `colivo-design/requirements.md` (change lines on
  FR-08 and FR-09) and `CHANGELOG.md` are updated.
- `api/openapi.json` is current.
- No secrets, `.env` or database files are committed.
