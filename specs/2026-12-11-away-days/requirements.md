# Phase 3c — Away Days: Requirements

## Context

Phase 3c follows Phase 3b in the [roadmap](../roadmap.md). It was asked
for on 11 Dec 2026, during Phase 3b's manual check. Phases 1 to 3b
delivered sign-up and log-in, members and roles, a person in several
homes, changing a phone or email, the home's setup (rooms, rent, home
rules, contacts, bills, ID documents and photos), meals (sessions, the
meal grid, confirmation, defaults, Plan days and change requests), phones
and emails for every member, and corrected stays.

The gap: a member who still lives in the home is sometimes out for a few
days (visiting family). That is not leaving the home: Deactivate and the
Stays card's **Moved out** are for that, and they change log-in, rent and
shares. Today the only tool is Plan days → Not eating, which covers future
days only, needs the member to plan every session, and says nothing about
where they are. Everyone else keeps asking "is Maruf eating today?", and
past days a member was away stay counted at the usual meals unless someone
fixes each cell.

After this phase a member says **"I'm away"** from a date to a date; their
meals on those days are Not eating, guest meals stay, and everyone sees who
is away. Past days are a request the owner or a manager answers, because
those days may already be confirmed and billed. The owner and managers
manage anyone's away days, past days included.

It serves the [mission](../mission.md)'s "every member logs their own
meals" (one entry for a week away, not a cell per session) and its goal of
exact bills: a member away is never billed a default meal. Nothing else
changes: rent, bills, room, stays and log-in stay as they are.

