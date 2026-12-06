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

**Out of scope**

- Groceries, so a real cost per meal and each member's meal cost: Phase 4.
- "Bulk edit a day" (`WebMeals.html`): cells are changed one at a time.
- Session names and order (FR-106's "set the order"): the design has none;
  sessions are always Breakfast, Lunch, Dinner in that order.
- Default meal patterns and a meal cut-off time (Later, P2).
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

## Screens

Every screen follows its design. Differences agreed with the user on
6 Dec 2026 (Phase 3 spec). Parts from later phases are hidden, not greyed
out, and the brand is "Colivo". Phase 1 and 2 differences still apply.

| Screen            | Design file                                                                                            | Differences                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| ----------------- | ------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Meal grid         | `web/WebMeals.html`                                                                                    | Clicking a cell opens a popup with **Own** and **Guests** − / + steppers (as in `mobile/Meals.html`) and Save; a member's own cells open from today on, every cell for the owner and managers; other cells don't open. Clicking a Home guests cell opens the same popup with a stepper per session (owner and managers). No **Bulk edit a day** (out of scope). The Live cost per meal card shows "—" and "Shows after the first groceries", with the billable meals ("107 billable meals"), until Phase 4. By member shows Meals (billable) without the Cost column or the All row's cost, until Phase 4. **Confirm today's meals** and the Confirm buttons are for the owner and managers only. The month choice lists the home's first month to next month. The footer note's "change in Home settings › Home rules" links to Home rules. The grid lists every day of the month under the month's name ("December"), without "1–12 shown" and "Scroll for 13–31" (agreed in group 3). The Today card leaves out the line naming who is cooked for ("3 members + 1 home guest (landlord)"): home guests have no names (agreed in group 4). The Confirmed column shows a **Confirm lunch** button for a waiting session on today or an earlier day, to the owner and managers, so a past day can be confirmed too (agreed in group 4). The footer note is added in group 5, with the sessions it names (agreed in group 4). |
| Home (every role) | `web/WebDashboard.html`, `web/WebManagerHome.html`, `web/WebMemberHome.html`, `web/WebKeeperHome.html` | Only the **Today's meals** and **My meals today** cards are added; the other cards stay as built (later phases). My meals today has − / + steppers for every role, the owner's too (the owner's design shows plain counts), and only for someone who lives in the home today. Today's meals shows "Confirm dinner ›" to the owner and managers. While only one person lives in the home, Today's meals keeps the empty state ("Only you so far…", `WebHomeEmpty.html`). My meals today still shows there, above the setup checklist (`WebHomeEmpty.html` has none), so a lone owner logs meals from the first day (agreed 6 Dec 2026, group 2). Both meal cards sit at the top of the wide column, as in every Home design. The member's "My meals ›" card waits for Phase 4 with its cost; the Cost per meal card stays "—".                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| Home rules        | `web/WebSettings.html`                                                                                 | **Meal sessions** (Breakfast, Lunch, Dinner toggles) and **Breakfast counts as** (Half a meal, 1 meal) are a card of their own above the rules form, with its own **Save sessions** (the design: inside the rules form, one Save rules), because sessions apply from today and rules from a version date. Managers and members see the card as text. Phase 2's differences for this page still apply.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| App shell         | `web/WebHomeEmpty.html`                                                                                | The sidebar gains **Meals** under Home, as designed, for every member.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |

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
| GET    | `/api/v1/meals?month=YYYY-MM` | Logged in | —       | 200 `MealMonthOut` (`month`, `months` the choice offers, `today`, `last_day` one may log, `sessions`, `members` who lived here that month, `entries`, `day_totals`, `member_totals`, `total`). 400 a month outside the home's first month to next month. 422 a bad month. **New** |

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

## Data model changes

The full schema and ER diagram are in [data-model.md](../data-model.md);
this is the delta agreed at Gate 0 on 6 Dec 2026.

| Table                 | Change                                                                                                       | Group and migration              |
| --------------------- | ------------------------------------------------------------------------------------------------------------ | -------------------------------- |
| `meal_session`        | New: `kind` (breakfast, lunch, dinner), `is_on`; three rows for every home, Lunch and Dinner on              | 2 · `<rev>_meal_entries.py`      |
| `meal_entry`          | New: `own` and `guests` per member, date and session                                                         | 2                                |
| `change_log`          | Entity CHECK gains `meal_session`, `meal_entry` (group 2) and `meal_session_day` (group 4)                   | 2, 4                             |
| `meal_session_day`    | New: home guests and the confirmation per session and date                                                   | 4 · `<rev>_meal_confirmation.py` |
| `meal_session_weight` | New: a session's weight from a month; every home gets breakfast 0.5, lunch and dinner 1 from its first month | 4                                |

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

## Decisions

| Decision             | Choice                                                                                                                                         | Why                                                                                 |
| -------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- |
| Scope                | Meal sessions, logging meals, Today's meals and Cook for, the meal grid, home guests, confirmation, billable meals and the cost per meal maths | User's choice (6 Dec 2026): core meals and what the roadmap phase needs             |
| Bulk edit a day      | Out of scope; hidden                                                                                                                           | Not in the roadmap item; cells change one at a time                                 |
| Groups               | Groundwork → log my meals today → meal grid → home guests, confirmation and billable meals → meal sessions on Home rules → verify              | User's choice: thinnest slice first, demoable after group 2                         |
| Merge bar            | The usual gate and CI green                                                                                                                    | User's choice; no files or private data in this phase                               |
| Changing a grid cell | A popup with Own and Guests steppers and Save                                                                                                  | User's choice; keyboard-friendly, works at 320px, reuses My meals today's stepper   |
| Data model           | The four contested choices above                                                                                                               | Agreed at Gate 0 (6 Dec 2026)                                                       |
| Who has meals        | Members with a stay on the date; an owner who doesn't live there has none                                                                      | Settled at Gate 0; the same stays rent uses                                         |
| Date limits          | Members: today to the end of next month. Owner and managers: the home's first month to the end of next month                                   | Settled at Gate 0; no month is closed before Phase 6                                |
| Sessions turned off  | No new meals or confirmations; past meals kept; at least one session on                                                                        | Settled at Gate 0 (FR-106); a home with no session can't log meals                  |
| No entry             | Means 0 meals; setting both counts to 0 keeps the row                                                                                          | Settled at Gate 0; default patterns are Later, nothing is deleted                   |
| Guest steps          | Guest meals in half steps (FR-08); home guests whole numbers                                                                                   | Settled at Gate 0; a home guest is a person                                         |
| Totals               | Computed from PostgreSQL on each read; no Redis cache                                                                                          | Settled at Gate 0; NFR-05 allows a cache, a 15-member month doesn't need one        |
| Cost per meal        | Built and unit-tested now; the API sends `null` and the web "—" until Phase 4                                                                  | Settled at Gate 0; there are no groceries yet                                       |
| Confirming twice     | Keeps the first confirmation, no error                                                                                                         | Settled at the spec; "Confirm today's meals" can include a confirmed session        |
| Rule refusals        | 400 with a code (`meal_locked`, `outside_stay`, `out_of_range`, `session_off`, `too_early`, `no_session_on`); 403 only for a role              | Settled at the spec; as Phase 2's "room full"                                       |
| Grid totals          | Day totals and the month row count logged meals without weights; By member and the cost card count billable meals                              | Settled at the spec; matches the design, where October is all confirmed at weight 1 |
| Saving a stepper     | Each popup or My meals today change is one request on Save or after a short pause, never one per tap                                           | Settled at the spec; the user's "no request unless the value really changed" rule   |
| Module               | New `meals` backend module; web `components/meals/`                                                                                            | Settled at the spec; follows the module list in tech-stack.md                       |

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
  keep their meals, and every change is in `change_log`.
- `api/openapi.json` is exported and the web types regenerated
  (`make api-types`) after any endpoint change; the mobile client comes
  with the first `[mobile]` phase.
- Config comes from env vars; this phase adds none.
- Alembic migrations apply cleanly to Phase 2's database.
- No new dependency is expected; anything else is asked first.
