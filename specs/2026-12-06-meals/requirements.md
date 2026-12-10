# Phase 3 — Meals and Cost per Meal: Requirements

## Context

Phase 3 follows Phase 2 in the [roadmap](../roadmap.md). Phases 1 to 2
delivered sign-up and log-in, members and roles, a person in several homes,
changing a phone or email, and the home's setup: rooms, rent, home rules,
contacts, bills, ID documents and photos. Home still shows "Today's meals"
as an empty state, and the Cost per meal card says "—".

After this phase every member logs their own **meals** and their guests'
meals per **meal session**, sees today's meals and how many plates to
**cook for** on Home, and sees the month on the **meal grid**. The owner or
a manager adds **home guests**, fixes counts and **confirms** each session
after it is cooked; only confirmed sessions are billable. The owner chooses
which sessions the home serves and how much breakfast counts. The **cost
per meal** maths is built and checked against October 2026, but groceries
arrive in Phase 4, so the rate shows "—" until then.

It serves the [mission](../mission.md)'s "members log daily meals per
session, with their own guests counted separately" and its goal of letting
members self-serve (G3), and keeps every home's data separate (NFR-03).
Nothing here moves money.

Design references:

- `colivo-design/web/WebMeals.html`: the meal grid.
- `colivo-design/web/WebDashboard.html`, `WebManagerHome.html`,
  `WebMemberHome.html`, `WebKeeperHome.html`: Home for each role, for the
  Today's meals and My meals today cards.
- `colivo-design/web/WebSettings.html`: the Meal sessions and "Breakfast
  counts as" choices on Home rules.
- `colivo-design/web/WebHomeEmpty.html`: the app shell (Meals in the
  sidebar) and the new home's empty Today's meals.
- `colivo-design/mobile/Meals.html`: the steppers the web popup reuses.

Technical rules: [tech-stack.md](../tech-stack.md); schema:
[data-model.md](../data-model.md).

## Scope

**In scope**

- **Meal sessions:** every home has Breakfast, Lunch and Dinner; the owner
  turns each on or off and sets what breakfast counts as (half a meal or 1
  meal) on Home rules
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **My meals today and Today's meals on Home:** steppers for your own meals
  per session; the home's meals per member and session, home guests and
  Cook for
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Meal grid:** a month of dates × members × sessions, each cell "own+guests",
  day totals, month totals, a popup with steppers to change a cell, and the
  By member table
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Home guests** per date and session (owner and managers).
- **Confirm** a session, or every waiting session of today at once; the
  lock for members; owner and manager changes after it, kept in history.
- **Billable meals** and the **cost per meal** calculation (BR-2), checked
  against October 2026; the rate is shown from Phase 4.
- **From use (groups 6–11, agreed 7 Dec 2026):** the owner and managers
  manage sessions (on/off, any weight, a closing time each); own meals up
  to 10; confirming a date, a range or a month in one go, and undoing a
  confirmation before the closing time; members' change requests after the
  lock, and "✓ I'm eating"; default meals for the home and for each member;
  the home's own sessions (name, order, remove)
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **From use (groups 12–14, agreed 8 Dec 2026):** a default of 1 plate in
  every session from the start; "✓ I'm eating" fills the count; "✗ Not
  eating" for a session or all of today; undo back to the default; ✓ and ✗
  on the grid; guest meals on Home; Plan days (eating or not eating for a
  range of days)
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **From use (groups 15–16, agreed 9 Dec 2026):** small plan and undo
  answers; undo many meals in one request; "✓ Eating today"; the today
  buttons as toggles; a Planned list in Plan days with Edit and Clear.

**Out of scope**

- Groceries, so a real cost per meal and each member's meal cost: Phase 4.
- "Bulk edit a day" (`WebMeals.html`): cells are changed one at a time.
- ~~Session names and order; default meal patterns and a meal cut-off
  time~~: moved in scope on 7 Dec 2026 (groups 6, 10, 11).
- Default meals by day of the week: a default is the same every day.
- Planning guest meals over a range, or Plan days for another member:
  guests are set per day, and the owner and managers change others' meals
  on the grid.
- Month close: confirming waiting sessions at close and the checklist's
  unconfirmed sessions (FR-78): Phase 6. Until then no month is closed, so
  the owner and managers can change any month.
- A Redis cache for totals (NFR-05 allows one); totals are computed from
  PostgreSQL on each read.
- Reminders to log meals, the mobile app.

## Features

### Meal sessions

Who: the owner changes them; managers and members see them read-only.

- Every home has three sessions: Breakfast, Lunch and Dinner, always in
  that order. A new home, and every existing home, starts with Lunch and
  Dinner on and Breakfast off (FR-106).
- Turning a session off applies from today: it leaves Today's meals and the
  grid of months where it has no meals, takes no new meals or
  confirmations, and keeps its past meals. At least one session stays on.
- A session's **weight** is how many meals one serving counts as: half a
  meal or 1 meal. Lunch and dinner count as 1; the owner chooses for
  breakfast (half a meal by default). A change applies to the whole month
  it is made in; earlier months keep theirs (FR-106).
- Every change is kept in history.

### Logging meals

Who: every member logs their own; the owner and managers change anyone's.

- Per member, date and session: **own** meals (0, 0.5 or 1) and **guest**
  meals (0 or more, in half-meal steps), stored apart; both are the
  member's meals (FR-08). No entry means 0 meals; saving again changes the
  same entry.
- Meals belong to a date the member lives in the home (an open
  `membership_period` on that date). An owner who doesn't live there has
  no meals.
- **A member** changes only their own meals, for today up to the end of
  next month, while the session is not confirmed. A day ends at midnight in
  the home's time zone (FR-09).
- **The owner or a manager** changes anyone's meals on any date from the
  home's first month up to the end of next month, confirmed sessions too;
  the change counts at once without a new confirmation (FR-09).
- Every change to a meal entry is kept in history: who, when, the old and
  new counts (Audit, FR-27).

### Home guests and confirmation

Who: the owner and managers.

- **Home guests** are guests of the whole home for a date and session, a
  whole number, 0 or more. They count in Cook for but are never billable
  (FR-107).
- **Confirm** a session for a date after it is cooked, first fixing the
  counts; or confirm every waiting session of today at once. Not before
  its date; it records who and when and is never undone; confirming again
  keeps the first confirmation (FR-108).
- Waiting sessions show "Waiting · not counted yet".

### Totals and cost per meal

Who: everyone sees them.

- **Cook for** a date and session = every member's own + guest meals + home
  guests, without weights (BR-24). The grid's day totals and month row
  count logged meals the same way (plates, not bills).
- **Billable meals** of a member = Σ over confirmed sessions of (own +
  guests) × the session's weight in that month; home guests are never
  billable. The home's billable meals are the sum (BR-2).
- **Cost per meal** = grocery spending ÷ the home's billable meals, 0 when
  there are none; full precision, shown to 2 decimals (BR-2, BR-10). With
  no groceries until Phase 4, the API sends `null` and the web shows "—".

### From use (groups 6–11)

Agreed with the user on 7 Dec 2026, after using groups 1–5. They change
FR-08, FR-106 and FR-108 as written in `colivo-design/requirements.md`.

