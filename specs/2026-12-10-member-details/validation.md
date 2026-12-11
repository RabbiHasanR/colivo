# Phase 3b — Member Details: Phones, Emails and Stays: Validation

Setup from a clean checkout: `cp .env.example .env`, `docker compose up -d`,
`cd backend && uv sync && uv run alembic upgrade head`,
`cd web && pnpm install --frozen-lockfile`. `alembic upgrade head` must
apply this phase's migration cleanly to a Phase 3 database that has a
member who left and came back (two stays with a gap), a past member, an
owner who doesn't live in the home, and confirmed meal sessions.

## Behaviours

**Gate 1** of [testing-workflow.md](../testing-workflow.md#spec-time-feature-spec).
No money moves in this phase, so nothing is checked against the October
2026 spreadsheet; billable meals change only through B10 and B11. Phase 1,
1b, 1c, 2 and 3 behaviours still hold, except Phase 2's B80, which B1–B3
change.

### Phones and emails for everyone (group 2)

- B1 — On Members, every member sees a Phone column with each current
  member's phone, "—" for none; the owner and managers see the same column
  in their table. [backend] [web]
- B2 — On a current member's page, every member sees their phone and
  email, "Not added yet" for one they don't have. [backend] [web]
- B3 — A member still sees no past members, no ID documents and no Status
  or ID columns: a past member's phone and email are never in a member's
  answer. [backend] [web]

### Stays and changed dates (group 3)

- B4 — On a member's page, the owner and managers see a Stays card,
  latest first: "Living here 3 Dec 2026 – now", "Lived here 1 Sep 2026 –
  1 Dec 2026" (to the last day here), and the days between stays as
  "Moved out 2 Dec 2026"; an owner who doesn't live in the home shows "No
  stays" (wording changed after the manual check, 11 Dec 2026). [backend]
  [web]
- B5 — A member sees no Stays card, and asking for anyone's stays is
  refused (403). [backend] [web]
- B6 — The owner or a manager changes a stay's start, or an ended stay's
  last day here; the card shows the new dates, and history keeps who, when
  and the old and new dates. A refused change keeps the card as it was.
  [backend] [web]
- B7 — A change is refused with a clear message, and nothing changes, when
  the day they left is before the start, is after today, or is given for
  the open stay, or when the stay would overlap another of theirs (the
  message points to Undo leaving); one stay may end on the day the next
  starts. [backend] [web]
- B8 — Changing the first stay's start is changing the join date: Joined
  on on Members and on the member's page shows it, from the change's
  answer with no second read, and the Edit form's Joined on follows the
  same rules. [backend] [web]
- B9 — A manager can't change a manager's or the owner's stays (403) and
  sees no Change dates for them; the owner changes anyone's, their own
  included. [backend] [web]
- B10 — Days a change adds to a stay (Change dates or Undo leaving) take
  the own and guest meals the owner or manager enters for each day before
  today and session that is on; any left out are 0, so no usual meal
  counts on a past day nobody said was eaten. Today and later count usual
  meals. A meal on another day, today or later, or in a session that is
  off, is refused (400). The answer says how many meals were written
  (changed with the user, 11 Dec 2026). [backend] [web]
- B11 — Days a change removes from a stay: the member's meals on those
  days are removed and their pending change requests there are declined,
  in the same save, each kept in history; the dialog warns before saving,
  and the answer says how many meals were removed. [backend] [web]
- B11a — Deactivating a member from a past day removes their meals and
  declines their pending requests from that day on, as a shorter stay
  does (found in the manual check, 11 Dec 2026). [backend] [web]
- B12 — Moving the day a stay was left also moves the room stay and bill
  shares that ended on that day. [backend]
- B13 — Another home's member or stay answers 404, and nothing of it is
  shown or changed. [backend]
- B14 — A change with no date, or with a date that isn't a date, is
  refused (422) with a clear message. [backend]

### Undo a leaving (group 4)

- B15 — Undo leaving, on the Moved out line after a stay followed by a
  later one, joins the two into one stay, from the first start to the
  later one's end (or now); with several stays only those two join; the
  days between come back with the meals entered as in B10, and the
  joined-away stay is kept in history. [backend] [web]
- B16 — Undo leaving on the last stay of an inactive member reopens it:
  they are active again and can log in, and the room stay and bill shares
  that ended that day are reopened; the days up to today take the meals
  entered as in B10. [backend] [web]
- B17 — Undoing the last leaving is refused (409), with nothing changed,
  when that room is full now ("Room B is full now") or an active member
  has their name. [backend] [web]
- B18 — Undo leaving shows only on an ended stay; on a stay that hasn't
  ended it is refused (409). [backend] [web]
- B19 — A manager can't undo a manager's leaving (403), and a member
  can't undo anyone's (403). [backend] [web]

### From the manual check (11 Dec 2026)

- B20 — A save that replaces a cached read (rooms, home rules, meal
  sessions, default meals) and is refused leaves the page as it was, and
  the page next time too; a successful one still needs no second read.
  [web]

## Automated checks

| Check                     | Command                                                                                           | Pass criteria                                                                      |
| ------------------------- | ------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| Fast tests                | `make test-fast`                                                                                  | All pass; backend under 60 s, web under 90 s                                       |
| All tests with end-to-end | `docker compose up -d && make test`                                                               | All pass, every earlier journey and `web/e2e/member-details.spec.ts`; none skipped |
| Lint                      | `make lint`                                                                                       | Ruff, pyright, ESLint, ember-template-lint, Stylelint, Glint clean                 |
| Format                    | `make format-check`                                                                               | Ruff format and Prettier report no changes                                         |
| No missing migration      | `make backend-migrations-check` (back up the dev database first)                                  | "No new upgrade operations detected"                                               |
| Migrations up and down    | `cd backend && uv run alembic downgrade base && uv run alembic upgrade head` on the test database | Both succeed                                                                       |
| Phase 3 data migrates     | `alembic downgrade 30cd954ee225` (Phase 3's head), seed the homes above, `alembic upgrade head`   | Succeeds; every stay is unchanged                                                  |
| Value sets match enums    | `test_every_check_matches_its_enum`                                                               | Passes (no new value expected)                                                     |
| Contract and web types    | `make api-export api-types && git diff --exit-code api/ web/app/data/types/`                      | No diff                                                                            |
| Web build                 | `cd web && pnpm build`                                                                            | Succeeds                                                                           |
| CI                        | `CI OK` on the pull request                                                                       | Green                                                                              |

## TDD record

Every group's section in `tests.md` (groups 2–4) is complete: each selected
test is ✅, each unticked test has its reason, and no `xfail` or
`test.todo` mark is left. Every earlier test this phase changes (Phase 2's
T80.2, which pins a member's `GET /members` fields, and T80.3, the
directory's columns) is named in `tests.md` with what changed and why, and
was approved at Gate 2. Group 1 is groundwork and has no tests.

## Manual checks

1. **End-to-end walkthrough against the design.** As Rabbi (owner,
   Room A), with Hijam (manager) and Maruf (member) in Room B:
   - Log in as Maruf: Members (`WebMembers.html`) shows a Phone column
     with Rabbi's and Hijam's phones, and no Past tab; Hijam's page
     (`WebMemberDetail.html`) shows her phone and email.
   - As Rabbi, deactivate Maruf from yesterday, confirm yesterday's lunch,
     then reactivate him from today. Maruf's page shows two stays; the
     grid shows "—" for Maruf yesterday.
   - **Undo leaving** on the first stay: one stay, "… – now"; the grid
     shows Maruf's default meal on yesterday's confirmed lunch, and the
     answer said 1 meal written.
   - **Change dates** on Hijam's stay to start a day later than her
     first meal: the dialog warns; after saving her meal that day is gone
     and the grid shows "—".
   - As Hijam, open Rabbi's page: no Change dates or Undo leaving.
   - Deactivate a member, fill their bed with another member, then Undo
     leaving on the first: "Room B is full now", nothing changed.
2. **Responsive:** Members and a member's page with the Stays card and both
   dialogs at **320 px / 768 px / 1280 px**, in light and dark: the table
   scrolls inside its card, nothing overflows, the dialogs fit.
3. **Keyboard only:** Tab to a stay's Change dates and Undo leaving, open
   and submit each dialog, Escape closes it, focus returns to the button.
4. **Polish:** Lighthouse accessibility 100 on Members and a member's page;
   phone numbers read as one unit by a screen reader; empty states ("No
   stays", "—") read well.

## Done means

- Every automated check above passes and every manual check is done.
- `specs/data-model.md` (the index marked _built_ and matching the
  migration, the Stay corrections decision), `specs/tech-stack.md`
  (**Decided in Phase 3b**, known limitations), `README.md` if setup
  changed, `specs/roadmap.md` (Phase 3b complete),
  `colivo-design/requirements.md` (change lines on FR-92 and the Balance
  visibility rule) and `CHANGELOG.md` are updated.
- `api/openapi.json` is current.
- No secrets, `.env` or database files are committed.
