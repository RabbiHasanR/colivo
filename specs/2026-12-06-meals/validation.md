# Phase 3 — Meals and Cost per Meal: Validation

Setup from a clean checkout: `cp .env.example .env`, `docker compose up -d`,
`cd backend && uv sync && uv run alembic upgrade head`,
`cd web && pnpm install --frozen-lockfile`. `alembic upgrade head` must
apply this phase's migrations cleanly to a Phase 2 database that has homes
with rooms, members, a past member, an owner who doesn't live in the home
and a person in two homes.

## Behaviours

**Gate 1** of [testing-workflow.md](../testing-workflow.md#spec-time-feature-spec). Money
against the October 2026 spreadsheet: the cost per meal is checked with
October's grocery total passed in (B24), since groceries arrive in
Phase 4. Phase 1, 1b, 1c and 2 behaviours still hold.

### Meal sessions

- B1 — Every home has Breakfast, Lunch and Dinner, once each; a new home,
  and every home that existed before this phase, starts with Lunch and
  Dinner on and Breakfast off, breakfast counting as half a meal and lunch
  and dinner as 1. [backend] _(Group 11: the three are a starting set; see B50.)_

### Logging meals

- B2 — A member sets their own meals for each of today's sessions on Home
  (My meals today), in half-meal steps from 0 to 1, and saving again
  changes the same entry; Today's meals updates at once. [backend] [web] _(Group 7: own meals up to 10; see B35.)_
- B3 — A member sets their guest meals for a session apart from their own,
  0 or more in half-meal steps; both are their meals. [backend] [web]
- B4 — Own meals other than 0, 0.5 or 1, or guest meals below 0 or not in
  half steps, are refused with a clear message (422). [backend] [web] _(Group 7: own meals up to 10; see B35.)_
- B5 — A member can't change meals for a day that has ended in the home's
  time zone: "This day has ended. Ask the owner or a manager to change it."
  (400). Later days are open up to the end of next month. [backend] [web] _(Group 8: the lock is the session's closing time; see B36.)_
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
  is never undone, and confirming again keeps the first one. [backend] _(Group 8: a confirmation can be undone before the closing time; see B37, B38.)_
- B21 — Once a session is confirmed, a member can't change their meals in
  it: "Lunch was confirmed by Rabbi, so only the owner or a manager can
  change it now." (400). The owner or a manager still can; it counts at
  once and is kept in history. [backend] [web] _(Group 9: the member asks with a change request; see B40.)_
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
  [backend] [web] _(Group 6: managers too; see B32.)_
- B27 — At least one session stays on: "Keep at least one meal session on."
  (400). [backend] [web]
- B28 — The owner sets breakfast to count as half a meal or 1 meal; the
  change applies to the whole month it is made in, and earlier months'
  billable meals keep their weight. [backend] [web] _(Group 6: any session, any weight; see B33.)_
- B29 — A weight other than half a meal or 1 meal is refused (422).
  [backend] _(Group 6: replaced by B33.)_
- B30 — Only the owner changes meal sessions: managers and members see
  them as text, and their change is refused (403). [backend] [web] _(Group 6: managers too; see B32.)_
- B31 — Every change to the meal sessions is kept in history. [backend]

### Sessions by the owner or a manager (group 6)

- B32 — The owner or a manager manages the meal sessions on Home rules:
  on or off, weights and closing times; members see them as text, and
  their change is refused (403). [backend] [web]
- B33 — A session's weight is any number above 0 up to 10 (breakfast
  starts at half a meal, every other session at 1); 0, a negative number
  or more than 10 is refused (422). A change applies to the whole month it
  is made in, and earlier months keep theirs. [backend] [web]
- B34 — Every session has a closing time in the home's time zone: new and
  existing homes start with Breakfast 7:00 am, Lunch 12:00 pm and Dinner
  6:00 pm; the owner or a manager changes it, from now on. My meals today
  and Today's meals show it ("closes 12:00 pm"). [backend] [web]

### Own meals in any number (group 7)

- B35 — A member's own meals for a session are 0 or more in half-meal
  steps, up to 10, and guest meals stay a separate count; anything else is
  refused with a clear message (422). [backend] [web]

### Confirming and the lock (group 8)

- B36 — A member changes their own meals in a session until its closing
  time on that date, or until it is confirmed, whichever comes first:
  "Lunch closed at 12:00 pm. Ask the owner or a manager to change it."
  (400). Later dates stay open up to the end of next month. [backend] [web]
- B37 — The owner or a manager confirms, in one go, every waiting session
  that is on for one chosen date, a range of dates or a whole month, up to
  today; a date after today is refused (400), and a confirmed session keeps
  its first confirmation. [backend] [web]
- B38 — The owner or a manager undoes a confirmation before the session's
  closing time on its date: it goes back to "Waiting · not counted yet",
  leaves billable meals, and members can change it again. After the closing
  time the undo is refused: "Lunch closed at 12:00 pm, so its confirmation
  stays." (400). The undo is kept in history. [backend] [web]
- B39 — A member can't undo a confirmation (403) and sees no Undo.
  [backend] [web]

### Change requests and "I'm eating" (group 9)

- B40 — Once their meal is locked, a member asks for a change with the
  counts they want ("Ask to change"); a meal has one open request at a time
  (another is refused, 400), and they see "Asked · waiting". [backend] [web]
- B41 — The owner or a manager sees the open requests on Meals and approves
  one (the meal changes at once, Cook for and billable meals follow, kept in
  history) or declines it; the member sees "Approved" or "Declined".
  [backend] [web]
- B42 — A member can't decide a request or ask for another member's meal
  (403); another home's request is 404 and never revealed. [backend]
- B43 — A member ticks "✓ I'm eating" on their meal for a session, and can
  untick it, until the meal locks; Today's meals shows the tick to
  everyone; billable meals don't change. [backend] [web]

### Default meals (group 10)

- B44 — A member sets their own default meals for each session; on a date
  they set nothing for a session, the default counts in My meals today,
  Today's meals, Cook for and the grid ("1 · default"); setting a count for
  that date, 0 included, replaces it for that date. [backend] [web]
- B45 — The owner or a manager sets the home's default meals for each
  session, for everyone; a member's own default beats it. A member can't
  change the home's default or another member's (403). [backend] [web]
- B46 — A member turns the home's default off for themselves; then only
  their own default, if any, counts for them. [backend] [web]
- B47 — A default counts only on dates the member lives in the home, and
  for sessions that are on. [backend]
- B48 — Confirming a session writes each default that counts as that
  member's meals, so a later default change never changes a confirmed
  date's meals or billable meals; undoing the confirmation keeps them.
  [backend]
- B49 — Every change to default meals, and to the opt-out, is kept in
  history. [backend]

### The home's own sessions (group 11)

- B50 — The owner or a manager adds a session with a name (1–30
  characters), a weight and a closing time ("Evening snack", half a meal,
  5:00 pm); it is on, last in the day's order, and shows wherever sessions
  do. [backend] [web]
- B51 — The owner or a manager renames sessions and changes their order;
  every screen lists sessions in that order. [backend] [web]
- B52 — Two sessions of a home can't share a name, ignoring case: "There's
  already a session called Lunch." (409, as rooms). [backend] [web]
- B53 — The owner or a manager removes a session: from today it takes no
  meals and leaves Today's meals; its past meals stay in the grid and in
  billable meals, and its name can be used again. The last session that is
  on can't be removed (B27). [backend] [web]

### Eating, not eating and undo (group 12)

- B54 — Every session has a home default of 1 plate from the start: every
  existing home, a new home, and a session added later. Breakfast's default
  is 1 plate, billed as half a meal by its weight. [backend] [web]
- B55 — On an open session a member presses "✓ I'm eating": their own meals
  are saved with the mark, at the count shown if above 0, else their
  default if above 0, else 1. Today's meals shows ✓. Changes B43.
  [backend] [web]
- B56 — On an open session a member presses "✗ Not eating": own 0 is saved
  with the mark and guest meals stay. "Not eating today" does it for every
  open session of today; locked ones are left as they are. Today's meals
  shows ✗. [backend] [web]
- B57 — Pressing the pressed ✓ or ✗ again is Undo: the meal goes back to
  the default and the mark is cleared (the entry is removed; with guest
  meals they stay and own goes back to the default). Kept in history. Only
  until the lock: after it, refused as any change is (400 `meal_locked`).
  [backend] [web]
- B58 — The meal grid shows ✓ or ✗ in each cell whose member answered,
  and nothing where they didn't; an owner or manager change keeps the mark.
  [backend] [web]

### Guest meals on Home (group 13)

- B59 — On My meals today a member changes their guest meals for an open
  session with a Guests − / +, saved with their own meals after a short
  pause, one save per session. A locked session has no Guests stepper (Ask
  to change, B40). [web]

### Plan days (group 14)

- B60 — A member plans their own meals from Home: eating (a count or
  "default" per chosen session) or not eating, from today or a later date
  for a number of days or to the end of that month. Each date and session
  is saved with the mark, replacing what was set, guest meals kept;
  locked, off and outside-stay ones are skipped and listed. One request;
  every entry kept in history. [backend] [web]
- B61 — Plan days refuses a range it can't keep: a start before today or
  an end after next month (400 `out_of_range`), an end before the start, no
  session or one twice, a count with not eating or 0 with eating (422);
  another home's session is 404. [backend] [web]

### Today toggles and small answers (group 15)

- B62 — A plan or an undo answers only what changed today: the member's
  meals in the sessions that changed, their day's total, those sessions'
  Cook for and the day's Cook for; nothing for today when no meal of today
  changed. The web shows it with nothing read again, and only the grid
  months the dates fall in are read again when next shown. [backend] [web]
- B63 — Undo takes a date, an optional last date and several sessions, in
  one request; every meal goes back to the default (B57). Locked, off and
  outside-stay meals are skipped and listed, as in a plan; dates and
  sessions are checked as a plan's (400, 404, 422). Changes B57's 400.
  [backend] [web]
- B64 — My meals today has "✓ Eating today" beside "Not eating today". Each
  shows pressed when every open session has its answer; pressing it sends
  one request with only the open sessions that change (Eating today: the
  count shown if above 0, else the default, else 1); pressing the pressed
  one again is one undo for every open session; nothing to change sends
  nothing. Skips show under the sessions. [web]

### Planned days (group 16)

- B65 — `GET /meal-entries/planned` lists a member's answered meals from
  today to the end of next month as runs of consecutive days with the same
  answer, sessions and counts. [backend]
- B66 — Plan days opens with the Planned list ("✗ Not eating · 27–29 Nov ·
  Lunch, Dinner"), or "Nothing planned yet."; it is read once and kept in
  the cache, and read again after a change to the member's meals. [web]
- B67 — Edit fills the form with a run; Save replaces those days. Clear
  puts the run back to the default in one undo and lists any skips. [web]

### Confirm and edit today on Home (groups 17–18)

The closing time stays a member's lock (B36): the owner and managers change
any meal at any time until the month closes (agreed 9 Dec 2026).

- B68 — The owner and managers see a **Confirm today's meals** button in
  Today's meals on Home while a session of today is waiting; one request
  confirms every waiting session of today, closed or not, and the status
  line shows who confirmed each, with nothing read again; the confirm
  answer lists the defaults it wrote, so they show as set. Members see only
  the status line. [backend] [web]
- B69 — The owner and managers click a member's cell in Today's meals to
  change today's own and guest meals in the grid's cell popup; Save is one
  request, and Home (the cell, the member's total, Cook for) and the
  cached grid show the answer. A member's cells don't open. [web]
- B70 — The owner and managers click a Home guests cell in Today's meals
  to change today's home guests in the home guests popup; Save is one
  request, and Home and the cached grid show the answer. [web]

### Home guests in one request (group 19)

- B71 — The owner or a manager saves a day's home guests in several
  sessions in one request; the answer has each session's day, the day's
  Cook for, and the day's and month's home guests. All or nothing: a
  session that is off refuses the whole save (400) and nothing changes;
  no session or one twice is 422. Each change is kept in history. Changes
  B17's one session per request. [backend]
- B72 — The home guests popup, on Meals and on Home, sends one request
  with only the sessions whose count changed, none when nothing changed;
  the grid and Home show the answer with nothing read again. [web]

### This month is the last (group 20)

- B73 — The month choice offers the home's first month to this month, for
  everyone; a later month is refused (400). Changes B14. [backend] [web]
- B74 — Meals are set, planned, undone and listed as planned only up to
  the end of this month, for everyone: a later date is 400 `out_of_range`,
  and Plan days' From and Next days stop at the month's end. Meals already
  saved in a later month stay. Changes B5, B16, B36, B61, B65.
  [backend] [web]

### A member changes today only (group 21)

- B75 — A member's save of their own meals for any day but today is
  refused (400), whatever the client: later days change through Plan days
  (B60), closed ones through a request (B40). The owner and managers are
  unchanged (B16). Changes B5, B36. [backend]
- B76 — On the grid a member's own cells open only for today, in a session
  that hasn't closed or been confirmed for them; every other cell is text.
  Changes B15. [backend] [web]

### Plan days on Meals, for others too (group 22)

- B77 — Meals has **Plan days** at the top right, opening Home's popup;
  **Confirm today's meals** stays beside it for the owner and managers,
  and **Confirm…** is gone: past days are confirmed per session (B19).
  Changes B37 on the web. [web]
- B78 — The owner or a manager plans meals for themselves, everyone, or
  chosen members in one request; each member's meals are saved as their
  own plan would be (B60), except that the closing time never stops the
  owner and managers. Meals of a member not living there that day, of a
  session that is off, or of a confirmed session are skipped and listed
  with the member. No plan changes a confirmed session, whoever plans.
  [backend] [web]
- B79 — A member who plans for anyone but themselves is refused (403);
  another home's member is 404; an empty list or a member twice is 422.
  [backend]
- B80 — The answer updates Home for every member it changed, with nothing
  read again. _As built in group 22 the grid on screen was read again
  once; group 24 (B82) replaced that with the grid change in the answer,
  and group 25 (B83) shows the Planned list with every Whose choice._
  [web]

### Later days, the grid after a plan, others' plans, smaller answers (groups 23–26)

- B81 — A default counts only on today and earlier days that aren't
  confirmed: on a later day a cell nobody planned counts 0 (no entry in the
  grid), in the day total, the column total and the month's total too. When
  that day becomes today the default counts. Clearing a later day's plan
  leaves it at 0. Changes B44, B47, B67. [backend]
- B82 — A plan's answer and an undo's answer give every grid cell they
  changed as it now counts, with the changed day totals, column totals and
  the month's total; the web applies them to the cached grid, with nothing
  read again. Changes B80. [backend] [web]
- B83 — The owner and managers get every member's planned runs, each with
  its member, in one request; a member gets their own. Plan days lists
  them by Whose meals: Me, Everyone (under each member's name) or the
  ticked Chosen members. Changes B65, B66, B80. [backend] [web]
- B84 — The owner or a manager edits and clears a member's planned run
  from the list: Edit fills the form with Chosen members and that member
  ticked; Clear undoes it for that member. A member who undoes anyone but
  themselves is refused (403); another home's member is 404; an empty list
  or a member twice is 422. [backend] [web]
- B85 — Every answer over about 1 KB is compressed (gzip) for a client
  that accepts it; smaller ones are sent as they are. [backend]

### Earlier days and a wider grid (group 27)

- B86 — A member asks to change their own meal on an earlier day, or
  today's once it closed or was confirmed, from its grid cell: the cell
  opens Ask to change for that date and session; a cell with an open
  request shows "Asked" and doesn't open, also right after Send with
  nothing read again. Other members' cells, later days, days outside
  their stay and sessions that are off don't ask. Changes B15, B40.
  [backend] [web]
- B87 — Meals uses the whole width beside the sidebar; every other page
  keeps its width. [web]

### Requests reach the owner and managers (group 28)

- B88 — The open change requests are read from the API every time Meals or
  Home opens, never answered from the cache. [web]
- B89 — On Home the owner and managers see Needs you with the number
  waiting and each open request, with Approve and Decline, in place of
  "All caught up"; with none waiting, or for a member, "All caught up"
  stays. Changes B41. [web]
- B90 — On Meals the side cards go under the grid when the grid doesn't fit
  beside them, and stay beside it when it does. [web]

### A day outside the stay says why (group 29)

- B91 — Pressing a "—" cell (a day its member didn't live in the home)
  shows "Maruf didn't live here on 2 Dec", for everyone; it opens no meal
  or request popup. Changes B13. [web]

### Ask again after any answer (group 30)

- B92 — Once a request is approved or declined, the member can ask to
  change that meal again: Home shows the answer with Ask to change, and a
  new request is taken (one open at a time, B40). Changes B41.
  [backend] [web]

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
| Value sets match enums    | `test_every_check_matches_its_enum` (`RequestStatus` and the new `ChangeEntity` values; `MealSessionKind` went in group 11)                   | Passes                                                                       |
| Contract and web types    | `make api-export api-types && git diff --exit-code api/ web/app/data/types/`                                                                | No diff                                                                      |
| Web build                 | `cd web && pnpm build`                                                                                                                      | Succeeds                                                                     |
| CI                        | `CI OK` on the pull request                                                                                                                 | Green                                                                        |

## TDD record

Every group's section in `tests.md` (groups 2–30) is complete: each selected
test is ✅, each unticked test has its reason, and no `xfail` or `test.todo`
mark is left. Any earlier test changed by this phase (for example Home's
"Today's meals" empty state, or sign-up creating the sessions) is named in
`tests.md` with what changed and why, and was approved at Gate 2. Group 1
is groundwork and has no tests.

## Manual checks

_Done by the user on 10 Dec 2026: all twelve checks passed._

1. **End-to-end walkthrough against the design.** As Rabbi (owner, Room A),
   with Hijam (manager) and Maruf (member) in Room B: on Home
   (`WebDashboard.html`) set your lunch to 1 and dinner to 1 with My meals
   today; Today's meals and Cook for update. Log in as Maruf
   (`WebMemberHome.html`): set lunch 0, dinner 1; open the meal grid
   (`WebMeals.html`) and add a guest to today's dinner from the popup
   ("1+1"); yesterday's and tomorrow's cells don't open. As Hijam (`WebManagerHome.html`)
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
3. **Dates.** Choose last month on the grid; next month isn't offered.
   As Maruf, a date after his stay ends or after this month can't be
   changed.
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

7. **Groups 6–11.** As Hijam (manager) on Home rules: set Lunch to close
   in two minutes; as Maruf change lunch before it closes, then see the
   lock message after. Confirm a past week in one go; undo today's dinner
   before 6:00 pm, then try after it (refused). As Maruf ask to change a
   locked lunch; as Hijam approve it and see Cook for and billable meals
   follow. Set the home's default lunch to 1 and Maruf's own to 0.5; Maruf
   opts out of the home's; confirm and check the written meals, then change
   the default and see the confirmed day unchanged. Add "Evening snack",
   rename it, move it first, remove it: its past meals stay.

8. **Groups 12–14.** A new home's Home rules shows Default for everyone 1
   in every session, and so does an added session. As Maruf on Home at
   10:00: My meals today reads "1 · default" for lunch and dinner. Press
   **Not eating today**: both read 0 with ✗, and Today's meals shows ✗.
   Press **✓ I'm eating** on lunch: 1 with ✓. Press ✓ again: back to "1 ·
   default". Add a guest to dinner on Home; the grid shows it. **Plan
   days…**: not eating Friday to Sunday in every session; the grid shows 0
   ✗ on those days. Plan eating to the end of the month with lunch 2 after
   lunch has closed: today's lunch is listed as skipped. As Hijam the grid
   shows Maruf's ✓ and ✗; Hijam sets one of Maruf's ✓ lunches to 0 and it
   shows ✗. Turn Breakfast on, confirm a day with a default breakfast:
   Maruf's billable meals rise by 0.5, not 0.25.

9. **Groups 15–16.** With the browser's network tab open, as Maruf on Home
   at 10:00: **✓ Eating today** is one POST whose answer holds only
   Maruf's meals and Cook for, and the button shows pressed; pressing it
   again is one undo and both read "1 · default". Press ✗ on lunch, then
   **Not eating today**: one POST with dinner only; pressing it again is
   one undo. No GET follows any of them. **Plan days…** not eating 27–29
   Nov: one POST with `today` null. Open Plan days again: one GET and the
   run is listed; close and reopen within a minute: no GET. **Edit** the
   run to lunch only and Save; **Clear** it: "Nothing planned yet." and
   the grid shows those days at the default.
10. **Groups 17–18.** As Rabbi (owner) on Home at 2:35 pm, after lunch
    closed: My meals today still changes lunch (the owner isn't locked by
    the closing time); as Maruf it reads "Lunch · closed, locked". With the
    network tab open, as Hijam on Home: **Confirm today's meals** is one
    POST; the status line reads "Lunch confirmed by Hijam · Dinner
    confirmed by Hijam" and the button is gone. On the grid, a past day's
    **Confirm lunch** still works after 12:00 pm. On Home click Maruf's
    lunch: the cell popup opens for today; Save is one PUT and Home and the
    grid show it. Click dinner's Home guests: Save is one PUT and Cook for
    follows. No GET follows any of them. As Maruf the table's cells don't
    open.

11. **Groups 19–22.** With the network tab open, as Hijam on Meals: open a
    day's Home guests, change lunch and dinner, Save: one PUT with both;
    on Home the same. The month choice ends at this month. As Maruf at
    12:30 on the grid: today's dinner opens, today's lunch and tomorrow
    don't; Plan days on Meals plans tomorrow. As Hijam, Plan days on Meals
    with Chosen members (Maruf, Rabbi), not eating for three days from
    today after lunch is confirmed: one POST; lunch today is skipped for
    both and named; the grid shows ✗ for both. No Confirm… button; a past
    day's Confirm lunch works. As Maruf, Whose meals isn't shown.
12. **Groups 23–30.** With the network tab open: as Maruf on Meals,
    tomorrow shows 0 until planned, and its Day total counts only planned
    meals. As Hijam, Plan days for Maruf not eating tomorrow: one POST, the
    grid shows ✗ and new totals with no GET after it; in Plan days with
    Everyone, Maruf's run is under his name, and Clear sends one undo. The
    grid's answer has `Content-Encoding: gzip`. As Maruf, click his
    yesterday's lunch: Ask to change opens for that date; after Send the
    cell reads "Asked". As Hijam, Home shows Needs you with the request
    (one fresh `GET /meal-change-requests`); Approve it; as Maruf, Home's
    today shows Ask to change again after an approval. A "—" cell (a day
    outside a stay) shows "… didn't live here on …" when pressed. At 1440 px
    Meals shows the whole grid with the side cards below; at 1920 px they
    sit beside it.

## Done means

- Every automated check above passes and every manual check is done.
- `specs/data-model.md` (this phase's tables marked _built_ and matching
  the migrations), `specs/tech-stack.md` (**Decided in Phase 3**, the
  `meals` module, known limitations), `README.md`, `specs/roadmap.md`
  (Phase 3 complete), `colivo-design/requirements.md` (change lines on
  FR-08, FR-09, FR-106 and FR-108, and the default meal pattern built) and
  `CHANGELOG.md` are updated.
- `api/openapi.json` is current.
- No secrets, `.env` or database files are committed.