- **Sessions** (owner and managers): on or off, a weight of any number above
  0 up to 10, and a **closing time** each (Breakfast 7:00 am, Lunch
  12:00 pm, Dinner 6:00 pm to start). Group 11 adds the home's own
  sessions: a name, an order, and removing one (its past meals kept).
- **Own meals** are 0 or more in half steps, up to 10; guest meals stay
  apart.
- **The lock:** a member changes their own meals until the session's
  closing time on that date, or its confirmation, whichever comes first.
  After that they **ask** (a change request), and the owner or a manager
  approves or declines it.
- **Confirming:** every waiting session of a date, a range of dates or a
  month, up to today, in one go. A confirmation can be **undone** before
  the session's closing time on its date; after that it stays, and the
  owner and managers still change counts until the month is closed.
- **"✓ I'm eating":** a member's mark on their meal, until the lock, seen by
  everyone on Today's meals; it doesn't change billing.
- **Default meals:** the home's for everyone (owner and managers) and a
  member's own, which beats the home's; a member can turn the home's off
  for themselves. A default counts only where nothing was set for that date
  and session; setting 0 is "don't cook for me". Confirming writes the
  defaults as meals, so a later change never moves a confirmed date.

### From use (groups 12–14)

Agreed with the user on 8 Dec 2026, after a manual check of groups 6–11.
They change B43 and B45. Every action here is a member's own, on their own
meals, until the lock (closing time or confirmation, whichever comes
first); after it they ask, as before.

- **A default of 1 plate from the start:** every session has a home
  default of 1, in every existing home, every new home and every session
  added later. The owner and managers change it on Home rules as before.
  The default is a count of plates, never the weight: a breakfast plate is
  billed as half a meal by its weight, so its default is 1, not 0.5.
- **"✓ I'm eating"** on an open session saves the member's own meals with
  the mark: the count shown if above 0, else their default if above 0,
  else 1.
- **"✗ Not eating"** on an open session saves own 0 with the mark; guest
  meals stay. **Not eating today** does it for every session of today
  that is still open; locked ones are left as they are.
- **Undo:** pressing the pressed ✓ or ✗ again puts the meal back to the
  default and clears the mark. The entry is removed, so the default is
  read live again; with guest meals the entry stays with its guests and
  own goes back to the default. Kept in history.
- **The mark is read from the counts:** marked with own above 0 is ✓
  eating; marked with own 0 is ✗ not eating; unmarked means no answer, and
  the default (or the count set) counts. An owner or manager change keeps
  the mark, so their 0 shows ✗; history shows who changed it.
- **Guest meals on Home:** My meals today has a Guests stepper per open
  session, saved with own meals.
- **Plan days:** a member chooses eating or not eating, the sessions, and
  the days: from a date (today or later) for a number of days, or to the
  end of that month, at most to the end of next month. Eating takes a count
  per session or "default" (their default when saved, else 1); not eating
  is 0. Each date and session is saved as the member's meal with the mark,
  replacing what was set; guest meals stay. Sessions that are locked, off,
  or on a date the member doesn't live in the home are skipped and listed.
  One request; every entry is kept in history.

### From use (groups 15–16)

Agreed with the user on 9 Dec 2026, after a manual check of groups 12–14.
They change B56, B57 and B60. As before, every action is a member's own, on
their own meals, until the lock.

- **Small answers:** planning and undoing answer only what changed today:
  my meals in the sessions that changed, my day's total, those sessions'
  Cook for and the day's Cook for. A plan that doesn't touch today answers
  nothing for today. The grid is read again only for the months a plan
  touched. (Until now a plan answered all of today's meals for every
  member.)
- **Undo many in one request:** undo takes a date, an optional last date
  and the sessions, as a plan does. A meal that can't change (locked, off,
  outside the stay) is skipped and listed, as in a plan, instead of
  refusing the whole undo.
- **✓ Eating today** sits beside **Not eating today** under the sessions.
  It does for every open session what ✓ I'm eating does for one: the count
  shown if above 0, else the default, else 1.
- **The today buttons are toggles:** Eating today shows pressed when every
  open session is ✓, Not eating today when every open one is ✗. Pressing
  one sends only the open sessions not already in that answer. Pressing the
  pressed one again is Undo for every open session, back to the default
  (as B57 for one session). Nothing to change sends nothing.
- **Planned days in Plan days:** the popup opens with a **Planned** list:
  my answered meals (✓ or ✗) from today to the end of next month, as runs
  of consecutive days with the same answer, sessions and counts, such as
  "✗ Not eating · 27–29 Nov · Lunch, Dinner". Each run has **Edit**, which
  fills the form with it (saving replaces those days, the latest choice
  wins), and **Clear**, which puts every meal of the run back to the
  default in one undo. Nothing planned: "Nothing planned yet." The list is
  read when the popup opens, kept in the cache, and read again after any
  change to my meals.

### From use (groups 17–18)

Agreed with the user on 9 Dec 2026, after a manual check of groups 15–16.
No new endpoint and no table change: both use the confirm, meal entry and
home guests endpoints already built, whose answers update Home and the
cached grid.

- **The closing time stays a member's lock** (B36 unchanged). The owner and
  managers change any meal, their own included, at any time until the
  month is closed, so they can fix counts to what was really eaten before
  confirming (FR-09, FR-108). Asked about because the owner could still
  change lunch at 2:35 pm; kept as designed.
- **Confirm on Home:** in Today's meals the footer's "Confirm dinner ›"
  link (which only opened Meals) becomes a **Confirm today's meals**
  button for the owner and managers, shown while a session of today is
  waiting. One request confirms every waiting session of today, closed or
  not, as the same button on Meals does (B19). The grid's **Confirm
  lunch** per session keeps working at any time, after its closing time
  too.