Design references (`colivo-design` has no Away screen; every piece below
is a difference agreed on 11 Dec 2026, see [Screens](#screens)):

- `colivo-design/web/WebMemberHome.html` and `WebManagerHome.html`: Home,
  where "I'm away…" and the "Away today" line go.
- `colivo-design/web/WebMemberDetail.html`: a member's page, which gains
  the Away days card.
- `colivo-design/web/WebMembers.html`: Members & roles, the row tag.
- `colivo-design/web/WebMeals.html`: the meal grid, the shaded days and
  the Change requests card.

Technical rules: [tech-stack.md](../tech-stack.md); schema:
[data-model.md](../data-model.md).

## Scope

**In scope**

- **"I'm away"** for a member: add, change and cancel their own away days
  from today on, with an optional note
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Meals follow:** every session that is on, on those days, is Not
  eating; guest meals stay; shortening or cancelling puts the days back to
  the usual meals.
- **The owner and managers manage anyone's away days,** past days
  included, on the member's page
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Past days by request:** a member's away days that start before today
  wait for the owner or a manager, who approves or declines on Needs you
  and Change requests
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Guest meals over the range:** the away dialog can set guest meals per
  session for all the away days
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Everyone sees it:** "Away: Maruf, 12–15 Dec" on Home (today and
  coming, group 6; first built as "Away today: Maruf, until 15 Dec"), an
  "Away until 15 Dec" tag on Members, and the member's away days shaded on
  the meal grid
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).

**Out of scope**

- Rent, bills, shares, room and log-in: away days change meals only
  (roadmap).
- Away days with no last day ("until further notice"): a member away that
  long is deactivated.
- Notifying anyone of an away day or a request's answer: Phase 8 (Inbox).
  The Needs you and Change requests cards are read when a page opens, as
  in Phase 3.
- Guest meals on a request for past days: the owner or a manager sets
  them after approving.
- Trimming away days when a stay is shortened or a member deactivated:
  days outside a stay are never read (see Decisions).
- The mobile app.

## Features

### I'm away (a member's own)

Who: every member, for themselves.

- **Add:** From (today or later), To (on or after From, at most 92 days
  in all), an optional note (up to 200 characters). Saved at once as
  away days (approved).
- **Meals follow:** on every day and every session that is on, the
  member's own meals become 0 with the Not eating mark (✗), as Plan days →
  Not eating writes them; guest meals already saved stay. Today's sessions
  already closed or confirmed are left as they are and listed in the
  answer ("Lunch today was already closed: ask to change"), as Plan days
  skips them.
- **The guard:** a default meal never counts on an approved away day, in
  the live count, at confirmation, or in a session added or turned on
  while the member is away.
- **Change and cancel:** the member changes the dates and note of their
  away days, and cancels them, for today and later only. Cancelling
  "8–15 Dec" on 11 Dec leaves "8–10 Dec"; days already past stay as they
  are. Days that stop being away go back to the usual meals: the entry is
  removed (as Undo), so the default counts again on today; later days
  count what is planned (Phase 3 B81). Saved guest meals stay.
- **On an away day,** the member's own meal change, ✓ I'm eating and ✗
  are refused: "You're away on 12 Dec. Shorten your away days first."
  Plan days skips away days with the reason "away".
- The member sees their own current, coming, waiting and declined away
  days, with the note, in the I'm away dialog.

### The owner and managers manage anyone's

Who: the owner and every manager, for any member, the owner and managers
included, as they change anyone's meals (FR-09).

- An **Away days** card on a member's page lists that member's away days,
  latest first, with who added them, the note, and Waiting or Declined
  where it applies; cancelled ones aren't listed (they are in history).
- **Add, change and cancel** any days, past days included. On past days
  every session that is on becomes Not eating, confirmed sessions
  included: billable meals change at once, each change in history (an
  owner or manager edit to a confirmed session, FR-09, FR-75).
- **Days taken out** go back to the usual meals: on a confirmed day the
  member's default is written as their meals, as confirming would have
  done; on an unconfirmed day today or earlier the default counts again;
  later days count what is planned.
- The days must lie inside one of the member's stays.

### Past days by request

Who: a member asks for their own; the owner or a manager answers.

- Away days a member adds that **start before today** are a request as a
  whole: nothing changes until it is answered. The dialog says "Waiting
  for the owner or a manager" and the member can cancel it.
- The owner and managers see open away requests on Home's **Needs you**
  and Meals' **Change requests** cards, beside meal change requests, with
  **Approve** and **Decline**. Approving makes them away days and writes
  the meals as above, in the same save; declining keeps the request in
  history and the member sees "Declined" and can ask again.
- A request blocks overlapping away days, like approved ones.

### Guest meals over the range

Who: a member on their own days today and later; the owner and managers
on any days.

- The add and change dialogs have an optional guest count per session
  that is on; set, it is written for every away day in that session, with
  own 0. Left empty, saved guest meals stay as they are.
- Requests for past days carry no guest meals.

### Everyone sees it

Who: every member sees the dates; the note is seen only by the member, the
owner and managers.

- **Home:** "Away today: Maruf, until 15 Dec" on Today's meals, one line
  listing everyone away today; no line when nobody is. _Changed on 13 Dec
  2026 (group 6):_ "Away: Maruf, 12–15 Dec; Hijam, 20–22 Dec", everyone's
  approved away days from today to the end of this month, earliest first.
- **My Home's buttons** _(group 6)_: **I'm away…** is pressed and reads
  "I'm away · until 15 Dec" while I'm away today; **Plan days…** is
  pressed and reads "Plan days · until 20 Dec" when I answered a meal on a
  day after today this month (away days not counted).
- **Members:** an "Away until 15 Dec" tag on the row of anyone away today,
  in the members' and the staff's tables.
- **Meal grid:** a member's cells on their away days are shaded and read
  "away" by a screen reader; a change's answer updates them with no second
  read.

### History

Every add, change, cancel, approval and decline is a `change_log` row
(`entity = absence`): who, when, the old and new dates, note and status.
Each meal written or put back is a `meal_entry` history row, as in
Phase 3 (FR-27).

## Screens

Every screen follows its design. `colivo-design` has no Away screen; the
differences below were agreed with the user at Gate 0 (11 Dec 2026).
Phase 1, 2, 3 and 3b differences still apply.

| Screen                        | Design file                                                                     | Differences                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| ----------------------------- | ------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Home (every role)             | `colivo-design/web/WebMemberHome.html`, `colivo-design/web/WebManagerHome.html` | An **I'm away…** button beside Plan days on My meals today, opening a dialog (From, To, note, guest meals per session) that lists the member's own away days with Change and Cancel. An "Away: Maruf, 12–15 Dec; Hijam, 20–22 Dec" line on Today's meals (group 6; first "Away today: Maruf, until 15 Dec"). I'm away… and Plan days… pressed, with their last day, while I'm away today or have plans (group 6). Away requests on Needs you (staff). |
| Member's page                 | `colivo-design/web/WebMemberDetail.html`                                        | An **Away days** card below Stays, for the owner and managers, with Add, Change and Cancel (the same dialog, past days allowed).                                                                                                                                                                                                                                                                                                                      |
| Members                       | `colivo-design/web/WebMembers.html`                                             | An "Away until 15 Dec" tag on the row of anyone away today, in both tables.                                                                                                                                                                                                                                                                                                                                                                           |
| Meals (grid, Change requests) | `colivo-design/web/WebMeals.html`                                               | A member's cells on away days are shaded, with "away" for screen readers. Away requests listed on Change requests with Approve and Decline.                                                                                                                                                                                                                                                                                                           |

## API

All under `/api/v1/`, in the `StandardResponse` envelope
([tech-stack.md → API response format](../tech-stack.md#api-response-format)).
Every endpoint names its home in `X-Colivo-Home`. A change's answer is
`AwayChangedOut`: `away` (the away days as `AwayOut`), `skipped` (meals
left as they were, with why), `today` (Today's meals' change, as Plan
days' `TodayChangeOut`) and `month` (the grid's change, as Plan days'
`MonthChangeOut`), so the web reads nothing again.

| Method    | Path                                              | Role                                         | Request                                                                                                 | Response                                                                                                                                                                                                                                                                                                                                               |
| --------- | ------------------------------------------------- | -------------------------------------------- | ------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| GET       | `/away-days`                                      | everyone                                     | `membership_id?` (none = me)                                                                            | 200 `list[AwayOut]`: `id`, `membership_id`, `first_day`, `last_day`, `note`, `status`, `added_by` (name), latest first, cancelled left out. A member gets their own; naming another member is 403. 404 another home's member (group 2; `membership_id` for staff, group 3)                                                                             |
| POST      | `/away-days`                                      | everyone                                     | `membership_id?` (none = me), `first_day`, `last_day`, `note?`, `guests?` (`meal_session_id`, `guests`) | 201 `AwayChangedOut`. A member's days starting before today are a request (`status = pending`, nothing written; group 4). 400 longer than 92 days, outside the stay, before today for a member (until group 4); 403 a member naming another; 404; 409 overlap; 422 last before first, note over 200, a bad count (group 2; guests, group 5)            |
| PATCH     | `/away-days/{away_id}`                            | the member (today and later), owner, manager | `first_day?`, `last_day?`, `note?`, `guests?` (at least one)                                            | 200 `AwayChangedOut`. 400 as POST, or a member changing a past day; 403 another member's; 404; 409 overlap, or not approved; 422 (group 2; past days for staff, group 3)                                                                                                                                                                               |
| POST      | `/away-days/{away_id}/cancel`                     | the member, owner, manager                   | —                                                                                                       | 200 `AwayChangedOut`. A member's approved days keep their past part; a pending request is cancelled whole. 403 another member's; 404; 409 already cancelled or declined (group 2; staff, group 3; requests, group 4)                                                                                                                                   |
| GET       | `/away-days/requests`                             | owner, manager                               | —                                                                                                       | 200 `list[AwayOut]`: the home's pending requests, with the member's name, oldest first. 403 a member (group 4)                                                                                                                                                                                                                                         |
| POST      | `/away-days/{away_id}/approve`                    | owner, manager                               | —                                                                                                       | 200 `AwayChangedOut`: meals written as for past days. 403 a member; 404; 409 not pending, or now overlapping (group 4)                                                                                                                                                                                                                                 |
| POST      | `/away-days/{away_id}/decline`                    | owner, manager                               | —                                                                                                       | 200 `AwayOut`. 403; 404; 409 not pending (group 4)                                                                                                                                                                                                                                                                                                     |
| GET       | `/meals/today` _(changed)_                        | everyone                                     | —                                                                                                       | 200: each member gains `away_until` (their last away day when away today, else null) (group 2); `away` (`membership_id`, `name`, `first_day`, `last_day`: approved away days touching today to the end of this month, earliest first) and `my_planned_until` (my last answered day after today this month, away days not counted; else null) (group 6) |
| GET       | `/members` _(changed)_                            | everyone                                     | —                                                                                                       | 200: each current member gains `away_until` (group 5)                                                                                                                                                                                                                                                                                                  |
| GET       | `/meals` _(changed)_                              | everyone                                     | `month`                                                                                                 | 200: each grid member gains `away` (`first_day`, `last_day`) for the month's approved away days (group 5)                                                                                                                                                                                                                                              |
| PUT, POST | `/meal-entries`, `/meal-entries/plan` _(changed)_ | everyone                                     | as before                                                                                               | A member's own change on an away day is 400 "You're away on 12 Dec. Shorten your away days first."; Plan days skips away days with the reason `away` (group 2)                                                                                                                                                                                         |

## Data model changes

Agreed with the user at Gate 0 on 11 Dec 2026. The full schema and the ER
diagram are in [data-model.md](../data-model.md); the decision is under
[Away days](../data-model.md#away-days-agreed-11-dec-2026).

- **New table `absence`:** a member's away days, `first_day` to
  `last_day` (both counted), an optional `note`, a `status` (`approved`,
  `cancelled`; `pending`, `declined` from group 4), `created_by`, and
  `decided_by` / `decided_at` for an answered request (group 4).
- **`change_log.entity`** gains `absence`.
- **Meals are written as entries** (1A): own 0 with the Not eating mark on
  every away day and session that is on, guests kept, so billing, the grid
  and the totals keep reading only `meal_entry`; one guard where defaults
  are read keeps a default from counting on an approved away day.
  Rejected: reading the away days live in every meal query (one missed
  filter is a silent billing bug).
- **Requests are `absence` rows with `status = pending`** (2A). Rejected:
  an `absence_request` table copied on approval (two tables for one
  thing).
- **Cancelling sets `status = cancelled`** (3A); the row is kept.
  Rejected: deleting it with its history (breaks "never a delete" for no
  gain; the status filter is needed anyway).
- **Migrations:** group 2 `<rev>_away_days.py` (the table, `approved` and
  `cancelled`, the `change_log` value); group 4 `<rev>_away_requests.py`
  (`pending`, `declined`, `decided_by`, `decided_at`). Groups 3 and 5 have
  none. Phase 3b data is untouched.

## Decisions

| Decision                              | Choice                                                                                                                                                                    | Why                                                                                                                                      |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Scope                                 | I'm away; the owner and managers manage anyone's; past days by request; guest meals over the range; everyone sees it                                                      | User's choice (11 Dec 2026): all four roadmap items                                                                                      |
| Groups                                | Groundwork → a member's own (today and later) → the owner and managers → past-day requests → guests, Members tag and grid shading → verify                                | User's choice: the thinnest slice first, each group demoable                                                                             |
| Merge bar                             | Phase 3b's checks plus CI green on the pull request, and the manual checks                                                                                                | User's choice                                                                                                                            |
| How meals follow                      | Written as entries (own 0, ✗, guests kept) plus a guard on defaults                                                                                                       | Gate 0 (1A): billing keeps reading only `meal_entry`                                                                                     |
| Requests                              | `absence` rows with `status = pending`                                                                                                                                    | Gate 0 (2A)                                                                                                                              |
| Cancelling                            | `status = cancelled`, row kept                                                                                                                                            | Gate 0 (3A)                                                                                                                              |
| Dates                                 | `first_day` and `last_day`, both counted                                                                                                                                  | Gate 0: the screen and the database say the same dates (stays use "the day they left")                                                   |
| A range that starts in the past       | A member's is a request as a whole                                                                                                                                        | Gate 0: one row, one answer; the dialog says nothing changes until approved                                                              |
| What a member changes                 | Their own days from today on; the past part stays                                                                                                                         | Gate 0: past days may be billed                                                                                                          |
| Today's closed sessions               | Skipped for a member and listed, as Plan days                                                                                                                             | Gate 0: the member's lock (Phase 3)                                                                                                      |
| A member's meals on an away day       | Refused, pointing to shortening; Plan days skips with `away`; the owner and managers still change any cell                                                                | Gate 0: away and eating can't both be true                                                                                               |
| Longest                               | 92 days                                                                                                                                                                   | Gate 0: longer is leaving (Deactivate)                                                                                                   |
| Stays                                 | Not trimmed; days outside a stay are never read                                                                                                                           | Gate 0: every reader looks only inside stays                                                                                             |
| Guest meals on requests               | None                                                                                                                                                                      | Gate 0: nothing to store until approval                                                                                                  |
| Who sees the note                     | The member, the owner and managers                                                                                                                                        | Gate 0: it may be private                                                                                                                |
| Overlap                               | Checked in the service under the member's row lock; no `btree_gist`                                                                                                       | As stays (Phase 1)                                                                                                                       |
| Who manages anyone's                  | The owner and every manager, for anyone, the owner included                                                                                                               | Away days change meals only, and staff change anyone's meals (FR-09); not stays' manager rule                                            |
| Module                                | `backend/app/modules/meals/away.py`, the model in `meals/models.py`, the endpoints in `meals/router.py`                                                                   | Away days change meals only; a topic of its own, as `eating.py` and `requests.py`                                                        |
| Where the Home line's data comes from | `away_until` on each member of `GET /meals/today`                                                                                                                         | Home reads nothing more (the cache rule)                                                                                                 |
| Home's away line and buttons          | `away` and `my_planned_until` on `GET /meals/today`; the line shows today and coming away days to the end of this month; Plan days counts days after today, not away days | User's choice (13 Dec 2026, after the manual checks); no extra read on Home (the cache rule); today and away days have their own buttons |
| Back to the usual meals               | `put_back` (Undo) on unconfirmed days; the default written on confirmed days                                                                                              | One rule with Undo; a confirmed day counts no live default                                                                               |

## Constraints

- Follow [tech-stack.md → Project conventions](../tech-stack.md#project-conventions)
  and [Validation](../tech-stack.md#validation).
- Fetch current docs with `ctx7` for every library the phase touches
  (FastAPI, Pydantic, SQLModel and SQLAlchemy, Alembic, Ember, WarpDrive,
  Tailwind CSS, MSW, Playwright) before coding, at the installed versions.
- Every behaviour is built test-first, as in [testing.md](../testing.md).
- The schema follows [data-model.md](../data-model.md); a change to it is
  agreed with the user first.
- Money is `Decimal`, never float, and every money change is one database
  transaction. Away days, with their meals and history, are one
  transaction under a lock on the member's row.
- Every query is scoped to the current home, and roles are checked in the
  router.
- Nothing is erased: cancelled and declined away days are kept, and every
  change is in `change_log`.
- `api/openapi.json` is exported and the web types regenerated
  (`make api-types`) after any endpoint change.
- Config comes from env vars, with `.env.example` updated and no secrets
  committed (this phase adds none).
- Alembic migrations apply cleanly to a Phase 3b database.
