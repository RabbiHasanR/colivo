# Phase 3b — Member Details: Phones, Emails and Stays: Requirements

## Context

Phase 3b follows Phase 3 in the [roadmap](../roadmap.md). It was asked
for on 10 Dec 2026, while checking Phase 3. Phases 1 to 3 delivered
sign-up and log-in, members and roles, a person in several homes, changing
a phone or email, the home's setup (rooms, rent, home rules, contacts,
bills, ID documents and photos) and meals: sessions, the meal grid,
confirmation, defaults, plans and change requests.

Two gaps showed up in use:

- **Members can't reach each other.** Phase 2's B80 kept phones and emails
  from members, so a member who wants to call a housemate has to ask the
  owner. After this phase every member sees the current members' phones
  and emails.
- **A stay entered by mistake can't be fixed.** A **stay** is a
  `membership_period`: from the day a member starts living in the home to
  the first day they no longer do. Deactivating Maruf on 2 Dec by mistake
  and reactivating him from 3 Dec leaves 2 Dec outside his stays, because
  reactivating must start after the last stay ended. The meal grid shows
  "—" for that day ("Maruf didn't live here on 2 Dec", Phase 3 group 29)
  and his meals can't be set. Only the first stay's start (the join date)
  can be edited today. After this phase the owner or a manager sees a
  member's stays, changes a stay's dates, and undoes a leaving, with every
  change kept in history and the member's meals following the stay.

It serves the [mission](../mission.md)'s "every member logs their own
meals" (a member who can't log a day they lived here can't) and its goal of
replacing the spreadsheet: Phase 6 works out "who lived here in October"
from stays (FR-92), so they must be right. Nothing here moves money.

Design references:

- `colivo-design/web/WebMembers.html`: Members & roles, the table the
  Phone column joins.
- `colivo-design/web/WebMemberDetail.html`: a member's page, which shows
  the phone under the name; the Stays card sits on the same page.

Technical rules: [tech-stack.md](../tech-stack.md); schema:
[data-model.md](../data-model.md).

## Scope

**In scope**

- **Phones and emails for everyone:** a Phone column on Members, for
  members and staff alike, and Phone and Email on a member's page, for
  the current members
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Stays card:** the owner and managers see a member's stays on the
  member's page
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Change a stay's dates:** its start, and for an ended stay the day they
  left, with the member's meals following the change
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Undo a leaving:** on an ended stay, join it with the next one, or, when
  it is the last one, reopen it and make the member active again
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).

**Out of scope**

- A member seeing their own stays (on My profile): not asked for.
- Past members' phones and emails for members: past members stay hidden
  from members, as do ID documents.
- Adding a stay in the middle of the past (a member who was away for a
  month): Deactivate and Reactivate already make gaps; this phase only
  changes and joins the stays that exist.