- **Today's meals editable on Home:** the owner and managers click a
  member's cell in Today's meals to change it in the Meal grid's cell
  popup (Own and Guests), or a Home guests cell to change it in the home
  guests popup. Today only: other days are changed on Meals ("Meal grid
  ›"). A member's table doesn't open: they use My meals today.

### From use (groups 19–22)

Agreed with the user on 9 Dec 2026, after using groups 17–18. They change
FR-09 (future days stay open, through Plan days and to the end of this
month only), the date limits above, B5, B14–B17, B36, B37 (on the web),
B60, B61 and B65. No table change.

- **Home guests in one request:** the home guests popup, on Meals and on
  Home, saves every session whose count changed in one request, and the
  answer has all of them. Nothing changed sends nothing. All or nothing: a
  session that is off refuses the whole save.
- **This month is the last:** meals are set, planned and listed up to the
  end of this month, for everyone. Next month leaves the month choice,
  Plan days and the Planned list. Meals already saved in next month stay
  and show when that month comes. A plan for the 1st of next month waits
  for that day.
- **A member changes today only:** on the grid and on Home a member changes
  their own meals only for today, while the session is open (before its
  closing time and before it is confirmed). Their cells on other days and
  in closed sessions don't open. Later days go through Plan days, closed
  sessions through Ask to change. The API keeps the same rule, so it holds
  for any client: a member's save for another day is refused (400).
- **Plan days on Meals:** a **Plan days** button at the top right of Meals,
  beside **Confirm today's meals**, opens the popup Home has. **Confirm…**
  and its popup leave Meals: a past day is confirmed per session with the
  grid's Confirm lunch, and the confirm API keeps its range.
- **Planning for others:** the owner and managers see **Whose meals: Me ·
  Everyone · Chosen members** in Plan days, wherever it opens. Chosen
  members shows a checkbox per member living in the home from today to
  the end of the month. Still one request. A member who names anyone but
  themselves is refused (403); another home's member is not found (404).
  Meals that can't change are skipped and listed with the member's name:
  not living there that day, a session off, a session already confirmed.
  A plan never changes a confirmed session, for anyone; the closing time
  never stops the owner and managers. The Planned list (Edit, Clear) stays
  the planner's own and shows only with Me.

### From use (groups 23–26)

Agreed with the user on 9 Dec 2026, after using group 22. They change B44,
B47, B65–B67 and B80. No table change.

- **Later days count only what was planned:** a default counts on today
  and earlier days that aren't confirmed, never on a later day. On the
  grid a later day shows 0 in every cell nobody planned, and its Day total
  and the Month row count only planned meals. From the day it becomes
  today, the default counts as before. Clearing a plan on a later day puts
  the cell back to 0. A planned "not eating" keeps its ✗, so it reads
  apart from a day nobody planned.
- **No read after a plan:** the answer to Plan days and to Clear says how
  each changed cell of the grid now counts, with the changed day and
  column totals and the month's total, so the grid on screen updates with
  nothing read again (as a cell save does).
- **Plans of others in Plan days:** the Planned list shows with every
  choice of Whose meals: Me lists my plans, Everyone lists every member's
  under their name, Chosen members lists the ticked members'. The owner
  and managers can Edit a member's plan (the form fills in, with Chosen
  members and that member ticked) and Clear it. A member still sees and
  clears only their own; naming anyone else is refused (403).
- **Smaller answers:** the API compresses any answer over about 1 KB
  (gzip). The meal grid of a month goes from about 41 KB to under 2 KB.
  Nothing changes in the answers' shape.

### From use (group 27)

Agreed with the user on 10 Dec 2026, after using groups 23–26. They change
B15 and B40. No table change and no API change.

- **Ask about an earlier day from the grid:** a member clicks their own
  cell on an earlier day, or today's once it has closed or been confirmed,
  and the Ask to change popup opens for that date and session (as My meals
  today has for today). A cell with an open request shows "Asked" and
  doesn't open. The owner and managers still change any cell directly. A
  later day stays with Plan days.
- **A wider grid:** Meals uses the whole width beside the sidebar, so more
  of the grid shows without scrolling sideways. The other pages keep their
  width.

### From use (group 28)

Agreed with the user on 10 Dec 2026, after asking from the grid: the
owner and managers didn't see the requests. They change B41. No table
change and no API change.

- **Requests are read fresh:** the open change requests are read from the
  API every time Meals or Home opens, never from the cache: they change
  because of someone else. A page left open still updates only when it is
  opened again (live updates come with the Inbox, Phase 8).
- **Needs you on Home:** for the owner and managers, Home's right column
  shows **Needs you** with the number waiting and each open request, with
  Approve and Decline, in place of "All caught up". With none waiting,
  "All caught up" shows as before.
- **The side cards go under the grid when it doesn't fit beside them:** on
  a laptop the grid gets the whole row; on a wide screen the cards stay
  beside it.
- **A day outside a member's stay can't be asked about:** it shows "—" and
  can't hold a meal; the owner or a manager corrects the stay instead.

### From use (group 29)

