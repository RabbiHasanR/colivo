# Phase 3 — Meals and Cost per Meal: Validation

Setup from a clean checkout: `cp .env.example .env`, `docker compose up -d`,
`cd backend && uv sync && uv run alembic upgrade head`,
`cd web && pnpm install --frozen-lockfile`. `alembic upgrade head` must
apply this phase's migrations cleanly to a Phase 2 database that has homes
with rooms, members, a past member, an owner who doesn't live in the home
and a person in two homes.

## Behaviours

**Gate 1** of [testing.md](../testing.md#spec-time-feature-spec). Money
against the October 2026 spreadsheet: the cost per meal is checked with
October's grocery total passed in (B24), since groceries arrive in
Phase 4. Phase 1, 1b, 1c and 2 behaviours still hold.

### Meal sessions

- B1 — Every home has Breakfast, Lunch and Dinner, once each; a new home,
  and every home that existed before this phase, starts with Lunch and
  Dinner on and Breakfast off, breakfast counting as half a meal and lunch
  and dinner as 1. [backend]

### Logging meals

- B2 — A member sets their own meals for each of today's sessions on Home
  (My meals today), in half-meal steps from 0 to 1, and saving again
  changes the same entry; Today's meals updates at once. [backend] [web]
- B3 — A member sets their guest meals for a session apart from their own,
  0 or more in half-meal steps; both are their meals. [backend] [web]
- B4 — Own meals other than 0, 0.5 or 1, or guest meals below 0 or not in
  half steps, are refused with a clear message (422). [backend] [web]
- B5 — A member can't change meals for a day that has ended in the home's
  time zone: "This day has ended. Ask the owner or a manager to change it."
  (400). Later days are open up to the end of next month. [backend] [web]
- B6 — A member changes only their own meals; changing another member's is
  refused (403). [backend]
- B7 — Meals are only for a day the member lives in the home: before they
  joined, after they left, or for an owner who doesn't live there, they are
  refused (400), and My meals today doesn't show. [backend] [web]
- B8 — A session that is off takes no meals (400). [backend]
- B9 — Home shows Today's meals: each member who lives there today, their
  meals per session and in total, and Cook for per session (own + guests,
  without weights). While only one person lives in the home it shows "Only
  you so far…". [backend] [web]
- B10 — Every change to a meal entry is kept in history, with who made it,
  when, and the old and new counts. [backend]
- B11 — Another home's member or session can't be seen or used for meals,
  and the answer doesn't reveal they exist (404). [backend]

### Meal grid

- B12 — Everyone sees the meal grid for a month: a row per date, a column
  per member and session ("Rabbi L"), each cell "own+guests" ("1+1", or
  "1" with no guests), a day total, and a Month row per column; totals here
  count logged meals without weights. [backend] [web]
- B13 — The grid has the members who lived in the home that month, and the
  sessions that are on or have meals that month. [backend]
- B14 — The month choice shows any month from the home's first month to
  next month; any other month is refused (400). [backend] [web]
- B15 — Clicking a cell opens a popup with Own and Guests steppers and
  Save; a member's own cells open from today on, and other cells don't
  open for a member. [web]
- B16 — The owner or a manager changes any member's meals from the grid,
  on any date from the home's first month to the end of next month, a day
  that has ended included. [backend] [web]

### Home guests and confirmation

- B17 — The owner or a manager sets home guests for a date and session;
  they show in the grid's Home guests column and in Today's meals, and
  count in Cook for. [backend] [web]
- B18 — Home guests are whole numbers, 0 or more; anything else is refused
  with a clear message (422). [backend] [web]
- B19 — The owner or a manager confirms a session of a date, or every
  waiting session of today at once ("Confirm today's meals"); it shows
  "Confirmed by Rabbi · 2:10 pm", and a waiting one "Waiting · not counted
  yet". [backend] [web]
- B20 — A session can't be confirmed before its date (400); a confirmation
  is never undone, and confirming again keeps the first one. [backend]
- B21 — Once a session is confirmed, a member can't change their meals in
  it: "Lunch was confirmed by Rabbi, so only the owner or a manager can
  change it now." (400). The owner or a manager still can; it counts at
  once and is kept in history. [backend] [web]
- B22 — A member can't set home guests or confirm a session (403), and
  sees no Confirm buttons and no home-guest popup. [backend] [web]
- B23 — Billable meals count only confirmed sessions: each member's own +
  guests × the session's weight that month, home guests left out; the grid's
  By member table shows each member's and the home's billable meals.
  [backend] [web]
- B24 — Cost per meal = grocery spending ÷ the home's billable meals, 0 when
  there are none (home guests only, or no meals). October 2026, all
  sessions confirmed at weight 1: ৳10,430 ÷ 107 meals = ৳97.4766…, shown
  ৳97.48; Rabbi's 28 meals cost ৳2,729.35, Hijam's 33 ৳3,216.73, Maruf's 46
  ৳4,483.93, to the paisa. [backend]
- B25 — Until groceries are recorded (Phase 4), the Cost per meal card and
  the grid's Live cost per meal show "—" with "Shows after the first
  groceries", and the grid shows the billable meals. [backend] [web]

### Meal sessions on Home rules

- B26 — The owner turns Breakfast, Lunch and Dinner on or off on Home rules;
  from today a session that is off leaves Today's meals and My meals today,
  takes no meals or confirmations, and keeps its past meals in the grid.
  [backend] [web]
- B27 — At least one session stays on: "Keep at least one meal session on."
  (400). [backend] [web]
- B28 — The owner sets breakfast to count as half a meal or 1 meal; the
  change applies to the whole month it is made in, and earlier months'
  billable meals keep their weight. [backend] [web]
- B29 — A weight other than half a meal or 1 meal is refused (422).
  [backend]
- B30 — Only the owner changes meal sessions: managers and members see
  them as text, and their change is refused (403). [backend] [web]
- B31 — Every change to the meal sessions is kept in history. [backend]

## Automated checks

| Check                     | Command                                                                                                                                     | Pass criteria                                                                |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| Fast tests                | `make test-fast`                                                                                                                            | All pass; backend under 60 s, web under 90 s                                 |
| All tests with end-to-end | `docker compose up -d && make test`                                                                                                         | All pass, every earlier journey and the meals journey included; none skipped |
| Lint                      | `make lint`                                                                                                                                 | Ruff, pyright, ESLint, ember-template-lint, Stylelint, Glint clean           |
| Format                    | `make format-check`                                                                                                                         | Ruff format and Prettier report no changes                                   |
| No missing migration      | `make backend-migrations-check` (back up the dev database first)                                                                            | "No new upgrade operations detected"                                         |
| Migrations up and down    | `cd backend && uv run alembic downgrade base && uv run alembic upgrade head` on the test database                                           | Both succeed                                                                 |
| Phase 2 data migrates     | `alembic downgrade b3e8d15f40c7`, seed homes with rooms, members, a past member and an owner who doesn't live there, `alembic upgrade head` | Succeeds; every home has three sessions (Lunch, Dinner on) and their weights |
| Value sets match enums    | The CHECK-vs-`StrEnum` test for `MealSessionKind` and the new `ChangeEntity` values                                                         | Passes                                                                       |
| Contract and web types    | `make api-export api-types && git diff --exit-code api/ web/app/data/types/`                                                                | No diff                                                                      |
| Web build                 | `cd web && pnpm build`                                                                                                                      | Succeeds                                                                     |
| CI                        | `CI OK` on the pull request                                                                                                                 | Green                                                                        |

## TDD record

Every group's section in `tests.md` (groups 2–5) is complete: each selected
test is ✅, each unticked test has its reason, and no `xfail` or `test.todo`
mark is left. Any earlier test changed by this phase (for example Home's
"Today's meals" empty state, or sign-up creating the sessions) is named in
`tests.md` with what changed and why, and was approved at Gate 2. Group 1
is groundwork and has no tests.

## Manual checks

1. **End-to-end walkthrough against the design.** As Rabbi (owner, Room A),
   with Hijam (manager) and Maruf (member) in Room B: on Home
   (`WebDashboard.html`) set your lunch to 1 and dinner to 1 with My meals
   today; Today's meals and Cook for update. Log in as Maruf
   (`WebMemberHome.html`): set lunch 0, dinner 1; open the meal grid
   (`WebMeals.html`) and add a guest to tomorrow's dinner from the popup
   ("1+1"); yesterday's cell doesn't open. As Hijam (`WebManagerHome.html`)
   add a home guest to today's dinner: Cook for rises by 1 and By member
   doesn't. Confirm lunch: "Confirmed by Hijam · …"; as Maruf, lunch is
   locked with the design's sentence. As Hijam change Maruf's confirmed
   lunch: it counts at once and is in history. Press Confirm today's meals:
   dinner is confirmed too. By member shows billable meals; the cost card
   shows "—".
2. **Sessions and weights.** As Rabbi, on Home rules (`WebSettings.html`)
   turn Breakfast on at half a meal: it appears in My meals today, Today's
   meals and the grid. Log and confirm a breakfast: each member's billable
   meals rise by 0.5. Change breakfast to 1 meal: this month's billable
   meals change, last month's don't. Turn Breakfast off: its past meals
   stay in this month's grid. Try to turn every session off: refused. As
   Hijam and Maruf the card is text.
3. **Dates.** Choose last month and next month on the grid; the month after
   next isn't offered. As Maruf, a date after his stay ends or after next
   month can't be changed.
4. **Widths.** Home (each role), the meal grid with its popup, and Home
   rules at **320px, 768px and 1280px**, in the light scheme (the design's
   only one): no horizontal page scroll, the grid scrolls in its own box
   with the date column readable, steppers and cells are at least 44×44px.
5. **Keyboard only.** Change your own meals on Home, open a grid cell,
   change own and guests, save, and confirm a session, using only the
   keyboard: visible focus ring, logical order, the popup traps and returns
   focus, and errors are read out.
6. **Polish and Lighthouse.** Lighthouse (mobile) on Home and the meal
   grid: no accessibility or best-practice failures, no console errors, no
   third-party requests, and the wording matches
   [Screens](requirements.md#screens). With the Network tab open, tapping a
   stepper several times makes one save, and nothing is read again after it.

## Done means

- Every automated check above passes and every manual check is done.
- `specs/data-model.md` (this phase's tables marked _built_ and matching
  the migrations), `specs/tech-stack.md` (**Decided in Phase 3**, the
  `meals` module, known limitations), `README.md`, `specs/roadmap.md`
  (Phase 3 complete), `colivo-design/requirements.md` (a change line on
  FR-106 for the fixed order and breakfast-only weight) and `CHANGELOG.md`
  are updated.
- `api/openapi.json` is current.
- No secrets, `.env` or database files are committed.