- Rent and bill shares for the days a correction adds or removes: nothing
  is billed until Phase 6, which reads the stays as they are at close. A
  correction that reaches into a closed month is decided in Phase 6
  ([data-model.md → Open questions](../data-model.md#open-questions)).
- Notifying the member of a stay correction: Phase 8 (Inbox).
- The mobile app.

## Features

### Phones and emails for everyone

Who: every member sees them; nothing changes in who may edit them
(Phase 1c).

- Members & roles shows each current member's phone in a Phone column,
  "—" when they have none. The owner and managers see the same column in
  their table.
- A member's page shows their phone and email, "Not added yet" for one
  they don't have (as the staff's page shows them).
- A member still sees only current members: no past members, no ID
  documents, no Status or ID columns. It reverses Phase 2's B80 for
  phones and emails only.

### Stays

Who: the owner changes anyone's stays; a manager changes members' stays,
not a manager's or the owner's (as deactivating, FR-80). Members don't see
the Stays card.

- A member's page shows a **Stays** card for the owner and managers,
  latest first (changed after the manual check, 11 Dec 2026):
  - **Living here** "3 Dec 2026 – now" for the open stay; **Lived here**
    "1 Sep 2026 – 1 Dec 2026" for an ended one, to its **last day here**
    (one day before the day they left), as the meal grid shows it;
  - **Moved out** "2 Dec 2026" (or "2 Dec – 4 Dec 2026", or "since 2 Dec
    2026" after the last stay) for the days between stays: a line of its
    own, with **Undo leaving** on it;
  - a line under the list says what Change dates and Undo leaving do.
    An owner who doesn't live in the home has none ("No stays").
- **Change dates** on a stay sets its start and, for an ended stay, its
  **last day here**; the API keeps the day they left (the first day they
  no longer live there, as Deactivate's date), one day later. Rules:
  - the day they left is on or after the start, and not after today;
  - stays don't overlap; one may end on the day the next starts. An
    overlap says "This overlaps their stay from 1 Dec 2026. If they never
    left, use Undo leaving.";
  - the open stay's start is the join date: changing it is the same as
    changing Joined on in the Edit form, under one rule.
- **Meals follow the stay** (agreed at Gate 0, 10 Dec 2026; the days
  added changed with the user, 11 Dec 2026):
  - days a change **adds** (Change dates or Undo leaving): the dialog asks
    for the member's own and guest meals on each day before today and
    session that is on, starting at 0 (today and later count usual meals); every one is written, 0 included, so no usual meal
    counts on a day nobody said was eaten. The Edit form's join date asks
    for none: days it adds are 0;
  - days a change **removes**: the member's meals on those days are
    removed and a pending change request there is declined, in the same
    save. The dialog warns before saving.
  - The answer says how many meals were written and removed.
- Moving the day a stay ended also moves the room stay and bill shares that
  ended on that day (Phase 2's `leave_home`), so they keep ending together.
- **Deactivate from a past day** removes the member's meals and declines
  their pending change requests from that day on, as a shorter stay does
  (found in the manual check, 11 Dec 2026: they were still billed).
- Every change is kept in history: who, when, the old and new dates, and
  each meal written or removed (FR-27).

### Undo a leaving

Who: as Stays.

- **Undo leaving** shows on the **Moved out** line after an ended stay.
  With a later stay after it, the two become one stay, from the first
  one's start to the later one's end (or now). The days between come back,
  with the meals entered as above. The later stay is kept in history.
  With several stays, only the two around that line join.
- On the **last** stay of an inactive member, it reopens the stay: the
  member is active again and can log in, and the room stay and bill shares
  that ended that day are reopened.
- Refused, with nothing changed: when that room is full now, or an active
  member now has their name (as Reactivate); on a stay that hasn't ended.

## Screens

Every screen follows its design. Differences agreed with the user on
10 Dec 2026 (Phase 3b spec). Phase 1, 2 and 3 differences still apply.

| Screen        | Design file                              | Differences                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| ------------- | ---------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Members       | `colivo-design/web/WebMembers.html`      | A **Phone** column after Name, in the members' and the staff's tables (the design has none); email is left out of the table so it fits from 320 px. The rest as built in Phase 2.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| Member's page | `colivo-design/web/WebMemberDetail.html` | Phone and Email shown to every member (the design shows the phone under the name; the Member card's facts keep the Phase 2 layout). A **Stays** card for the owner and managers, below the Member card, and its dialogs: not in the design, asked for in the roadmap. Agreed after the manual check (11 Dec 2026): each stay shows to its last day here ("Lived here 1 Dec 2026 – 1 Dec 2026", "Living here 3 Dec 2026 – now"), the days between stays or since the last one are a line of their own ("Moved out 2 Dec 2026"; first called "Away", renamed the same day so "away" can mean a later phase's Away days) with **Undo leaving** on it, **Change dates** is on each stay and asks for "Last day here", and a line under the list says what each does. Both dialogs ask for the own and guest meals of each day added (11 Dec 2026). |

## API

All under `/api/v1/`, in the `StandardResponse` envelope
([tech-stack.md → API response format](../tech-stack.md#api-response-format)).
Every endpoint names its home in `X-Colivo-Home`.

| Method | Path                                                | Role           | Request                                                                                                               | Response                                                                                                                                                                                                                                                                                                                                                                                                   |
| ------ | --------------------------------------------------- | -------------- | --------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GET    | `/members` _(changed)_                              | everyone       | —                                                                                                                     | 200: a member's answer gains `phone` and `email` for each current member (group 2)                                                                                                                                                                                                                                                                                                                         |
| GET    | `/members/{member_id}/stays`                        | owner, manager | —                                                                                                                     | 200 `StaysOut`: `editable` (may this viewer change them) and `stays` (`id`, `starts_on`, `ends_on`), latest first. 403 for a member; 404 another home's member (group 3)                                                                                                                                                                                                                                   |
| PATCH  | `/members/{member_id}/stays/{stay_id}`              | owner, manager | `starts_on?`, `ends_on?` (at least one); `meals?`: `served_on`, `meal_session_id`, `own`, `guests` for the days added | 200 `StaysChangedOut`: `stays` as above, `member` (as the members list has them), `meals_written` and `meals_removed` (totals, own and guests, as decimals). 400 overlap, left after today, left before start, an open stay's end, a meal outside the days added before today or in a session that is off; 403 member, or a manager on a manager's or the owner's; 404; 422 (group 3, changed 11 Dec 2026) |
| POST   | `/members/{member_id}/stays/{stay_id}/undo-leaving` | owner, manager | `meals` (required; `[]` for none), as above for the days that come back                                               | 200 `StaysChangedOut`. 400 a meal outside those days before today or in a session that is off; 403 as above; 404; 409 the stay hasn't ended, the room is full now, or an active member has their name; 422 a bad count (group 4, changed 11 Dec 2026)                                                                                                                                                      |
| POST   | `/members/{member_id}/deactivate` _(changed)_       | owner, manager | `on`                                                                                                                  | As before; from a past day, the member's meals and pending requests from that day on are removed (11 Dec 2026)                                                                                                                                                                                                                                                                                             |

## Data model changes

Agreed with the user at Gate 0 on 10 Dec 2026. The full schema and the ER
diagram are in [data-model.md](../data-model.md); the decision is under
[Stay corrections](../data-model.md#stay-corrections-agreed-10-dec-2026).

- **No new table or column.** `person.phone` and `person.email` exist;
  only what the API shows changes. `change_log` already allows
  `entity = membership_period` and `action = delete`.
- **`membership_period`:** both dates are now changed in place by the
  owner or a manager, with the old values in `change_log`. Undo a leaving
  with a later stay **joins the two into one row**: the earlier takes the
  later's end and the later row is deleted, the whole row kept in
  `change_log`. Rejected: keeping both rows touching (one stay as two
  rows, and a leaving that never happened still in the records) and a
  `cancelled_at` column (every stay query must filter it; one missed
  filter is a silent billing bug).
- **Index** `ix_membership_period_home_id_membership_id_starts_on` on
  `(home_id, membership_id, starts_on)`: the Stays card and the overlap
  check. Planned in Phase 1 for its first query; this is it.
- **Migrations:** group 3 only, `<rev>_stay_corrections.py`, adding the
  index; existing data is untouched. Groups 2 and 4 have none.

## Decisions

| Decision                         | Choice                                                                                                                                                   | Why                                                                                                                                                |
| -------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| Scope                            | Phones and emails for everyone; the Stays card and changing a stay's dates; undo a leaving                                                               | User's choice (10 Dec 2026); a member's own stays on My profile left out                                                                           |
| Groups                           | Groundwork → phones and emails → stays and changed dates → undo a leaving → verify                                                                       | User's choice: the smallest slice first, each group demoable                                                                                       |
| Merge bar                        | Phase 3's checks plus CI green on the pull request, and the manual checks                                                                                | User's choice                                                                                                                                      |
| Where phones show                | A Phone column on Members (both tables); Phone and Email on a member's page                                                                              | User's choice: email would make the table scroll on phones                                                                                         |
| Undo a leaving with a later stay | Join the two stays into one row; the later row deleted, kept in `change_log`                                                                             | Gate 0 (A1): one row is one stay, every stay query stays as it is                                                                                  |
| Meals on days added              | The dialog asks for own and guest meals per day before today and session that is on; every one is written, 0 included; today and later count usual meals | Changed with the user, 11 Dec 2026 (was Gate 0 B1: defaults on confirmed sessions): nobody's usual meals count on a past day nobody said was eaten |
| Meals on days removed            | Remove the member's meals and decline pending requests there, in the same save; warn in the dialog                                                       | Gate 0 (C1): one step; entries outside a stay would otherwise still be billable                                                                    |
| Who corrects                     | The owner, anyone's; a manager, members' only                                                                                                            | As deactivating and reactivating (FR-80, Phase 1)                                                                                                  |
| Undoing the last leaving         | Reopens the stay, the member is active, the room stay and shares that ended that day reopen; refused if the room is full now or the name is taken        | As Reactivate, plus the room back, since the leaving never happened                                                                                |
| Moving a stay's end              | Moves the room stay and bill shares that ended on the old date; no beds check for past days                                                              | They ended together at deactivation; the beds cap is about now                                                                                     |
| The join date                    | Changing the open or first stay's start and Joined on in the Edit form share one service rule                                                            | One rule, two places to set it (DRY for knowledge)                                                                                                 |
| Past members                     | Stay hidden from members, phones and emails included                                                                                                     | Roadmap: only current members' details are shared                                                                                                  |
| Rent and shares                  | Nothing to change now; Phase 6 reads stays at close and decides corrections to a closed month                                                            | Nothing is billed before Phase 6                                                                                                                   |
| Module                           | Stay corrections in `backend/app/modules/accounts/stays.py`                                                                                              | `accounts/service.py` is about 1,560 lines; a topic of its own, as `codes.py` and `contact.py`                                                     |
| Stays card wording               | Living here / Lived here (to the last day here) / Moved out lines; Change dates asks for "Last day here"                                                 | Manual check, 11 Dec 2026: "left 2 Dec" read as away 1 to 2 Dec; "Away" kept for a later phase                                                     |
| After a stay change              | The answer carries the member; the page sets their row from it, with no second read of the members                                                       | Manual check, 11 Dec 2026: the members request was not needed                                                                                      |
| A refused save                   | A save that replaces a cached read (rooms, home rules, meal sessions, default meals) is kept under a key of its own; only a success becomes the read     | Manual check, 11 Dec 2026: a refused save emptied the Stays card and crashed Rooms                                                                 |
| Being away while still a member  | Not this phase: a later phase, **Away days** (roadmap); today Plan days → Not eating covers future days                                                  | Manual check, 11 Dec 2026: it needs a table of its own and its own spec                                                                            |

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
  transaction. A stay correction, with its meals, room stays, shares,
  requests and history, is one transaction under a lock on the member's
  row.
- Every query is scoped to the current home, and roles are checked in the
  router.
- Nothing is erased without history: changed dates, a joined-away stay,
  and removed meals are all in `change_log`.
- `api/openapi.json` is exported and the web types regenerated
  (`make api-types`) after any endpoint change.
- Config comes from env vars, with `.env.example` updated and no secrets
  committed (this phase adds none).
- The Alembic migration applies cleanly to a Phase 3 database.