Agreed with the user on 10 Dec 2026, after a "—" cell (a day outside
Maruf's stay) didn't open and gave no reason. It changes B13. No table
change and no API change.

- **"—" says why:** pressing a "—" cell, on a computer or a phone, shows
  "Maruf didn't live here on 2 Dec". The day still can't hold a meal or a
  request; correcting a stay comes with Phase 3b.

### From use (group 30)

Agreed with the user on 10 Dec 2026. It changes B41. No table change and
no API change.

- **Ask again after any answer:** once a request is approved or declined,
  the member can ask to change that meal again (before, only after a
  decline). Home shows "Approved" or "Declined" with **Ask to change**.

## Screens

Every screen follows its design. Differences agreed with the user on
6 Dec 2026 (Phase 3 spec). Parts from later phases are hidden, not greyed
out, and the brand is "Colivo". Phase 1 and 2 differences still apply.

| Screen                        | Design file                                                                                            | Differences                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| ----------------------------- | ------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Meal grid                     | `web/WebMeals.html`                                                                                    | Clicking a cell opens a popup with **Own** and **Guests** − / + steppers (as in `mobile/Meals.html`) and Save; a member's own cells open from today on, every cell for the owner and managers; other cells don't open. Clicking a Home guests cell opens the same popup with a stepper per session (owner and managers). No **Bulk edit a day** (out of scope). The Live cost per meal card shows "—" and "Shows after the first groceries", with the billable meals ("107 billable meals"), until Phase 4. By member shows Meals (billable) without the Cost column or the All row's cost, until Phase 4. **Confirm today's meals** and the Confirm buttons are for the owner and managers only. The month choice lists the home's first month to next month. The footer note's "change in Home settings › Home rules" links to Home rules. The grid lists every day of the month under the month's name ("December"), without "1–12 shown" and "Scroll for 13–31" (agreed in group 3). The Today card leaves out the line naming who is cooked for ("3 members + 1 home guest (landlord)"): home guests have no names (agreed in group 4). The Confirmed column shows a **Confirm lunch** button for a waiting session on today or an earlier day, to the owner and managers, so a past day can be confirmed too (agreed in group 4). The footer note is added in group 5, with the sessions it names (agreed in group 4). |
| Home (every role)             | `web/WebDashboard.html`, `web/WebManagerHome.html`, `web/WebMemberHome.html`, `web/WebKeeperHome.html` | Only the **Today's meals** and **My meals today** cards are added; the other cards stay as built (later phases). My meals today has − / + steppers for every role, the owner's too (the owner's design shows plain counts), and only for someone who lives in the home today. Today's meals shows "Confirm dinner ›" to the owner and managers. While only one person lives in the home, Today's meals keeps the empty state ("Only you so far…", `WebHomeEmpty.html`). My meals today still shows there, above the setup checklist (`WebHomeEmpty.html` has none), so a lone owner logs meals from the first day (agreed 6 Dec 2026, group 2). Both meal cards sit at the top of the wide column, as in every Home design. The member's "My meals ›" card waits for Phase 4 with its cost; the Cost per meal card stays "—".                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| Home rules                    | `web/WebSettings.html`                                                                                 | **Meal sessions** (Breakfast, Lunch, Dinner toggles) and **Breakfast counts as** (Half a meal, 1 meal) are a card of their own above the rules form, with its own **Save sessions** (the design: inside the rules form, one Save rules), because sessions apply from today and rules from a version date. Managers and members see the card as text. Phase 2's differences for this page still apply.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| App shell                     | `web/WebHomeEmpty.html`                                                                                | The sidebar gains **Meals** under Home, as designed, for every member.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| Home rules (groups 6, 10, 11) | `web/WebSettings.html`                                                                                 | _Proposed at Gate 1 (7 Dec 2026), the design has none of it:_ the Meal sessions card lists a row per session: name, an On toggle, "counts as" (a number) and "closes at" (a time); ↑ / ↓ to reorder, Remove, and **+ Add a session**; a **Default for everyone** stepper per session. Managers change it too; members see text. One **Save sessions**.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| Home (groups 6–10)            | `web/WebDashboard.html` and the other Home designs                                                     | _Proposed:_ My meals today shows "closes 12:00 pm" per session, a "✓ I'm eating" toggle, a default count as "1 · default"; after the lock the stepper is off and **Ask to change** opens a popup with Own and Guests steppers; an open request shows "Asked · waiting". Today's meals shows ✓ next to members who are sure.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| Meal grid (groups 8, 9)       | `web/WebMeals.html`                                                                                    | _Proposed:_ **Confirm…** next to Confirm today's meals opens a popup: one date, from–to, or the whole month. A confirmed session before its closing time shows **Undo** (owner and managers). A **Change requests** card above By member lists open requests with Approve and Decline (owner and managers).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| My profile (group 10)         | `web/WebProfile.html`                                                                                  | _Proposed:_ a **My default meals** card: a stepper per session and a "Use the home's default" switch.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| Home (groups 12–14)           | `web/WebDashboard.html` and the other Home designs                                                     | _Agreed 8 Dec 2026, the design has none of it:_ per open session My meals today shows Own and **Guests** − / +, **✓ I'm eating** and **✗ Not eating**; pressing the pressed one again is Undo (back to the default). Under the sessions: **Not eating today** and **Plan days…**. Plan days opens a popup: Eating or Not eating; a checkbox per session that is on, each with a stepper starting at "default" when eating; From (today) and For: Today, Next N days, Rest of month; Save. After saving it lists what was skipped ("Skipped: Breakfast, 8 Dec, closed"). Today's meals shows ✗ next to members not eating. At narrow widths a session's controls wrap under its name. The lock note ends "Bringing a guest? Ask to change." instead of the design's "Add it in the meal grid" link: open sessions take guests on Home, locked ones need a request (agreed 8 Dec 2026, group 13).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| Meal grid (group 12)          | `web/WebMeals.html`                                                                                    | _Agreed 8 Dec 2026:_ a cell its member answered shows a small ✓ (eating) or ✗ (not eating) after the count.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| Home (groups 15–16)           | `web/WebDashboard.html` and the other Home designs                                                     | _Agreed 9 Dec 2026, the design has none of it:_ under the sessions, **✓ Eating today** before **Not eating today**, each pressed (as ✓ and ✗ are) when every open session has that answer. Plan days opens with **Planned**: one line per run, "✗ Not eating · 27–29 Nov · Lunch, Dinner" or "✓ Eating · 1–5 Dec · Lunch 2, Dinner", each with **Edit** and **Clear**; "Nothing planned yet." when empty. Edit fills the form below; Clear lists anything skipped, as Save does.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| Home (groups 17–18)           | `web/WebDashboard.html`, `web/WebManagerHome.html`                                                     | _Agreed 9 Dec 2026, the design has none of it:_ the Today's meals footer keeps its status line ("Lunch confirmed by Rabbi · Dinner waiting"); its "Confirm dinner ›" link is a **Confirm today's meals** button (the Meals page's words), for the owner and managers while a session of today is waiting. For the owner and managers each member's meal cell and each Home guests cell is a button that opens the Meal grid's popup for it, for today (Own and Guests steppers; a stepper per session for home guests). Meal grid › stays for other days. Members see the table as text.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| Meal grid (groups 19–22)      | `web/WebMeals.html`                                                                                    | _Agreed 9 Dec 2026:_ the top right has **Plan days** and **Confirm today's meals** (owner and managers); **Confirm…** (group 8) is gone, and members see Plan days alone. The design has no Plan days button. The month choice ends at this month, for everyone (was next month). A member's own cells open for today only, in a session not closed or confirmed for them (was from today on). The home guests popup saves in one request.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| Plan days popup (group 22)    | none (Home, groups 12–16)                                                                              | _Agreed 9 Dec 2026, the design has none of it:_ for the owner and managers, **Whose meals: Me · Everyone · Chosen members** above the form; Chosen members shows a checkbox per member living in the home today (as built; agreed as "from today to the month's end"). The Planned list shows only with Me. Skipped lines name the member ("Skipped: Maruf, Lunch, 9 Dec, confirmed"). From and For can't go past the end of this month. Members see the popup as before.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| Meals grid (group 23)         | `WebMeals.html`                                                                                         | _Agreed 9 Dec 2026:_ a later day shows 0 in every cell nobody planned; the default shows from the day it becomes today. |
| Plan days popup (group 25)    | none (Home, groups 12–16)                                                                              | _Agreed 9 Dec 2026, the design has none of it:_ the Planned list shows with Me, Everyone and Chosen members. With Everyone and Chosen members each member's plans sit under their name, with Edit and Clear. |
| Home (group 28)               | `web/WebManagerHome.html`                                                                              | _Agreed 10 Dec 2026:_ the **Needs you** card holds the open meal change requests, each "Maruf · Lunch, 1 Dec · 1 → 2" with **Approve** and **Decline** (the design's rows link to the Inbox and hold payments: Phase 5 and 8); with none, "All caught up" stays. |
| Meal grid (group 28)          | `web/WebMeals.html`                                                                                    | _Agreed 10 Dec 2026:_ the side cards go under the grid when the grid doesn't fit beside them. The Change requests card has the number waiting beside its title, as Needs you has. |
| Meal grid (group 29)          | `web/WebMeals.html`                                                                                    | _Agreed 10 Dec 2026:_ pressing a "—" cell shows a small note, "Maruf didn't live here on 2 Dec" (the design's "—" says nothing). |
| Meal grid (group 27)          | `web/WebMeals.html`                                                                                    | _Agreed 10 Dec 2026:_ a member's own cell on an earlier day, or today's after it closed or was confirmed, opens **Ask to change** for that date; a cell with an open request shows "Asked" and doesn't open. The page uses the whole width beside the sidebar (the design keeps it at a fixed width). |

## API

All responses use the `StandardResponse` envelope
([tech-stack.md → API response format](../tech-stack.md#api-response-format)).
Every endpoint acts in the `X-Colivo-Home` home (Phase 1b). Another home's
record is 404 and never revealed; a role that may not act is 403; invalid
input is 422; a broken rule is 400 with a code.

### Group 2 — Log my meals today

| Method | Path                   | Role      | Request                                                                          | Response                                                                                                                                                                                                                                                                                                        |
| ------ | ---------------------- | --------- | -------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GET    | `/api/v1/meals/today`  | Logged in | —                                                                                | 200 `TodaysMealsOut` (`date`, `sessions` [`id`, `kind`], `members` [`membership_id`, `name`, `meals` per session: `own`, `guests`], `cook_for` per session, `me`: my entries with `can_change` per session, or null when I don't live here today). **New**                                                      |
| PUT    | `/api/v1/meal-entries` | Logged in | `MealEntryIn` (`membership_id`, `meal_session_id`, `served_on`, `own`, `guests`) | 200 `MealEntryOut`; creates or changes the one entry. 400 `meal_locked` (a member's past day or confirmed session), `outside_stay` (not living here that day), `out_of_range` (outside the date limits), `session_off`. 403 another member's meals (member). 404 another home's member or session. 422. **New** |

### Group 3 — Meal grid

| Method | Path                          | Role      | Request | Response                                                                                                                                                                                                                                                                          |
| ------ | ----------------------------- | --------- | ------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GET    | `/api/v1/meals?month=YYYY-MM` | Logged in | —       | 200 `MealMonthOut` (`month`, `months` the choice offers, `today`, `sessions`, `members` who lived here that month, `entries`, `day_totals`, `member_totals`, `total`). 400 a month outside the home's first month to next month. 422 a bad month. **New** |

### Group 4 — Home guests, confirmation, billable meals

| Method | Path                        | Role           | Request                                                     | Response                                                                                                                                          |
| ------ | --------------------------- | -------------- | ----------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| PUT    | `/api/v1/meal-days`         | Owner, manager | `MealDayIn` (`meal_session_id`, `served_on`, `home_guests`) | 200 `MealDayOut` (`home_guests`, `confirmed_by` name, `confirmed_at`). 400 `out_of_range`, `session_off`. 403. 404. 422. **New**                  |
| POST   | `/api/v1/meal-days/confirm` | Owner, manager | `{ days: [{ meal_session_id, served_on }] }` (1 or more)    | 200 `list[MealDayOut]`; a confirmed one keeps its first confirmation. 400 `too_early` (a date after today), `session_off`. 403. 404. 422. **New** |
| GET    | `/api/v1/meals/today`       | Logged in      | —                                                           | Adds `home_guests` and `confirmed` (by, at) per session; `cook_for` counts home guests. **Changed**                                               |
| GET    | `/api/v1/meals`             | Logged in      | —                                                           | Adds `days` (home guests, confirmation), `billable` per member, `billable_meals`, `cost_per_meal` (`null` until Phase 4). **Changed**             |

### Group 5 — Meal sessions on Home rules

| Method | Path                    | Role      | Request                                           | Response                                                                                                       |
| ------ | ----------------------- | --------- | ------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| GET    | `/api/v1/meal-sessions` | Logged in | —                                                 | 200 `list[MealSessionOut]` (`id`, `kind`, `is_on`, `weight` this month). **New**                               |
| PUT    | `/api/v1/meal-sessions` | Owner     | `list[MealSessionIn]` (`kind`, `is_on`, `weight`) | 200 `list[MealSessionOut]`; a weight change writes this month's weight. 400 `no_session_on`. 403. 422. **New** |

### Groups 6–11 — From use (agreed 7 Dec 2026)

| Method | Path                                                    | Role           | Request                                                                                                          | Response                                                                                                               |
| ------ | ------------------------------------------------------- | -------------- | ---------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| GET    | `/api/v1/meal-sessions`                                 | Logged in      | —                                                                                                                | Adds `closes_at`. Group 11: `name` and `sort_order` replace `kind` here and in today's meals and the grid. **Changed** |
| PUT    | `/api/v1/meal-sessions`                                 | Owner, manager | `list[MealSessionIn]` (`is_on`, `weight` above 0 to 10, `closes_at`; group 11: `id`, `name`, in the day's order) | As before; 403 for a member. **Changed** (groups 6, 11)                                                                |
| POST   | `/api/v1/meal-sessions`                                 | Owner, manager | `{ name, weight, closes_at }`                                                                                    | 201 `MealSessionOut`. 400 `session_name_taken`. **New** (group 11)                                                     |
| DELETE | `/api/v1/meal-sessions/{id}`                            | Owner, manager | —                                                                                                                | 200; removed from today. 400 `no_session_on`. **New** (group 11)                                                       |
| PUT    | `/api/v1/meal-entries`                                  | Logged in      | `own` 0 to 10 (group 7); `sure` (group 9)                                                                        | 400 `meal_locked` now at the closing time. **Changed** (groups 7, 8, 9)                                                |
| POST   | `/api/v1/meal-days/confirm`                             | Owner, manager | `{ served_on, until?, meal_session_ids? }`: one date, or every date to `until`; none given = every session on    | 200 `ConfirmedOut`. 400 `too_early`. **Changed** (group 8)                                                             |
| POST   | `/api/v1/meal-days/undo-confirm`                        | Owner, manager | `{ meal_session_id, served_on }`                                                                                 | 200 `MealDayOut` (waiting) with the month's billable meals. 400 `session_closed`. 403. 404. **New** (group 8)          |
| GET    | `/api/v1/meal-change-requests`                          | Logged in      | `?status=pending`                                                                                                | 200 the owner's and managers' list: everyone's; a member's: their own. **New** (group 9)                               |
| POST   | `/api/v1/meal-change-requests`                          | Logged in      | `{ meal_session_id, served_on, own, guests }` (own meal only)                                                    | 201. 400 `not_locked`, `request_open`. 403. 404. **New** (group 9)                                                     |
| POST   | `/api/v1/meal-change-requests/{id}/approve`, `/decline` | Owner, manager | —                                                                                                                | 200 the request; approving answers the meal's new totals. 400 `already_decided`. 403. 404. **New** (group 9)           |
| GET    | `/api/v1/meal-defaults`                                 | Logged in      | —                                                                                                                | 200 the home's defaults, mine, and `uses_home_default`. **New** (group 10)                                             |
| PUT    | `/api/v1/meal-defaults/home`                            | Owner, manager | `list[{ meal_session_id, own }]`                                                                                 | 200. 403. 422. **New** (group 10)                                                                                      |
| PUT    | `/api/v1/meal-defaults/me`                              | Logged in      | `{ uses_home_default, defaults: list[{ meal_session_id, own }] }`                                                | 200. 422. **New** (group 10)                                                                                           |

### Groups 12–14 — From use (agreed 8 Dec 2026)

| Method | Path                        | Role      | Request                                                                                              | Response                                                                                                                                                                                                                                                                                                                                                                                                                               |
| ------ | --------------------------- | --------- | ---------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| POST   | `/api/v1/meal-entries/plan` | Logged in | `MealPlanIn` (`served_on`, `until?`, `eating`, `sessions` [`meal_session_id`, `own?`]); my own meals | 200 `MealPlanOut` (`saved` count, `skipped` [`meal_session_id`, `served_on`, `reason`: locked, off, outside_stay], `today` as `GET /meals/today`). Used by ✓, ✗, Not eating today and Plan days. 400 `out_of_range` (`served_on` before today, `until` after next month). 404 another home's session. 422 `until` before `served_on`, a session twice, no session, `own` with not eating, `own` 0 with eating. **New** (groups 12, 14) |
| POST   | `/api/v1/meal-entries/undo` | Logged in | `{ meal_session_id, served_on }`; my own meal                                                        | 200 as `PUT /meal-entries`: the meal after (the default, `is_default` true) and the totals. 400 `meal_locked`. 404 another home's session. **New** (group 12)                                                                                                                                                                                                                                                                          |
| PUT    | `/api/v1/meal-entries`      | Logged in | —                                                                                                    | Unchanged; My meals today's Guests stepper uses it (group 13).                                                                                                                                                                                                                                                                                                                                                                         |

### Groups 15–16 — From use (agreed 9 Dec 2026)

| Method | Path                           | Role      | Request                                                                | Response                                                                                                                                                                                                                                                                                                                                                                      |
| ------ | ------------------------------ | --------- | ---------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| POST   | `/api/v1/meal-entries/plan`    | Logged in | Unchanged                                                              | 200 `MealPlanOut`: `saved`, `skipped` as before; `today` is now `TodayChangeOut` or null when no meal of today changed: `meals` (my `MealCountOut` in the sessions that changed), `member_total`, `sessions` [`id`, `cook_for`] for those sessions, `cook_for_total`. **Changed** (group 15)                                                                                  |
| POST   | `/api/v1/meal-entries/undo`    | Logged in | `MealUndoIn` (`served_on`, `until?`, `meal_session_ids`); my own meals | 200 `MealPlanOut` as a plan: `saved` is how many went back to the default; locked, off and outside-stay meals are skipped and listed (no more 400 `meal_locked`). 400 `out_of_range`, 404, 422 (`until` before `served_on`, no session, a session twice) as a plan. **Changed** (group 15)                                                                                    |
| GET    | `/api/v1/meal-entries/planned` | Logged in | —                                                                      | 200 list of `PlannedOut` (`id`, `served_on`, `until`, `eating`, `sessions` [`meal_session_id`, `own`]): my answered meals from today to the end of next month, in sessions that are on, as runs of consecutive days with the same answer, sessions and counts, by `served_on`, eating first. `id` is `served_on` and the answer (`2026-11-27:not-eating`). **New** (group 16) |

### Groups 17–18 — From use (agreed 9 Dec 2026)

No API change. Home uses `POST /api/v1/meal-days/confirm`,
`PUT /api/v1/meal-entries` and `PUT /api/v1/meal-days` as Meals does.

### Groups 19–22 — From use (agreed 9 Dec 2026)

| Method | Path                           | Role           | Request                                                                                             | Response                                                                                                                                                                                                                                                                                            |
| ------ | ------------------------------ | -------------- | --------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| PUT    | `/api/v1/meal-days`            | Owner, manager | `HomeGuestsIn` (`served_on`, `sessions` [`meal_session_id`, `home_guests`], one or more, each once) | 200 `list[MealDayOut]`, one per session in the order sent, each with the day's Cook for and the day's and month's home guests after the save (as confirm's `days`). All or nothing: 400 `out_of_range`, `session_off`. 403. 404. 422 no session or one twice. **Changed** (group 19)                |
| GET    | `/api/v1/meals?month=YYYY-MM`  | Logged in      | —                                                                                                   | `months` ends at this month (`last_day` is on `GET /meals/today`, as built); 400 for a later month. Group 21: a member's `open_days` is today alone, and the answer says which of today's sessions have closed for the one looking. **Changed** (groups 20, 21)                                                                       |
| PUT    | `/api/v1/meal-entries`         | Logged in      | —                                                                                                   | 400 `out_of_range` after the end of this month, for everyone (group 20). A member's own meals: today only; another day is 400 (group 21). **Changed**                                                                                                                                               |
| POST   | `/api/v1/meal-entries/plan`    | Logged in      | `membership_ids?`: whose meals; none is mine. Owner and managers only for anyone else               | 400 `out_of_range` after the end of this month (group 20). 403 a member naming another; 404 another home's member; 422 an empty list or one twice. `skipped` gains `membership_id` and the reason `confirmed`; `today` holds each changed member's meals and day total. **Changed** (groups 20, 22) |
| POST   | `/api/v1/meal-entries/undo`    | Logged in      | —                                                                                                   | 400 `out_of_range` after the end of this month. **Changed** (group 20)                                                                                                                                                                                                                              |
| GET    | `/api/v1/meal-entries/planned` | Logged in      | —                                                                                                   | My runs to the end of this month. **Changed** (group 20)                                                                                                                                                                                                                                            |

### Groups 23–26 — From use (agreed 9 Dec 2026)

| Method | Path                           | Role      | Request                                                                                  | Response                                                                                                                                                                                                                       |
| ------ | ------------------------------ | --------- | ---------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| GET    | `/api/v1/meals?month=YYYY-MM`  | Logged in | —                                                                                        | Shape unchanged. A later day has no default entries: only planned ones (group 23). **Changed**                                                                                                                                 |
| GET    | `/api/v1/meals/today`          | Logged in | —                                                                                        | Unchanged: today keeps its defaults.                                                                                                                                                                                           |
| POST   | `/api/v1/meal-entries/plan`    | Logged in | Unchanged                                                                                | `MealPlanOut` gains `month`: `MonthChangeOut` (`month`, `cells` [each changed cell as it now counts, as `GridEntryOut`], `day_totals`, `column_totals`, `total`) or null when nothing changed (group 24). **Changed**          |
| POST   | `/api/v1/meal-entries/undo`    | Logged in | `membership_ids?`: whose meals; none is mine. Owner and managers only for anyone else    | `month` as a plan (group 24). 403 a member naming another; 404 another home's member; 422 an empty list or one twice (group 25). **Changed**                                                                                    |
| GET    | `/api/v1/meal-entries/planned` | Logged in | —                                                                                        | Each `PlannedOut` gains `membership_id`, and its `id` starts with it. The owner and managers get every member's runs; a member gets their own (group 25). **Changed**                                                           |
| Any    | Every answer over about 1 KB   | Any       | `Accept-Encoding: gzip`                                                                  | Compressed: `Content-Encoding: gzip` (group 26).                                                                                                                                                                               |

## Data model changes

The full schema and ER diagram are in [data-model.md](../data-model.md);
this is the delta agreed at Gate 0 on 6 Dec 2026.

| Table                 | Change                                                                                                                         | Group and migration                  |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------ |
| `meal_session`        | New: `kind` (breakfast, lunch, dinner), `is_on`; three rows for every home, Lunch and Dinner on                                | 2 · `<rev>_meal_entries.py`          |
| `meal_entry`          | New: `own` and `guests` per member, date and session                                                                           | 2                                    |
| `change_log`          | Entity CHECK gains `meal_session`, `meal_entry` (group 2) and `meal_session_day` (group 4)                                     | 2, 4                                 |
| `meal_session_day`    | New: home guests and the confirmation per session and date                                                                     | 4 · `<rev>_meal_confirmation.py`     |
| `meal_session_weight` | New: a session's weight from a month; every home gets breakfast 0.5, lunch and dinner 1 from its first month                   | 4                                    |
| `meal_session`        | `closes_at` (Breakfast 07:00, Lunch 12:00, Dinner 18:00)                                                                       | 6 · `<rev>_session_closing_times.py` |
| `meal_session_weight` | `weight` numeric(4,2), above 0 up to 10                                                                                        | 6                                    |
| `meal_entry`          | `own` numeric(3,1), 0 to 10 in half steps                                                                                      | 7 · `<rev>_own_meals.py`             |
| `meal_session_day`    | No column change; a confirmation can be cleared (undo)                                                                         | 8 · none                             |
| `meal_change_request` | New; `meal_entry.sure_at`; `change_log` gains `meal_change_request`                                                            | 9 · `<rev>_meal_change_requests.py`  |
| `meal_default`        | New; `membership.uses_home_meal_default`; `change_log` gains `meal_default`                                                    | 10 · `<rev>_meal_defaults.py`        |
| `meal_session`        | `name`, `sort_order`, `removed_at` replace `kind`                                                                              | 11 · `<rev>_own_sessions.py`         |
| `meal_default`        | No column change; a home default of 1 for every session that has none (existing homes); sign-up and adding a session write one | 12 · `<rev>_home_default_one.py`     |
| `meal_entry`          | No column change; a member's undo removes their entry (DELETE in `change_log`)                                                 | 12 · none                            |

Groups 3 and 5 change no tables. Phase 2's data stays valid: existing homes
get their three sessions and their weights, and no meals.

Contested choices, settled at Gate 0:

1. **Weights by month** (the open question in `data-model.md`):
   `meal_session_weight` rows from a month, the same pattern as `home_rent`.
   A change writes this month's row, so it covers the whole month and
   earlier months keep theirs; Phase 6's close needs nothing more.
   Rejected: a `weight` column copied at close (until Phase 6 a change would
   rewrite earlier months), and a weight on each confirmed day (FR-106
   applies a change to the whole month).
2. **A session is a fixed `kind`**, ordered by kind. Rejected: a free name
   and a `position` column (screens the design doesn't have).
3. **Every change to a meal entry goes to `change_log`**: one rule, and the
   Audit row's "every meal entry". Rejected: only owner and manager changes
   after the lock (a condition, and gaps in the history).
4. **No `month` table yet**: the month comes from `served_on`; Phase 6
   creates `month`. Rejected: `meal_entry.month_id` now (a table nothing
   reads).

Second Gate 0 (7 Dec 2026, groups 6–11), with the user:

5. **Defaults are read live and written at confirm.** Rejected: defaults
   with start dates read for every past date (harder to read and test).
6. **Opting out is a flag on `membership`.** Rejected: 0 defaults per
   session (a session added later would miss one).
7. **A closing time per session replaces a separate "Cooked" step** and
   midnight: it ends both a member's changes and the undo of a
   confirmation.
8. **Caps of 10** on own meals and weights catch typing mistakes.

Third Gate 0 (8 Dec 2026, groups 12–14), with the user:

9. **The answer is the mark plus the count:** `meal_entry.sure_at` with own
   above 0 is eating, with own 0 is not eating. Rejected: an `answer`
   column (eating, not eating), a migration for what the counts already
   say.
10. **Plan days writes one `meal_entry` per date and session**, as setting
    each cell by hand; the lock, history and confirming work unchanged.
    Rejected: a plan row read live, like defaults (the pattern rejected in
    choice 5).
11. **Undo removes the entry**, so the default is read live again.
    Rejected: keeping a row with the default's count (a later default
    change would miss that date). Meal entries are no longer never
    deleted; `change_log` keeps them.
12. **The starting default is rows of 1**, written by a data migration,
    sign-up and adding a session. Rejected: a rule in code that reads "no
    home default" as 1 (Home rules would show nothing for a count that
    counts).

## Decisions

| Decision                  | Choice                                                                                                                                                                                           | Why                                                                                                                            |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------ |
| Scope                     | Meal sessions, logging meals, Today's meals and Cook for, the meal grid, home guests, confirmation, billable meals and the cost per meal maths                                                   | User's choice (6 Dec 2026): core meals and what the roadmap phase needs                                                        |
| Bulk edit a day           | Out of scope; hidden                                                                                                                                                                             | Not in the roadmap item; cells change one at a time                                                                            |
| Groups                    | Groundwork → log my meals today → meal grid → home guests, confirmation and billable meals → meal sessions on Home rules → verify                                                                | User's choice: thinnest slice first, demoable after group 2                                                                    |
| Merge bar                 | The usual gate and CI green                                                                                                                                                                      | User's choice; no files or private data in this phase                                                                          |
| Changing a grid cell      | A popup with Own and Guests steppers and Save                                                                                                                                                    | User's choice; keyboard-friendly, works at 320px, reuses My meals today's stepper                                              |
| Data model                | The four contested choices above                                                                                                                                                                 | Agreed at Gate 0 (6 Dec 2026)                                                                                                  |
| Who has meals             | Members with a stay on the date; an owner who doesn't live there has none                                                                                                                        | Settled at Gate 0; the same stays rent uses                                                                                    |
| Date limits               | Members: today to the end of next month. Owner and managers: the home's first month to the end of next month                                                                                     | Settled at Gate 0; no month is closed before Phase 6                                                                           |
| Sessions turned off       | No new meals or confirmations; past meals kept; at least one session on                                                                                                                          | Settled at Gate 0 (FR-106); a home with no session can't log meals                                                             |
| No entry                  | Means 0 meals, or the default where one counts; setting both counts to 0 keeps the row; a member's undo removes it (group 12)                                                                    | Settled at Gate 0; changed on 8 Dec 2026 (choice 11)                                                                           |
| Guest steps               | Guest meals in half steps (FR-08); home guests whole numbers                                                                                                                                     | Settled at Gate 0; a home guest is a person                                                                                    |
| Totals                    | Computed from PostgreSQL on each read; no Redis cache                                                                                                                                            | Settled at Gate 0; NFR-05 allows a cache, a 15-member month doesn't need one                                                   |
| Cost per meal             | Built and unit-tested now; the API sends `null` and the web "—" until Phase 4                                                                                                                    | Settled at Gate 0; there are no groceries yet                                                                                  |
| Confirming twice          | Keeps the first confirmation, no error                                                                                                                                                           | Settled at the spec; "Confirm today's meals" can include a confirmed session                                                   |
| Rule refusals             | 400 with a code (`meal_locked`, `outside_stay`, `out_of_range`, `session_off`, `too_early`, `no_session_on`); 403 only for a role                                                                | Settled at the spec; as Phase 2's "room full"                                                                                  |
| Grid totals               | Day totals and the month row count logged meals without weights; By member and the cost card count billable meals                                                                                | Settled at the spec; matches the design, where October is all confirmed at weight 1                                            |
| Saving a stepper          | Each popup or My meals today change is one request on Save or after a short pause, never one per tap                                                                                             | Settled at the spec; the user's "no request unless the value really changed" rule                                              |
| Module                    | New `meals` backend module; web `components/meals/`                                                                                                                                              | Settled at the spec; follows the module list in tech-stack.md                                                                  |
| From use (groups 6–11)    | Sessions by owner and managers with closing times and any weight; own meals to 10; confirm a range, undo before closing; change requests; "✓ I'm eating"; default meals; the home's own sessions | User's choice (7 Dec 2026), after using groups 1–5; built on this branch before verify                                         |
| Undo a confirmation       | Owner and managers, before the session's closing time on its date; after that counts are changed, the confirmation stays                                                                         | User's choice (7 Dec 2026)                                                                                                     |
| Default meals             | Count only where nothing was set; a member's own beats the home's; a member can turn the home's off                                                                                              | User's choice (7 Dec 2026)                                                                                                     |
| Screens for groups 6–11   | The proposed rows under Screens                                                                                                                                                                  | To approve at Gate 1; the design has none of them                                                                              |
| From use (groups 12–14)   | A default of 1 plate; ✓ fills the count; ✗ and Not eating today; undo back to the default; ✓ and ✗ on the grid; guest meals on Home; Plan days                                                   | User's choice (8 Dec 2026), after a manual check of groups 6–11                                                                |
| Default vs weight         | The default is plates (1); the weight turns plates into billable meals (breakfast 0.5)                                                                                                           | User's choice (8 Dec 2026): a default of 0.5 would bill breakfast as 0.25                                                      |
| Plan days over set days   | Replaces what was set; guest meals stay                                                                                                                                                          | User's choice (8 Dec 2026): the latest choice wins                                                                             |
| Plan days reach           | From today to the end of next month; "Rest of month" is the start date's month                                                                                                                   | User's choice (8 Dec 2026); the members' date limit                                                                            |
| Screens for groups 12–14  | The rows agreed on 8 Dec 2026 under Screens                                                                                                                                                      | User's choice (8 Dec 2026); the design has none of them                                                                        |
| From use (groups 15–16)   | Small plan and undo answers; undo many in one request; ✓ Eating today; the today buttons as toggles; the Planned list with Edit and Clear                                                        | User's choice (9 Dec 2026), after a manual check of groups 12–14                                                               |
| Today buttons             | Toggles: pressed when every open session has the answer; pressed again is Undo for all; only changed sessions are sent                                                                           | User's choice (9 Dec 2026); rejected: off once applied, or pressable but sending nothing                                       |
| Planned days              | A Planned list in the Plan days popup with Edit and Clear; runs grouped by the API so the mobile app gets the same                                                                               | User's choice (9 Dec 2026); rejected: a calendar (more design work), a line on Home (a bigger Home read)                       |
| Undo after the lock       | Skipped and listed, as a plan, so undoing a range never fails for one closed meal                                                                                                                | Agreed 9 Dec 2026 with undo many; changes B57's 400                                                                            |
| Cache shape               | One cached record per screen (today's meals, a month's grid), changed in place by each answer; no record per meal entry                                                                          | Agreed 9 Dec 2026: totals and Cook for are the API's calculations, so the web never works them out                             |
| From use (groups 17–18)   | Confirm today's meals on Home; today's cells editable on Home for the owner and managers                                                                                                         | User's choice (9 Dec 2026), after a manual check of groups 15–16                                                               |
| Closing time for staff    | Stays a member's lock; the owner and managers change any meal at any time until the month closes                                                                                                 | User's choice (9 Dec 2026); rejected: My meals today closing for everyone                                                      |
| Confirm on Home           | One button confirms every waiting session of today, closed or not; the grid's per-session Confirm keeps working after closing                                                                    | User's choice (9 Dec 2026); rejected: refusing a per-session confirm after closing (a session is confirmed after it is cooked) |
| Edit on Home              | Today only, with the grid's popups; other days on Meals                                                                                                                                          | User's choice (9 Dec 2026)                                                                                                     |
| From use (groups 19–22)   | Home guests in one request; this month is the last; a member changes today only; Plan days on Meals, for others too; Confirm… removed                                                            | User's choice (9 Dec 2026), after using groups 17–18                                                                           |
| Home guests request       | One request per Save for the whole day, all or nothing                                                                                                                                           | User's choice (9 Dec 2026); rejected: a second endpoint for several sessions beside the old one (two endpoints doing one job)  |
| Last month                | This month, for everyone: the month choice, setting meals, Plan days and the Planned list                                                                                                        | User's choice (9 Dec 2026); changes "Date limits" and "Plan days reach". A plan for the 1st of next month waits for that day   |
| A member's direct changes | Today only, before the lock, kept by the API as well as the web                                                                                                                                  | User's choice (9 Dec 2026): a rule only the web keeps is a rule another client breaks                                          |
| Plan for others           | `membership_ids` on the plan endpoint; a member naming another is 403; a plan skips confirmed sessions for everyone; the Planned list only with Me                                               | User's choice (9 Dec 2026); rejected: one request per member, a separate endpoint for the owner and managers                   |
| Confirm…                  | Removed from Meals: Plan days and Confirm today's meals stay; past days are confirmed per session on the grid; the confirm API keeps its range                                                   | User's choice (9 Dec 2026)                                                                                                     |
| From use (groups 23–26)   | Later days count only what was planned; no read after a plan; plans of others in Plan days; compressed answers |
| Later-day defaults        | A default counts on today and earlier unconfirmed days only; a later day shows 0 until planned, and its default counts from the day it becomes today |
| Grid after a plan         | The plan and undo answers carry every changed cell and the changed totals of this month's grid; the web applies them, nothing read again |
| Planned for others        | One `GET /meal-entries/planned` gives the owner and managers everyone's runs; the popup filters them by Whose meals; undo takes `membership_ids` as plan does |
| Compression               | FastAPI's gzip middleware for answers over about 1 KB, rather than a smaller grid shape that would move the default rule into the web |

## Constraints

- Follow [tech-stack.md → Project conventions](../tech-stack.md#project-conventions):
  `CoreRouter` only, `set_response_message` on every endpoint, business
  rules in `service.py`, roles checked in the router, config only through
  `app.core.config.settings`.
- Fetch current docs with `ctx7` for every library this phase touches, at
  the installed version, before coding: FastAPI, Pydantic (`Decimal` fields
  with `multiple_of`), SQLModel and SQLAlchemy (insert … on conflict do
  update, `numeric`), Alembic (recreating a CHECK, inserting rows in a
  migration), Python `zoneinfo`, Ember (query params on a route), WarpDrive
  (request builders, cache), MSW, Playwright.
- Every behaviour is built test-first, as in [testing.md](../testing.md).
- The schema follows [data-model.md](../data-model.md); a change to it is
  agreed with the user first.
- Counts and weights are `Decimal`, never float; money is `Decimal`
  (`numeric(12,2)` at rest), and the cost per meal keeps full precision
  until shown (BR-10). Every change is one database transaction with its
  `change_log` row.
- Every query is scoped to the current home, and roles are checked in the
  router.
- Nothing is erased: meals set to 0 keep their row, sessions turned off
  keep their meals, and every change is in `change_log`. The one removal
  is a member's undo (group 12), kept in `change_log`.
- `api/openapi.json` is exported and the web types regenerated
  (`make api-types`) after any endpoint change; the mobile client comes
  with the first `[mobile]` phase.
- Config comes from env vars; this phase adds none.
- Alembic migrations apply cleanly to Phase 2's database.
- No new dependency is expected; anything else is asked first.
