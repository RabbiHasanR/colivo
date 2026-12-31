# Colivo — Data model

The living schema: what the database holds now and why. Each phase's
`requirements.md → Data model changes` holds only that phase's delta and
links here. Nothing here is decided without the user: `/feature-spec` step 4
(Gate 0) is the discussion, and this file records the result.

Status marks: _(Phase N, planned)_ when agreed in a spec, _(Phase N, built)_
once the phase's migrations are merged.

## Domain sketch _(agreed 19 Nov 2026)_

The main entities and how they relate, for **all** phases, from
`colivo-design/requirements.md`: no columns yet. The goal is that early
tables don't block later money flows. Columns are agreed at each phase's
Gate 0; entity names here are the working names until then, and the ledger's
detail tables (`entry_grocery`, `entry_bill_payment`, `entry_payment`) are
placeholders.

**The spine.** Six tables carry everything else: `person` (a login),
`home` (the tenant), `membership` (a person living in one home), `month`
(the billing cycle, open or closed), `fund` (a pot of shared cash) and
`entry` (one movement of money). Every other table hangs off `home`,
`membership` or `month`.

| Area                | Entities                                                                                                                          |
| ------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| People and access   | `person`, `membership`, `membership_period`, `fund_keeper`, `id_document`; log-in codes, lockouts and sessions in Redis (FR-94)   |
| Home setup          | `room`, `room_assignment`, `expense_share`, `home_rules_version`, `home_rent_basis`, `contact`, `contact_method`, `bill_category` |
| Month               | `month`                                                                                                                           |
| Meals               | `meal_session`, `meal_session_weight`, `meal_session_day`, `meal_entry`, `meal_default`, `meal_change_request`                    |
| Rent and charges    | `room_rent`, `rent_override`, `rent_revision`, `charge_override`, `bill_estimate`, `bill`                                         |
| Money ledger        | `fund`, `entry` and its detail tables, `landlord_deposit`                                                                         |
| Leaving and deposit | `leave_notice`, `settlement`; deposits are entry kinds, not a table                                                               |
| Inbox and messages  | `notification`, `conversation`, `conversation_member`, `message`                                                                  |
| Audit and files     | `change_log`, `attachment`                                                                                                        |

```mermaid
erDiagram
  person ||--o{ membership : "joins a home as"
  home ||--o{ membership : has
  home ||--o{ month : "runs month by month"
  home ||--o{ fund : keeps
  membership ||--o{ membership_period : "lives here during"
  membership ||--o{ fund_keeper : "keeps funds via"
  fund ||--o{ fund_keeper : "kept by"
  membership ||--o{ id_document : has

  home ||--o{ room : has
  room ||--o{ room_assignment : ""
  membership ||--o{ room_assignment : "lives in"
  home ||--o{ home_rules_version : "effective-dated"
  home ||--o{ contact : "deals with"
  contact ||--o{ contact_method : "phones and emails"
  home ||--o{ bill_category : defines
  contact |o--o{ bill_category : "is paid to"

  home ||--o{ meal_session : has
  meal_session ||--o{ meal_session_day : "one per date"
  meal_session ||--o{ meal_entry : ""
  membership ||--o{ meal_entry : "own + guests"
  month ||--o{ meal_entry : ""
  meal_session ||--o{ meal_default : "the home's or a member's"
  membership ||--o{ meal_change_request : "asks after the lock"

  room ||--o{ room_rent : "effective-dated"
  membership ||--o{ rent_override : "effective-dated"
  home ||--o{ rent_revision : ""
  rent_revision ||--o{ room_rent : writes
  rent_revision ||--o{ rent_override : writes
  membership ||--o{ charge_override : "fixed deal"
  bill_category ||--o{ charge_override : ""
  bill_category ||--o{ bill_estimate : "one month"
  bill_category ||--o{ bill : ""
  month ||--o{ bill : ""

  month ||--o{ entry : contains
  fund |o--o{ entry : "cash from or to"
  membership ||--o{ entry : "member, holder"
  entry |o--o{ entry : "return, correction, cancel"
  bill |o--o{ entry : "paid by"
  entry ||--o| entry_grocery : detail
  entry ||--o| entry_bill_payment : detail
  entry ||--o| entry_payment : detail
  home ||--o{ landlord_deposit : ""

  membership ||--o{ leave_notice : gives
  membership ||--o| settlement : "final settlement"
  settlement |o--o{ entry : writes

  membership ||--o{ notification : receives
  home ||--o{ conversation : "group and one-to-one"
  conversation ||--o{ conversation_member : ""
  membership ||--o{ conversation_member : ""
  conversation ||--o{ message : ""
  membership ||--o{ message : sends

  home ||--o{ change_log : ""
  membership |o--o{ change_log : "changed by"
  home ||--o{ attachment : ""
  membership |o--o| attachment : "profile photo"
  entry |o--o{ attachment : "receipt, proof"
  contact |o--o{ attachment : documents
  message |o--o{ attachment : photos
```

The choices behind the sketch are under [Decisions](#decisions): the
[ledger shape](#ledger-shape-one-header-table-agreed-19-nov-2026),
[person and membership](#person-and-membership-agreed-19-nov-2026),
[roles](#roles-agreed-19-nov-2026) and [the inbox](#inbox-worked-out-from-entries-agreed-19-nov-2026),
next to the earlier ledger, funds, meals and contacts decisions.

_Changed on 31 Dec 2026 (Phase 6):_ `month` is `closed_month`, `rent_override` is
part of `charge_override`, and `statement_line`, `carried_cash` and `adjustment`
are new.

## Conventions

Project-wide rules that already apply are in
[tech-stack.md → Project conventions](tech-stack.md#project-conventions):
money is `numeric(12,2)` as `Decimal`, timestamps are timezone-aware, every
query is scoped to the current home, nothing is erased, and every money
change is one transaction.

Database-specific rules:

- Names are `snake_case` and **singular** (`home`, `meal_entry`). Foreign
  keys are `<table>_id`, except **actor columns**, which say who did
  something and point to `membership`: `<verb>_by` with no `_id`
  (`created_by`, `changed_by`, `confirmed_by`). See
  [Who made a record](#who-made-a-record-agreed-21-nov-2026). The login table is `person`, because `user` is a
  reserved word in PostgreSQL. SQLModel's default name is the class name
  lowercased (`MealEntry` → `mealentry`), so a shared base model sets
  `__tablename__` to the class name in snake_case. See
  [Table names](#table-names-singular-agreed-19-nov-2026).
- Every primary key is `id uuid`, a **UUIDv7** made by the backend. See
  [Primary keys](#primary-keys-uuidv7-agreed-19-nov-2026).
- Fixed value sets are `text` with a `CHECK`, from one Python `StrEnum`. See
  [Fixed value sets](#fixed-value-sets-text-and-check-agreed-19-nov-2026).
- Every home-owned table has `home_id NOT NULL` referencing `home`, and an
  index that starts with `home_id`.
- Every table has `created_at` and `updated_at` (`timestamptz`, set by the
  database), except append-only tables (`change_log`), which have only
  `created_at`.
- No `updated_by` column anywhere; `created_by` only where the record needs
  it ([Who made a record](#who-made-a-record-agreed-21-nov-2026)).
- No hard deletes of user data. Money entries follow the ledger rules in
  [Decisions](#decisions); other records follow
  [History of non-money records](#history-of-non-money-records-agreed-19-nov-2026).
- A rule a user could notice (unique, check, foreign key) is enforced in the
  database **and** listed as a behaviour in the phase's `validation.md`.
- One Alembic migration per `plan.md` group, edited on the phase branch until
  the group is done; a migration merged to `main` is never edited.

## Decisions

### Money storage: a ledger _(agreed 17 Nov 2026)_

Every money event is an **entry**, and every balance is computed from
entries: member credit and due, home fund cash, grocery fund cash and money
with shoppers. No balance column is the source of truth. A cached total may
be added later for speed (NFR-05), but it is always rebuilt from entries.

Rules (from `colivo-design/requirements.md` FR-17, FR-27, FR-90, FR-96,
FR-102, FR-103, NFR-07):

- **A confirmed entry is never updated or deleted.** A change is a new entry
  linked to the original: a return (FR-102), a correction (FR-103), a delete
  that cancels it in full (FR-96) or a closed-month correction (FR-90). The
  link column's name is settled at Gate 0. _(Settled at Phase 5's Gate 0,
  22 Dec 2026: `original_id`, the chain's first entry; a correction is a
  new version and the one it replaces becomes `replaced`. See
  [Bills, payments, returns and corrections](#bills-payments-returns-and-corrections-agreed-22-dec-2026).)_
- **Every entry has a status:** waiting, confirmed, rejected or withdrawn.
  Only confirmed entries count (FR-75, FR-91). A refund is confirmed by the
  member who received it (FR-17).
- **Effective amount** = the original plus its confirmed linked entries.
  Totals sum effective amounts, so the original's numbers stay as they were
  entered.
- **Months:** a linked entry counts in its original's month. If that month
  is closed, its statement shows the corrected figures and each member's
  difference is posted to the open month (FR-90).
- **Split funding:** an entry stores its shared part and its pocket part
  separately (FR-98), so a return can lower the pocket part first (FR-102).
- **A return can't exceed what is left of the original.** This compares
  rows, which a `CHECK` constraint can't do, so the service checks it inside
  the transaction after locking the original row (`SELECT … FOR UPDATE`);
  two returns sent at the same time can't both pass.

Why a ledger instead of stored balances:

- **Proof:** the app exists so "who paid what" is never argued about. With
  stored balances, an edit overwrites the old number; with a ledger, every
  step is a row anyone can trace (FR-22).
- **Closed months stay closed:** a correction is a new row, so a closed
  month's entries never change (FR-89, FR-90).
- **One way to check the maths:** recomputing every balance from entries is
  the October 2026 replay test (NFR-02); stored balances would need a second
  check that they still match their entries.

Entry kinds expected so far (columns at each phase's Gate 0): grocery
purchase, grocery fund top-up, bill, payment, refund, money given, money
handed back, handover, return, correction, and adjustment (closed-month
correction, estimate adjustment).

### Funds and holders _(agreed 17 Nov 2026)_

From `colivo-design/requirements.md` FR-62–FR-67, FR-104, FR-105, BR-23.

- **A fund is a row, not a hard-coded name.** A `fund` table per home
  starts with two rows, grocery fund and home fund. Custom funds (Release
  plan) then need no schema change, which keeps early tables from blocking
  later money flows.
- **A fund has a kind** _(added 19 Nov 2026)_: `grocery`, `home` or
  `custom`. Rules hang on the kind, not the name: grocery-fund spending feeds
  the cost per meal (BR-2), the home fund has reserved deposit cash (FR-32),
  and a custom fund has neither. _Changed on 30 Dec 2026 (Phase 5, group 21):_
  the owner and managers make custom funds, with a `name`; they are closed with
  `closed_at`, never deleted. Money put in is credited as the home fund's is,
  so cash can move between the funds; this replaces "kept off the monthly
  bill". Choosing who pays in and collecting a set amount come after the MVP
  and will need a fund-member link and a collection record then.
- **Every money entry that moves fund cash names its fund and its holder**
  (the person who received or paid the cash). A handover names two holders.
  Cash per holder (BR-23) and each fund's balance are sums over these
  entries; nothing is stored as a balance.
- **Money with shoppers is a holder balance** limited to one purpose (given
  for groceries or for a bill), so it is computed the same way as any
  holder's cash. _Changed on 30 Dec 2026 (Phase 5, group 23):_ it is counted per
  fund and per person, and pays for any expense; what it was given for is a note.
- **Who may hold a fund** comes from roles: the owner and managers hold any
  fund; fund keepers hold the funds they are chosen for. "Fund keeper of
  fund X" is a link between a membership and a fund, so one person can keep
  both funds and a fund can have several keepers.
- **The spending cap is per holder.** A holder's cash can't go below 0, and
  for the home fund free-to-spend (FR-32) can't either. Like the return cap,
  this compares rows, so the service checks it inside the transaction after
  locking the holder's fund rows; two spends at the same moment can't both
  pass.
- **A waiting handover or payment counts for nobody new:** until the
  receiver confirms, the money stays with the giver (and is locked) or, for
  a payment in, is in nobody's cash.

Why per holder instead of one total per fund: with two people holding the
same fund, one total lets a holder give out cash someone else has, and the
month-close cash count has no single person to check it against (G4).

### Meals: sessions, guests and confirmation _(agreed 19 Nov 2026)_

From `colivo-design/requirements.md` FR-08–FR-11, FR-106–FR-108, BR-2,
BR-24.

- **A meal session is a row, not a column.** Each home has its own
  sessions (breakfast, lunch, dinner) with an on/off flag, an order and a
  `weight` (`numeric`, default 1; breakfast can be 0.5). A home that adds
  or drops breakfast changes rows, not the schema, the same reasoning as
  funds.
- **A meal entry is one row per member, date and session** with two
  counts: `own` (0, 0.5 or 1) and `guests` (0 or more, steps of 0.5). Kept
  separate so a guest meal is visible later instead of hidden inside "2.0".
  Unique on (member, date, session).
- **A meal session day is one row per home, date and session.** It holds
  the home-guest count and the confirmation (`confirmed_by`,
  `confirmed_at`, empty until confirmed). One table for both, because both
  belong to the session of a day, not to a member.
- **Only confirmed sessions count.** Billable meals = Σ over confirmed
  sessions of (own + guests) × weight; home guests are never billable, so
  the books still balance (BR-1). Cook for = own + guests + home guests,
  without weights. Both are computed, not stored.
- **The lock is a rule, not a column.** A member can write a meal entry
  only while its session day is unconfirmed and its date is today or later
  (home time zone); the service checks it. Owner and manager edits after
  that go to the change log (FR-27).
- **Weights in closed months don't change:** a weight change applies to
  the open month, so a closed month's statement keeps the weights it was
  closed with (the weight used is recorded with the month at close, decided
  at the meals phase's Gate 0).

_Settled at Phase 3's Gate 0 (6 Dec 2026):_

- **Weights are rows from a month** (`meal_session_weight`), the same shape
  as `home_rent`: a month uses the latest row that has started. A change
  writes this month's row (or updates it), so it covers the whole month and
  earlier months keep theirs; month close (Phase 6) records nothing more.
  Rejected: a `weight` column copied at close (until then a change would
  rewrite earlier months) and a weight on each confirmed day (FR-106 applies
  a change to the whole month).
- **A session is a fixed `kind`** (breakfast, lunch, dinner), once per home,
  ordered by kind; on or off is `is_on`, from today, with its history in
  `change_log`. Rejected: a free name and a `position` column (the design
  has neither).
- **Every change to a meal entry is in `change_log`**, the member's own
  included. Rejected: only owner and manager changes after the lock.
- **No `month` table yet:** a meal's month is its `served_on`. `month`
  comes with month close (Phase 6).
- **No entry means 0 meals;** setting both counts to 0 keeps the row. A
  `meal_session_day` row is made only when home guests are set or the
  session is confirmed.

_Changed at Phase 3's second Gate 0 (7 Dec 2026), for groups 6–11:_

- **Sessions are the home's own** (group 11): `kind` gives way to a `name`
  and a `sort_order`, and a session is removed with `removed_at`, its past
  meals kept. Breakfast, Lunch and Dinner become the starting set. Replaces
  "a session is a fixed `kind`".
- **Each session has a closing time** (`closes_at`, in the home's time
  zone; group 6), set by the owner or a manager. New and existing homes
  start with Breakfast 07:00, Lunch 12:00, Dinner 18:00. A member's lock is
  now the session's closing time on its date, or its confirmation,
  whichever comes first (it was midnight). A change applies from now on.
- **Weights are any number above 0 up to 10** (group 6); a new session
  starts at 1. **Own meals** are 0 or more in half steps up to 10, like
  guest meals (group 7). The caps catch typing mistakes.
- **A confirmation can be undone** before the session's closing time on its
  date (group 8): `confirmed_by` and `confirmed_at` are cleared, and the
  change is in `change_log`. Replaces "never undone".
- **After the lock a member asks** (group 9): a `meal_change_request` row,
  one pending per meal, approved or declined by the owner or a manager;
  approving changes the `meal_entry` in the same transaction. A member's
  "✓ I'm eating" is `meal_entry.sure_at`; it doesn't change billable meals.
- **Default meals are rows, read live** (group 10): `meal_default` per
  session, for the home (`membership_id` null) or one member, whose own
  beats the home's; `membership.uses_home_meal_default` turns the home's
  off for them. A default counts only where the member has no entry for
  that date and session (typing 0 is an entry). **Confirming writes the
  defaults as entries** for members with none, so a later default change
  never moves a confirmed day; undoing keeps them. Rejected: defaults with
  start dates read for every past day (harder to read and test), and
  opting out with 0 defaults (a session added later would miss one).

_Changed at Phase 3's third Gate 0 (8 Dec 2026), for groups 12–14:_

- **The answer is the mark plus the count:** `sure_at` with own above 0 is
  eating, with own 0 not eating. Rejected: an `answer` column.
- **Plan days writes one `meal_entry` per date and session**, as setting
  each cell by hand. Rejected: a plan row read live.
- **Undo deletes the entry**, so the default is read live again; meal
  entries are no longer never deleted, and `change_log` keeps them.
- **The starting default is rows of 1** (sign-up, adding a session, a data
  migration for existing homes). Rejected: a rule in code reading "no home
  default" as 1.

_Rules added from use (9–10 Dec 2026, groups 20–23), no schema change:_
the last day meals can be set or planned is the end of this month; a
member writes only today's meals directly (later days through Plan days,
earlier ones by a change request); and a default counts only on today and
earlier days, so a later day counts only what was planned. Replaces "a
member can write while unconfirmed and its date is today or later".

### Contacts and files _(agreed 19 Nov 2026)_

From `colivo-design/requirements.md` FR-109–FR-112.

- **One contact table for everyone the home deals with**, with a `kind`
  (landlord, cook, internet, electricity, gas, caretaker, other): name,
  optional photo, optional account / customer ID, note, `started_on` and
  `ended_on`. One table instead of landlord, cook and provider tables, so
  phones, emails and documents are handled once.
- **Phones and emails are rows in a contact method table** (`type` phone
  or email, `value`, `label`, `is_primary`), not JSON lists, so each value
  is validated and searchable, and a contact can have any number.
- **Never deleted:** a contact who leaves gets `ended_on` and shows in
  Past contacts. At most one active landlord per home.
- **Paid to:** a bill category has an optional payee contact (at most
  one). Each bill payment stores the contact it was paid to, so changing
  the cook never rewrites old payments.
- **One attachment table for every file** (contact documents, the lease,
  and later receipts and proof under FR-74), linked to what it belongs to
  by FK columns and link tables (see
  [Files](#files-s3-and-presigned-urls-agreed-21-nov-2026)). Sensitive files
  are encrypted, as ID documents are (FR-61).
- **Visibility is a service rule:** members get cook and provider names
  and phones only; landlord details, account IDs, notes and documents are
  for the owner and managers (FR-112).

### History of money entries _(agreed 17 Nov 2026)_

Money entries are append-only (above), so their history is the chain of
linked entries plus the change log (FR-27). History for other records is
[below](#history-of-non-money-records-agreed-19-nov-2026).

### Ledger shape: one header table _(agreed 19 Nov 2026)_

Every entry kind shares one `entry` table: amount, shared part and pocket
part, fund, holder (and the receiving holder for a handover), member,
status, month, and the link to the original entry. What only one kind has
(grocery items, the bill paid and whom it was paid to, payment method) is in
a small detail table, one row per entry at most.

Why: every balance (credits BR-6, central cash BR-8, cash per holder BR-23)
is a sum over one table, and returns, corrections and cancels link the same
way for every kind. Rejected: a table per kind (each balance becomes a
`UNION` over about eight tables, and the link logic is repeated in each),
and one wide table (mostly nulls, and per-kind `CHECK` rules get messy).

### Person and membership _(agreed 19 Nov 2026)_

`person` holds only the log-in identity: phone and email. Everything about
life in a home is on `membership`: name, photo, role, status, the stays in
`membership_period`, and the deposit and notice months copied from the home
rules on the join date (FR-29, BR-11). Entries, meals, ID documents and fund
keepers point to `membership`, never to `person`.

Why: a person who leaves one home and joins another keeps one login, while
each home's records stay separate (FR-85, NFR-03). "One active home per
person" is a partial unique index on `person_id` for active (later also
notice-served) memberships. _Phase 1b replaced this rule (built 23 Nov 2026): a person may be active in several homes; see [Current home per request](#current-home-per-request-agreed-22-nov-2026)._

**The name is on `membership`** _(settled at Phase 1 Gate 0, 21 Nov 2026)_:
each home names its own member when adding them, and "unique among a home's
active members, ignoring case" (FR-04) is a partial unique index on
`(home_id, lower(name))`. Rejected: `person.name` (the rule could only be
checked in the service) and a name on both (two names that drift apart). The
profile photo follows the name: `membership.photo_id` (Phase 2).

### Stays: membership periods _(agreed 21 Nov 2026)_

When a member lives in the home and is charged is a list of
`membership_period` rows (`starts_on`, `ends_on`), not columns on
`membership`. Deactivating closes the open period (FR-92); reactivating
opens a new one from the date charges start again. The join date is the
first period's start, and "I live here too" at sign-up (FR-83) means the
owner has a period: an owner who doesn't live there has none and is never
charged. Nothing is stored twice.

`membership.status` is separate: it says who may log in now. Statement
phases ask "who lived here in October" from periods.

Rejected: `joined_on` / `deactivated_on` / `reactivated_on` columns (a
second deactivation overwrites the first, so an old statement can't be
rebuilt) and status plus `change_log` (as-of queries would parse `jsonb`).
Overlapping periods are prevented by the service under a row lock, with one
open period per membership as a unique index; an exclusion constraint
(`btree_gist`) was left out as more than the rule needs.

### Stay corrections _(agreed 10 Dec 2026)_

From the Phase 3b spec, Gate 0 (FR-80, FR-92). A stay entered by mistake
(deactivated on 2 Dec, reactivated from 3 Dec, leaving 2 Dec outside) is
corrected by the owner or a manager; no column changes.

- **Dates are changed in place:** a stay's `starts_on`, and an ended
  stay's `ends_on`, with the old values in `change_log`
  (`entity = membership_period`). Stays stay apart under a lock on the
  member's row (one may end on the day the next starts); `ends_on` is
  never after today. The first stay's start is the join date: one rule
  for both places it is set.
- **Undo a leaving joins two stays into one row:** the earlier takes the
  later's `ends_on` (null if open) and the later row is deleted, the whole
  row kept in `change_log` (`action = delete`). On the last stay it
  reopens it (`ends_on` → null) and the member is active again, with the
  room stay and shares that ended that day reopened. Rejected: keeping
  both rows touching (one stay as two rows, and a leaving that never
  happened still in the records) and a `cancelled_at` column (every stay
  query must filter it; one missed filter is a silent billing bug).
- **Meals follow the stay:** on days a correction adds, an entry is
  written for every day before today and session that is on (today and
  later count defaults as usual), with the own and guest
  meals entered (0 when none), so no default counts there (changed with
  the user, 11 Dec 2026; was: defaults on confirmed sessions only); on
  days it removes, their `meal_entry` rows are deleted and
  pending `meal_change_request` rows declined, all in the same transaction
  and in `change_log`. Rejected: writing nothing on added days (the member
  is silently not billed) and refusing while meals exist on removed days
  (a wrong join date means clearing every cell by hand).
- **Deactivate from a past day** removes the member's `meal_entry` rows and
  declines their pending `meal_change_request` rows from that day on, as a
  shorter stay does (added 11 Dec 2026, after the manual check).
- **Room stays and shares:** moving `ends_on` moves the `room_assignment`
  and `expense_share` rows that ended on the old date, as `leave_home`
  ended them together.
- **The exception to "never a delete":** a joined-away stay, as a
  member's undone meal entry (Phase 3), is deleted with its row in
  `change_log`.

### Away days _(agreed 11 Dec 2026)_

From the Phase 3c spec, Gate 0 (FR-08, FR-09). A member who still lives in
the home is out for some days: not a leaving (stays, log-in, rent and
shares don't change), only their meals.

- **One table, `absence`:** a member's away days from `first_day` to
  `last_day`, **both counted** (the screen's "12–15 Dec"; unlike
  `membership_period.ends_on`, the day they left), at most 92 days, inside
  one of their stays, never overlapping their other away days or request
  (checked in the service under the member's row lock, as stays; no
  `btree_gist`). Stays aren't trimmed when shortened: days outside a stay
  are never read.
- **Meals are written as entries** (1A): adding away days writes own 0 with
  the Not eating mark (`sure_at`) on every day and session that is on,
  guest meals kept, as Plan days → Not eating does; on past days the owner
  or a manager changes confirmed sessions too. Days taken out go back to
  the usual meals: Undo (`put_back`) on unconfirmed days, the member's
  default written on confirmed ones. **One guard:** a default never counts
  on an approved away day (in `meals_between`, which confirming also
  reads), so a session added or turned on meanwhile counts nothing for
  them. Rejected: reading the away days live in every meal query (billable
  meals, the grid, Cook for); one missed filter is a silent billing bug.
- **Requests are rows with `status = pending`** (2A): a member's away days
  that start before today wait for the owner or a manager; approving sets
  `approved` and writes the meals in the same transaction. Rejected: an
  `absence_request` table copied on approval (two tables for one thing).
- **Cancelling sets `status = cancelled`** (3A), the row kept. Rejected:
  deleting it with its history (breaks "never a delete" for no gain; every
  reader already filters `status = 'approved'`).

### Groceries and funds _(agreed 14 Dec 2026)_

From the Phase 4 spec, Gate 0 (FR-13–FR-15, FR-65–FR-70, FR-74, FR-75,
FR-91, FR-98, FR-104, FR-105, BR-2, BR-6, BR-23). The first ledger rows;
the earlier [ledger](#money-storage-a-ledger-agreed-17-nov-2026),
[funds](#funds-and-holders-agreed-17-nov-2026) and
[ledger shape](#ledger-shape-one-header-table-agreed-19-nov-2026)
decisions apply.

- **One `entry` table, built up over groups 2 → 6:** `grocery`, `fund_in`,
  `give`, `handover`. Each row names its `member_id` (the buyer, the payer
  in, the shopper given money, the giver of a handover) and, where cash
  moves between two people, its `holder_id` (who received money put in,
  who gave grocery money, who receives a handover). Both point to
  `membership`; they are role names, not actor columns, because a rule reads
  them.
- **Its `id` is sent by the client** (NFR-08): a retried save reuses it and
  is answered with the saved entry.
- **Shared and pocket parts:** `amount` is the whole (the cost per meal
  uses it, FR-98); `pocket_part` is the payer's own money, credited to them
  (BR-6); the shared part is `amount − pocket_part`. `shared_from` says
  which cash of the person spending it came from: `held` (the fund cash
  they hold) or `given` (money given to them from that fund); null when it
  is all pocket.
- **What each kind does to cash** (all summed from entries, nothing
  stored):

  | Kind       | Cash goes down (waiting or confirmed: locked at once)  | Cash goes up (confirmed only)                   | Confirmed by                                                                           |
  | ---------- | ------------------------------------------------------ | ----------------------------------------------- | -------------------------------------------------------------------------------------- |
  | `grocery`  | the buyer's `held` or `given` cash, by the shared part | —                                               | the owner or a manager; saved confirmed when they enter it                             |
  | `fund_in`  | —                                                      | `holder_id`'s held cash in `fund_id`            | the holder who received it; saved confirmed when they enter it                         |
  | `give`     | `holder_id`'s held cash                                | `member_id`'s given cash (at once)              | nobody: saved confirmed                                                                |
  | `handover` | `member_id`'s held cash, or given cash for a hand-back | `holder_id`'s held cash, in `to_fund_id` if set | the receiver; "Not received" is `rejected`; to yourself between funds: saved confirmed |

- **Cash per holder** (BR-23) is per fund, per person and per pocket
  (`held`, `given`). A fund's total is everyone's held plus given cash.
  From the home fund, free to spend (FR-32) is the held cash until
  deposits (Phase 7).
- **Grocery items are `entry.note`** (1a): a detail table would hold one
  column. The domain sketch's `entry_grocery` is not built; Phase 5's bill
  payments get the first real detail table _(changed at Phase 5's Gate 0: no detail tables, the columns are on `entry`)_. Rejected: `entry_grocery` now.
- **The receipt is `entry.receipt_id`** (2a), one file per entry, unique,
  as [Files](#files-s3-and-presigned-urls-agreed-21-nov-2026) links one
  file. Rejected: an `entry_attachment` link table (no entry has several
  files yet).
- **The cap is checked under a lock on the spender's `membership` row**
  (3a, `SELECT … FOR UPDATE`), then their cash is summed, as away days lock
  the member's row. Rejected: a cached `holder_cash` row (a second copy
  that can drift).
- **No month column yet** (4a): `occurred_on` decides the month an entry
  counts in, as meals have no month either; Phase 6 adds `month`.
  Rejected: `month_start` now (nothing reads it).
- **Funds:** one `grocery` and one `home` row per home, made at sign-up;
  the migration adds both to existing homes. No `name` column: the words
  come from `kind`. Keepers are `fund_keeper` links ended, never deleted.
- **Entries are never updated** except their decision (`status`,
  `decided_by`, `decided_at`, `reject_reason`, `reject_note`), each in
  `change_log` (`entity = entry`). No edit, correction or delete until
  Phases 5 and 8. _Changed on 16 Dec 2026: see below._

### Entry items, editing and deleting _(agreed 16 Dec 2026)_

From the manual check of Phase 4 group 2, before the merge (groups 8–9;
FR-96, FR-103). The [ledger](#money-storage-a-ledger-agreed-17-nov-2026)
rule stands for **confirmed** entries: they are never updated, and their
corrections are Phase 5's linked entries.

- **`entry_item`:** groceries can be priced items (`entry_id`,
  `position`, `name`, `price`), 1–50 per entry, every one priced. With
  items, `entry.amount` is their sum, set by the backend, and `entry.note`
  is empty; the single-amount form keeps its items in `note`. One of the
  two is checked by the service (a CHECK can't see another table).
  Replaces 1a for priced items. Rejected: a JSON column (the database
  can't check a price or a name).
- **Editing a waiting entry** updates its row in place and replaces its
  `entry_item` rows; the old values, items included, are in `change_log`
  (`action = update`). Waiting entries count nowhere but in the spender's
  locked cash, which the edit checks again under the same row lock.
  Rejected: a new linked entry for each edit of a waiting entry (nothing
  confirmed is overwritten, so there is nothing to keep apart).
- **Deleting is soft (FR-96):** `status` gains `deleted`, with
  `delete_reason` (`entered_twice`, `wrong_amount`, `wrong_date`, `other`)
  and `delete_note`; who and when are `decided_by` and `decided_at`, the
  earlier decision staying in `change_log`. Only `waiting` and `confirmed`
  rows count anywhere, so a deleted entry leaves every total and gives any
  fund cash back to its spender. Groceries only for now: deleting money put
  in, given or handed over could leave someone's cash below ৳0. Rejected: a
  hard delete (the proof of who paid what, and the receipt's link, would
  go), and a cancelling linked entry (a status does the same while totals
  read only confirmed rows; Phase 5 may revisit with corrections).

### Money given and others' money, confirmed _(agreed 21 Dec 2026)_

From the user's check of the funds, before Phase 4's merge (group 15).
Replaces "nobody: saved confirmed" for `give` in the table under
[Groceries and funds](#groceries-and-funds-agreed-14-dec-2026).

- **A `give` waits for its shopper** (`member_id`). While it waits, its
  amount is locked in `holder_id`'s held cash, like a handover; it is the
  shopper's given cash once confirmed. No schema change; earlier rows stay
  `confirmed`.
- **Money put in that someone else recorded** (`created_by` is neither
  `member_id` nor `holder_id`, and those two differ) is confirmed by the
  member, then the holder. `entry.member_confirmed_at` holds the first
  confirmation; who gave it is always `member_id`, so there is no second
  actor column. `status` stays `waiting` until the holder confirms, so every
  rule on waiting entries stays as it is.
- **Whose turn it is** is worked out from these columns, never stored.
- Rejected: a status `waiting_member` (every query and index on `waiting`
  would change); a table of confirmations per entry (two steps, for one kind
  of entry only).

### Bills, payments, returns and corrections _(agreed 22 Dec 2026)_

From the Phase 5 spec, Gate 0 (FR-12, FR-16–FR-18, FR-71–FR-75, FR-91,
FR-98, FR-102, FR-103, FR-111, BR-6, BR-9, BR-23). The
[ledger](#money-storage-a-ledger-agreed-17-nov-2026) and
[groceries and funds](#groceries-and-funds-agreed-14-dec-2026) rules apply.

- **Corrections are versions** (1A). A correction of a confirmed entry is a
  new entry of the same kind with every new value and `original_id` set to
  the chain's first entry. Confirming it (or saving the owner's or a
  manager's correction) marks the version it replaces `replaced`, in the
  same transaction. Every total already reads only `confirmed` and
  `waiting` rows, so a replaced version counts nowhere; a **waiting
  correction** counts nowhere either (the old values count until it is
  confirmed, FR-103), so cash locks skip waiting rows that have an
  `original_id`. A partial unique index keeps one counting version per
  chain, another one waiting correction. A member's correction keeps who it
  is for, the fund, the holder and the shared part; a version keeps its
  kind. Rejected: applying a correction in place with its old values in
  `change_log` (overturns "a confirmed entry is never overwritten") and
  delta entries (the 17 Nov wording; can't express a changed date, items or
  purpose).
- **Bills owed are `bill` rows; bills paid on the spot are entries** (2A).
  A `bill` row is a bill the home owes before it is paid (the cook's salary,
  a service charge). A bill paid on the spot (bulbs, an internet top-up) is
  an `entry` of kind `bill` with no `bill` row, like groceries; a payment of
  an owed bill is a `bill` entry with `bill_id`. Landlord rent (from
  `home_rent`) and default estimates are worked out on Bills to pay until a
  bill of that kind is entered or paid that month. A bill is edited in place
  (logged), never below what is paid or waiting on it, and removed
  (`removed_at`) only with nothing paid or waiting. Rejected: a `bill` row
  for every bill entry (a member's waiting payment would need its bill to
  wait with it and go on a reject).
- **Payments in are `fund_in`** (3A) with `paid_for` (`rent`, `prepaid`,
  `postpaid`, `general`) for the home fund, null for the grocery fund, plus
  `method` and `transaction_ref`. Rejected: a new kind `payment` (the same
  pay-a-holder flow twice).
- **Kind-specific columns live on `entry`** (4A), each with a CHECK naming
  the kinds that may carry it. Revisits the
  [ledger shape](#ledger-shape-one-header-table-agreed-19-nov-2026)'s
  detail tables: every rule stays in the database and every sum over one
  table. Rejected: `entry_bill_payment` and `entry_return` (a join in every
  list, rules only the service could check).
- **A return mirrors its purchase.** Its `amount` is the money back
  (`returned − taken`, ৳0 allowed); its `pocket_part` is the pocket back
  (the pocket comes back first, FR-102); the shared part back
  (`amount − pocket_part`) returns to the cash it came from (`shared_from`,
  `fund_id` as the original). Totals subtract it. Only on groceries and
  bills paid on the spot; capped at what is left of the chain under a lock
  on the original row.
- **A refund** names the payer in `holder_id` (the owner or a manager) and
  the member in `member_id`; it waits for the member, locked in the payer's
  held home fund cash, as money given does.
- **Bill payments are capped** at what is left of the bill, under a lock
  on the `bill` row. Bills are paid only from the home fund (held or given)
  and the pocket. Money given for a bill names it in `bill_id`. _Changed on
  30 Dec 2026 (group 23):_ any fund pays any expense.
- **A rejected entry is sent again** by editing it in place with a new
  receipt; it returns to `waiting`, the rejection in `change_log`. It never
  counted, so nothing confirmed is overwritten.

_Added on 24 Dec 2026 (Phase 5 groups 10 and 11, built 27 Dec 2026), no schema change:_

- **Priced items** (`entry_item`) are also on bills paid on the spot, such as
  household things, by the rules of groceries; never on a payment of a `bill`.
- **A one-off bill** (a plumber) is of the Household category with its name in
  `note`, as an entry or, not paid yet, a `bill` row. Rejected: a bill with no
  category.
- **Money given from the home fund** _(from any fund since group 23, where
  naming nothing means groceries)_ names a `bill_id` or says what it is for
  in `note`. With a `note` there is no `bill` row, so the member's payment is
  a bill paid on the spot at its real price. Rejected: a `bill` row with a
  guessed amount, which would cap that payment.
- **A payment in with its own words** is `paid_for = general` with a `note`.

_Agreed with the user on 28 Dec 2026 (Phase 5 group 16, built):_

- **Any expense may name whom it was paid to:** `entry.paid_to_contact_id` is
  allowed on groceries as well as bills.
- **A bill not paid yet keeps whom it is owed to** in `bill.paid_to_contact_id`,
  copied from its category when it is added; null is no one. A later change of
  the category's contact leaves it as it is.
- **Someone new is a `contact` row** (kind `other`), written in the same
  transaction as the expense. Rejected: the payee as plain text.

_Agreed with the user on 31 Dec 2026 (Phase 5 group 25, built):_

- **An expense paid by several people or sources is one entry for each part,**
  joined by `entry.split_id`, the first part's id on every part, the first
  included. Each part has one payer and one source, so every sum over `entry` holds.
  One person's pocket with one fund stays one entry.
- **The parts share the date, note, receipt, Paid to and bill,** and are confirmed,
  rejected, withdrawn and deleted together. The service checks this, and that they add
  up to the total sent, in one transaction. A correction or a return is of one part; a
  correction keeps its `split_id`.
- **Priced items are the whole expense's,** on the first part, and add up to its total:
  the one case where they aren't their entry's amount. A later correction of a part
  leaves them as typed.
- Rejected: a table `expense_split` (a join in every read, the receipt in two places);
  a table of payers inside an entry (rewrites every money rule and moves every entry).

### Statement, month close and charges _(agreed 31 Dec 2026)_

From the Phase 6 spec, Gate 0 (FR-06, FR-20 to FR-26, FR-48 to FR-55, FR-78,
FR-89, FR-90, FR-99 to FR-101, BR-1 to BR-10, BR-19 to BR-23). An open month is
always worked out from entries; closing one writes the result down once.

- **A closed month is a `closed_month` row; no row means open.** It replaces the
  sketch's `month`, and nothing else gets a month column: `occurred_on`,
  `served_on` and `bill.month` still decide the month.
- **Closing stores each member's full line** in `statement_line` (1A), so a
  later change to a room, a bill type's group or the code can't rewrite it. Its
  figures are corrected in place, with the old ones in `change_log`; `carried`,
  what moved into the next month, never changes. Rejected: storing only the
  carried balance and working old statements out again (one could stop matching
  what was carried).
- **Cash isn't carried by a record.** It is summed from every entry, so it
  carries by itself. `carried_cash` is proof of who held what at the close, and
  no calculation reads it.
- **An unpaid bill stays the same `bill` row until it is paid** (2A). It belongs
  to its own month, so it can't be charged twice. Landlord rent and estimates
  nobody entered are worked out for every earlier open month, and become `bill`
  rows with `estimated = true` at the close. Rejected: copying unpaid bills into
  each next month (one bill as several rows that can disagree).
- **Differences after the close are `adjustment` rows** (3A), in the oldest open
  month: they move no cash, can be negative and need no receipt. For each member
  the closed line's `balance` = `carried` + its adjustments. Rejected: a kind of
  `entry` (loosens its CHECKs, and every cash sum must skip it).
- **An entry waiting at the close stays in its own month** (4A). Confirmed later,
  it is a correction of it, so those who ate in October pay for October's food.
  Rejected: moving it into the next month.
- **`charge_override` is what one member pays for one bill type** instead of the
  usual share (5A): a custom deal, their own rent, or rent by the days stayed.
  Rejected: a table for deals and one for rents (the same date rules twice).
- **A rent change is one `rent_revision`** that writes the `home_rent`,
  `room_rent` or `charge_override` rows, so all its parts are shown and removed
  together. It keeps its own gap policy; its gap is its `change`.
- **Ask members waits for Phase 8** (6A): it isn't a value of
  `rent_revision.gap_policy`. Rejected for now: a table of answers and a pending
  state.
- **Starting balances are the closed month before the home's first,** with
  starting cash as entries of kind `opening`, so the first month works as any
  other. Rejected: a table of opening cash (every cash sum would read two).
- **Corrections of a stay or away days can't reach into a closed month,** nor can
  meals, deals or rent (settles two open questions).
- **The close locks the `home` row,** and every write into a month takes a shared
  lock on it before checking the month is open.

### Current home per request _(agreed 22 Nov 2026)_

A person can be active in several homes (Phase 1b, replacing FR-85). The
log-in session stays "who you are"; **each request names its home** in the
`X-Colivo-Home` header, and the server uses the person's active membership
in that home for the role check and every query. Without the header, a
person with one active home gets that home and a person with several is
refused (409 `choose_home`); a home they aren't active in is 403
`not_in_home`, whether or not it exists. The web keeps the home per browser
tab.

Why: each tab is independent, so a form in a tab showing one home can never
save into another home after a switch in a second tab; no server state; the
mobile app sends the same header. Rejected: the current membership in the
Redis session (one home for every tab sharing the cookie, so a write can
land in the wrong home) and `/homes/{home_id}/…` API paths (rewrites every
Phase 1 endpoint for the same guarantee).

"One active home per person" goes: its unique index becomes a plain partial
index serving "this person's active homes". `(home_id, person_id)` UNIQUE
still allows one membership per person per home.

### Sessions in Redis _(agreed 21 Nov 2026)_

A log-in session is a random token in an httpOnly cookie; Redis keeps only
its SHA-256 hash and the `person_id`, for 30 days from the last use. Every
request reads the active membership from PostgreSQL, so deactivating a
member logs them out at once. Rejected: a `session` table (one more table
and a clean-up job; losing Redis only logs people out).

_Phase 1c, built:_ each session's key is also kept in the set
`person_sessions:{person_id}` (refreshed with the session), so a change to
the person's log-in can end all their sessions, or all but one. The refresh
writes the session only while it still exists (`SET … XX`), so a request
reading a session as it is ended can't bring it back (B25, from the
security review). See
[Log-in contacts](#log-in-contacts-agreed-23-nov-2026).

### Log-in contacts _(agreed 23 Nov 2026)_

From the Phase 1c spec, Gate 0 (FR-84, FR-86, FR-94).

- **A person has a phone, an email, or both,** and logs in with either. No
  column change: `person.phone` and `person.email` already exist, and the
  existing `CHECK phone IS NOT NULL OR email IS NOT NULL` is the "last way
  to log in can't be removed" rule. Sign-up and adding a member still take
  one; the other is added later.
- **Every added or changed phone or email is proven with a code sent to
  it,** for the owner or manager and for the person themselves. A new phone
  replaces the old phone, a new email the old email. Removing one needs no
  code. "Someone else has it" (the unique rules) is answered only after the
  right code, so nobody can probe which numbers have an account.
- **Only the person may change the log-in of someone also in another home**
  (any membership there, active or past); this home's owner or manager is
  refused. Otherwise one home's owner could set a member's phone to their
  own and log in as them in every other home. Served by
  `ix_membership_person_id`.
- **Change codes are Redis keys of their own:** `otp:change:{person_id}:{contact}`
  with its wrong count and lock, bound to whose log-in changes and to what,
  so a change code can't log in and a log-in code can't confirm a change.
  The send limit `otp:sent:{contact}` is shared with log-in codes.
- **A change or removal ends the person's other sessions** through
  `person_sessions:{person_id}`; adding one ends none.
- **History:** one `change_log` row per home the person is in
  (`entity = membership`, under their membership there), with
  `old_values` / `new_values` like `{"email": null}` → `{"email": "…"}`. A
  self-change by someone in two homes is proof in both; the entity CHECK
  needs no new value.

Rejected: a new `person` entity in `change_log` (only one home would see the
change), a pending change confirmed at the member's next log-in (a pending
column, and the old value works meanwhile), the old contact confirming the
change (doesn't help someone who lost their number), and keeping sessions
after a change (a lost phone stays logged in).

### Home setup _(agreed 23 Nov 2026)_

From the Phase 2 spec, Gate 0 (FR-02–FR-05, FR-28, FR-51, FR-55, FR-58–FR-61,
FR-100, FR-109–FR-112, BR-3, BR-11).

- **Rent is rows from a month**, not a column: `room_rent` per room and
  `home_rent` for the landlord's rent, each `(starts_on, amount)` with
  `starts_on` on the 1st. October's statement uses October's rent (FR-51),
  and Phase 6's rent revisions only add a link column. Until a month is
  closed (Phase 6), editing a rent corrects the current row in place, with
  the old value in `change_log`.
- **Each pays = room rent ÷ the people in the room now** (BR-3, US-A1, the
  "occupant count" edge case), or, when the rules say Everyone equally,
  the landlord's rent ÷ the members with a room now and those included
  without one (`expense_share`, below; agreed 3 Dec 2026, until then everyone
  with an open `membership_period`; which way, from `home_rent_basis`, below). `room.beds` is only a cap; an empty room's
  rent shows as a shortfall against `home_rent`.
- **Who lives where is `room_assignment`**, the same shape as
  `membership_period`: one open stay per member; deactivating ends it on
  the same date. Since group 16 (3 Dec 2026) a stay starts and ends on a
  month's 1st, this month's or the next's: the next month's is a plan. A
  stay is in force on a day when it has started and hasn't ended by it; one
  replaced before it started ends on the day it starts, so it never is.
- **A member with no room shares nothing** (agreed 3 Dec 2026), unless
  `expense_share` has a row for the bill: the owner includes them in the
  Landlord rent now, in other bills from Phase 6. It ends when they get a
  room or leave.
- **The landlord's rent changes from a month** (agreed 2 Dec 2026): Change
  rent adds a `home_rent` row with its reason, after the month the current
  row began and up to 12 months ahead; changing it again for the same coming
  month updates that row, and one that hasn't started can be removed (its row
  is deleted; the old values are in `change_log`). A month uses the latest row that has started, or
  the home's first row before it starts. The rent history is these rows; each
  difference is worked out from the row before, not stored.
- **How rent is shared is rows from a month** (`home_rent_basis`, agreed
  2 Dec 2026), the same shape as `home_rent`: a month uses the latest row
  that has started, or By room with none. "From this month" writes this
  month's row and deletes one still to come; "From next month" writes next
  month's. The old values are in `change_log`, with the rules save that
  changed them. Phase 6 refuses a row for a closed month.
- **Home rules are versions from a date** (`home_rules_version`). There is
  no row until the owner first saves them; two saves on one day update the
  same version. BR-11's snapshot is not stored: Phase 7 reads the version in
  force on each join date, and adds a column only for re-applying rules.
- **Who edits what:** the owner alone changes `home` details, `home_rent`,
  the landlord and the rules; the owner or a manager rooms, assignments,
  contacts and bill categories.
- **Every home has two bill categories from the start**, Household
  (`other`) and Landlord rent (`rent`), which can't be archived. A bill's
  split comes from its class (rent by room, the rest equally), so it isn't
  stored.
- **Files** follow [Files](#files-s3-and-presigned-urls-agreed-21-nov-2026):
  `attachment.purpose` decides the allowed types and size, who may upload
  and see it, and encryption. Single files are FK columns
  (`membership.photo_id`, `contact.photo_id`,
  `id_document.front_id` / `back_id`); several are link tables
  (`contact_document`, `home_photo`, `room_photo`) with `removed_at`, so
  removing one keeps the row. A room had one `photo_id` until group 15
  (3 Dec 2026).

Rejected: a `room.rent` column (a data migration later and a late start to
the history), the landlord's rent on `home_rules_version` (a rent change
would make a rules version), dividing by beds (contradicts BR-3), a new
rent row from next month on every edit (a setup typo would apply to this
month), default rules at sign-up (the checklist can't tell they were
chosen), and copying deposit and notice months onto `membership` now
(nothing reads them before Phase 7).

### Who made a record _(agreed 21 Nov 2026)_

- **No `updated_by` anywhere.** `change_log` keeps every change with who,
  when and the old and new values; an `updated_by` column keeps only the
  last editor and would be a second, weaker copy.
- **`created_by` only where the record needs it**, because a rule or a
  screen uses it: `membership` ("Added by Rabbi Hasan", null for the owner),
  `attachment` (who uploaded it), `entry` (FR-75: who entered it decides who
  confirms it). Not on `person` or `home` (the owner's membership is created
  with the home and points back to it).
- **Actor columns are `<verb>_by`**, a foreign key to `membership` with no
  `_id` suffix: `created_by`, `changed_by`, `confirmed_by` (user's choice).
- `change_log.changed_by` points to `membership`, not `person`: every change
  is made inside a home, and history shows the name used there.

Rejected: `created_by` and `updated_by` on every table through the base
model (duplicates `change_log`, a membership key on every table, and no
sensible value on `home` or `person`).

### Files: S3 and presigned URLs _(agreed 21 Nov 2026)_

Every uploaded file (profile photos, ID documents, contact documents, the
lease, home and room photos, receipts, proof, message photos) is an
`attachment` row; the bytes are in a **private S3 bucket** (MinIO locally),
never in PostgreSQL and never sent through the API.

1. The client asks the API for an upload (`purpose`, `content_type`,
   `size_bytes`, `filename`). The API checks the role and the purpose's
   allowed types and size, inserts `attachment` with status `pending`, and
   returns a **presigned POST** for the key `homes/<home_id>/<attachment_id>`.
   A POST policy, unlike a presigned PUT, makes S3 itself enforce
   `content-length-range` and the content type.
2. The client uploads straight to S3.
3. The client tells the API it is done; the API checks the object's size
   and type and sets status `ready`.
4. The record that uses it is saved with the attachment's id; only a
   `ready` attachment of the same home is accepted.
5. To view a file, the API checks access (home scope, FR-61, FR-112) and
   returns a **presigned GET** valid for about 5 minutes. No file has a
   public URL.

Sensitive files (ID documents, contact documents) use SSE-KMS; the rest the
bucket's default encryption. Uploads left `pending` are removed by a
clean-up job after 24 hours.

**Linking** _(settles the open question)_: a record with one file has an
FK column (`membership.photo_id`); a record with several has a small link
table (`contact_document`, `entry_attachment`). Rejected: an `owner_type` +
`owner_id` pair on `attachment` (no foreign key, so a wrong id points at
nothing and nobody notices). Columns are agreed at Phase 2's Gate 0, where
`attachment` is built.

### Roles _(agreed 19 Nov 2026)_

`membership.role` is `owner`, `manager` or `member`. Fund keeper is not a
role value but a `fund_keeper` link between a membership and a fund, with
`started_on` and `ended_on`, so one person can keep both funds and a fund can
have several keepers (FR-65). "Exactly one owner per home" (FR-63) is a
partial unique index on `home_id` where `role = 'owner'`. No roles table:
the roles are fixed, and a person is owner or manager, never both.

### Inbox: worked out from entries _(agreed 19 Nov 2026)_

Items waiting for someone (payments, handovers, returns, corrections and
refunds to confirm) are not stored: they are entries with status `waiting`
whose confirmer is that person (FR-75, FR-76). Only updates and notices
(rent changed, notice given, "the owner corrected your entry") are stored,
in `notification`.

Why: storing waiting items twice lets them disagree, such as a confirmed
entry still showing as "to confirm".

### History of non-money records _(agreed 19 Nov 2026)_

Two needs, solved separately:

- **Values a calculation needs as of a month** (room rent, member rent
  override, home rules, room assignment): **effective-dated rows**, modelled
  as normal tables (`room_rent`, `rent_override`, `home_rules_version`,
  `room_assignment`). October's statement always uses October's values
  (FR-51, FR-28).
- **Proof of who changed what** (FR-27, US-A13): **one `change_log` table**
  (entity, id, who, when, old and new values as `jsonb`, reason), written by
  the service in the same transaction as the change.
- **Removing:** never a delete. Records get `archived_at` (rooms, bill
  categories), `ended_on` (contacts, fund keepers) or a status (members),
  per FR-96 and FR-110.

Rejected: an audit table per entity (about twenty near-identical tables)
and versioned rows on every table (every query needs date filters, even for
a phone number).

### Primary keys: UUIDv7 _(agreed 19 Nov 2026)_

Every table's key is `id uuid` holding a **UUIDv7**, made in Python with the
standard library's `uuid.uuid7()` (Python 3.14; PostgreSQL 16 has no
`uuidv7()`). No extra package: the `uuid-utils` package planned for Python
3.12 is not needed since the backend moved to 3.14 in Phase 0.

- **Safe in URLs:** ids can't be guessed, and they don't reveal how many
  homes or entries exist.
- **Time-ordered:** new rows go at the end of the index, so inserts stay
  compact, almost like a counter.
- **Made before the insert:** the client can send the id with a create, so a
  retried save on slow mobile data reuses it and never counts twice
  (NFR-08).
- **Size:** PostgreSQL stores a `uuid` as 16 bytes (the 36-character form is
  only how it is shown). A 12-character text id would be 13 bytes, and
  `bigint` 8; the difference is negligible at Colivo's size.

The short Home ID shown in settings (`OF-4827`, FR-88) is a separate unique
code on `home`, not its key.

### Fixed value sets: text and CHECK _(agreed 19 Nov 2026)_

Roles, entry kinds, statuses, fund kinds, contact kinds and bill classes are
`text` columns with a `CHECK (col IN (…))`. Each set is one Python `StrEnum`;
the model and the migration's check are built from it, and a test compares
the database check with the enum so the two can't drift.

Why: a value is added or removed with a normal migration that drops and
recreates the check, and the values read plainly in `psql`. Rejected:
PostgreSQL `enum` types (values can't be removed or renamed easily, and
Alembic autogenerate handles them badly) and lookup tables (not needed:
everything users define, such as funds, meal sessions and bill categories,
is already a real table).

### Table names: singular _(agreed 19 Nov 2026)_

`home`, `membership`, `meal_entry`, matching the names used throughout this
file. The login table is `person` because `user` is reserved in PostgreSQL
and would need quoting everywhere.

## Open questions

None open across the whole schema. Left to the phase that first needs them,
at its Gate 0:

| Question                                | Phase that decides |
| --------------------------------------- | ------------------ |
| Landlord deposit settlement at move-out | Release Phase 2    |

## ER diagram

The tables agreed so far, with their status marks under [Tables](#tables).

```mermaid
erDiagram
  person ||--o{ membership : "joins a home as"
  home ||--o{ membership : has
  membership ||--o{ membership_period : "lives here during"
  membership |o--o{ membership : "created by"
  home ||--o{ membership_period : ""
  home ||--o{ change_log : ""
  membership |o--o{ change_log : "changed by"

  home ||--o{ room : has
  room ||--o{ room_rent : "rent from a month"
  room ||--o{ room_assignment : ""
  membership ||--o{ room_assignment : "lives in"
  home ||--o{ home_rent : "landlord rent from a month"
  home ||--o{ home_rent_basis : "way of sharing from a month"
  home ||--o{ home_rules_version : "rules from a date"
  home ||--o{ contact : "deals with"
  contact ||--o{ contact_method : "phones and emails"
  home ||--o{ bill_category : defines
  contact |o--o{ bill_category : "is paid to"
  home ||--o{ attachment : ""
  membership ||--o{ attachment : "uploaded by"
  attachment |o--o{ membership : "profile photo"
  attachment |o--o{ contact : photo
  room ||--o{ room_photo : ""
  attachment ||--o| room_photo : ""
  membership ||--o{ expense_share : "with no room, shares"
  bill_category ||--o{ expense_share : ""
  home ||--o{ home_photo : ""
  attachment ||--o| home_photo : ""
  contact ||--o{ contact_document : ""
  attachment ||--o| contact_document : ""
  membership ||--o{ id_document : has
  attachment ||--o{ id_document : "front, back"

  home ||--o{ meal_session : serves
  meal_session ||--o{ meal_session_weight : "weight from a month"
  meal_session ||--o{ meal_session_day : "one per date"
  meal_session ||--o{ meal_entry : ""
  membership ||--o{ meal_entry : "own + guests"
  membership |o--o{ meal_session_day : "confirmed by"
  meal_session ||--o{ meal_default : "default count"
  membership |o--o{ meal_default : "own default; none = the home's"
  meal_session ||--o{ meal_change_request : ""
  membership ||--o{ meal_change_request : "asks"
  membership ||--o{ absence : "is away during"
  membership |o--o{ absence : "created or decided by"

  home ||--o{ fund : "keeps a grocery and a home fund"
  fund ||--o{ fund_keeper : "kept by"
  membership ||--o{ fund_keeper : keeps
  home ||--o{ entry : ""
  fund |o--o{ entry : "cash from"
  fund |o--o{ entry : "cash to, between funds"
  membership ||--o{ entry : "member: buyer, payer, shopper, giver"
  membership |o--o{ entry : "holder: receiver, giver"
  membership ||--o{ entry : "created or decided by"
  attachment |o--o| entry : receipt
  entry ||--o{ entry_item : items
  home ||--o{ bill : owes
  bill_category ||--o{ bill : "of"
  membership ||--o{ bill : "created by"
  bill |o--o{ entry : "paid by, money given for"
  bill_category |o--o{ entry : "a bill paid"
  contact |o--o{ entry : "paid to"
  contact |o--o{ bill : "owed to"
  entry |o--o{ entry : "return, correction (original_id)"
  entry |o--o{ entry : "part of one expense (split_id)"
  attachment |o--o| entry : "taken-instead receipt"
  home ||--o{ closed_month : closes
  membership ||--o{ closed_month : "closed by"
  closed_month ||--o{ statement_line : "one per member"
  membership ||--o{ statement_line : ""
  closed_month ||--o{ carried_cash : "cash at the close"
  fund ||--o{ carried_cash : ""
  membership ||--o{ carried_cash : holds
  closed_month ||--o{ adjustment : "corrected later"
  membership ||--o{ adjustment : ""
  bill |o--o{ adjustment : "real bill came"
  entry |o--o{ adjustment : "entry corrected"
  bill_category ||--o{ bill_estimate : "one month"
  bill_category ||--o{ charge_override : ""
  membership ||--o{ charge_override : "pays instead"
  home ||--o{ rent_revision : ""
  rent_revision |o--o{ home_rent : writes
  rent_revision |o--o{ room_rent : writes
  rent_revision |o--o{ charge_override : writes

  person {
    uuid id PK
    text phone UK
    text email UK
  }
  home {
    uuid id PK
    text code UK
    text name
    date first_month
    text time_zone
    text address
    date lease_started_on
  }
  membership {
    uuid id PK
    uuid home_id FK
    uuid person_id FK
    text name
    text role
    text status
    uuid created_by FK
    timestamptz details_checked_at
    uuid photo_id FK
    bool uses_home_meal_default
  }
  room {
    uuid id PK
    uuid home_id FK
    text name
    int beds
    timestamptz archived_at
  }
  room_rent {
    uuid id PK
    uuid home_id FK
    uuid room_id FK
    date starts_on
    numeric amount
  }
  room_assignment {
    uuid id PK
    uuid home_id FK
    uuid room_id FK
    uuid membership_id FK
    date starts_on
    date ends_on
  }
  home_rent {
    uuid id PK
    uuid home_id FK
    date starts_on
    numeric amount
    text reason
  }
  home_rent_basis {
    uuid id PK
    uuid home_id FK
    date starts_on
    text rent_basis
  }
  home_rules_version {
    uuid id PK
    uuid home_id FK
    date starts_on
    smallint deposit_months
    smallint notice_months
    text rent_split
    text rent_gap_policy
  }
  contact {
    uuid id PK
    uuid home_id FK
    text kind
    text name
    text account_ref
    text note
    uuid photo_id FK
    date started_on
    date ended_on
  }
  contact_method {
    uuid id PK
    uuid home_id FK
    uuid contact_id FK
    text kind
    text value
    text label
    bool is_primary
  }
  bill_category {
    uuid id PK
    uuid home_id FK
    text name
    text bill_class
    uuid paid_to_contact_id FK
    numeric default_estimate
    timestamptz archived_at
  }
  attachment {
    uuid id PK
    uuid home_id FK
    text purpose
    text status
    text content_type
    int size_bytes
    text filename
    uuid created_by FK
  }
  id_document {
    uuid id PK
    uuid home_id FK
    uuid membership_id FK
    text doc_type
    text number
    uuid front_id FK
    uuid back_id FK
    timestamptz replaced_at
  }
  contact_document {
    uuid id PK
    uuid home_id FK
    uuid contact_id FK
    uuid attachment_id FK
    timestamptz removed_at
  }
  home_photo {
    uuid id PK
    uuid home_id FK
    uuid attachment_id FK
    timestamptz removed_at
  }
  expense_share {
    uuid id PK
    uuid home_id FK
    uuid membership_id FK
    uuid bill_category_id FK
    date starts_on
    date ends_on
  }
  room_photo {
    uuid id PK
    uuid home_id FK
    uuid room_id FK
    uuid attachment_id FK
    timestamptz removed_at
  }
  meal_session {
    uuid id PK
    uuid home_id FK
    text name
    smallint sort_order
    bool is_on
    time closes_at
    timestamptz removed_at
  }
  meal_session_weight {
    uuid id PK
    uuid home_id FK
    uuid meal_session_id FK
    date starts_on
    numeric weight
  }
  meal_entry {
    uuid id PK
    uuid home_id FK
    uuid membership_id FK
    uuid meal_session_id FK
    date served_on
    numeric own
    numeric guests
    timestamptz sure_at
  }
  meal_default {
    uuid id PK
    uuid home_id FK
    uuid membership_id FK
    uuid meal_session_id FK
    numeric own
  }
  meal_change_request {
    uuid id PK
    uuid home_id FK
    uuid membership_id FK
    uuid meal_session_id FK
    date served_on
    numeric own
    numeric guests
    text status
    timestamptz requested_at
    uuid decided_by FK
    timestamptz decided_at
  }
  meal_session_day {
    uuid id PK
    uuid home_id FK
    uuid meal_session_id FK
    date served_on
    smallint home_guests
    uuid confirmed_by FK
    timestamptz confirmed_at
  }
  absence {
    uuid id PK
    uuid home_id FK
    uuid membership_id FK
    date first_day
    date last_day
    text note
    text status
    uuid created_by FK
    uuid decided_by FK
    timestamptz decided_at
  }
  fund {
    uuid id PK
    uuid home_id FK
    text kind
    text name
    timestamptz closed_at
  }
  fund_keeper {
    uuid id PK
    uuid home_id FK
    uuid fund_id FK
    uuid membership_id FK
    date started_on
    date ended_on
  }
  entry {
    uuid id PK
    uuid home_id FK
    text kind
    date occurred_on
    numeric amount
    numeric pocket_part
    text shared_from
    uuid fund_id FK
    uuid to_fund_id FK
    uuid member_id FK
    uuid holder_id FK
    text note
    uuid receipt_id FK
    text status
    uuid created_by FK
    uuid decided_by FK
    timestamptz decided_at
    timestamptz member_confirmed_at
    text reject_reason
    text reject_note
    text delete_reason
    text delete_note
    text paid_for
    text method
    text transaction_ref
    uuid bill_category_id FK
    uuid bill_id FK
    uuid paid_to_contact_id FK
    uuid original_id FK
    uuid split_id FK
    numeric returned
    numeric taken
    uuid taken_receipt_id FK
    text return_reason
  }
  bill {
    uuid id PK
    uuid home_id FK
    uuid bill_category_id FK
    date month
    numeric amount
    date due_on
    text note
    uuid paid_to_contact_id FK
    uuid created_by FK
    timestamptz removed_at
    bool estimated
  }
  closed_month {
    uuid id PK
    uuid home_id FK
    date month
    uuid closed_by FK
    timestamptz closed_at
  }
  statement_line {
    uuid id PK
    uuid home_id FK
    uuid closed_month_id FK
    uuid membership_id FK
    numeric meals
    numeric meal_cost
    numeric prepaid
    numeric postpaid
    numeric rent
    numeric opening
    numeric adjusted
    numeric paid
    numeric refunded
    numeric balance
    numeric carried
  }
  carried_cash {
    uuid id PK
    uuid home_id FK
    uuid closed_month_id FK
    uuid fund_id FK
    uuid membership_id FK
    text source
    numeric amount
  }
  adjustment {
    uuid id PK
    uuid home_id FK
    uuid closed_month_id FK
    uuid membership_id FK
    date month
    numeric amount
    uuid bill_id FK
    uuid entry_id FK
    uuid created_by FK
  }
  bill_estimate {
    uuid id PK
    uuid home_id FK
    uuid bill_category_id FK
    date month
    numeric amount
  }
  charge_override {
    uuid id PK
    uuid home_id FK
    uuid membership_id FK
    uuid bill_category_id FK
    date starts_on
    date ends_on
    numeric amount
    bool by_days
    uuid rent_revision_id FK
    text reason
    uuid created_by FK
  }
  rent_revision {
    uuid id PK
    uuid home_id FK
    text scope
    date starts_on
    numeric change
    text split
    text gap_policy
    text reason
    uuid created_by FK
  }
  entry_item {
    uuid id PK
    uuid entry_id FK
    smallint position
    text name
    numeric price
  }
  membership_period {
    uuid id PK
    uuid home_id FK
    uuid membership_id FK
    date starts_on
    date ends_on
  }
  change_log {
    uuid id PK
    uuid home_id FK
    uuid changed_by FK
    text entity
    uuid entity_id
    text action
    jsonb old_values
    jsonb new_values
    text reason
  }
```

## Tables

Each table has a `| Column | Type | Null | Default | Constraint | Why |`
table, its indexes and the query each serves, and its status mark. Every
table also has `created_at` and `updated_at` (`timestamptz`, default
`now()`) unless noted; they are left out of the column tables.

### person _(Phase 1, built)_

A log-in identity, shared across homes. Nothing about life in a home.

_Phase 1c, built: no column change. A person may have both a phone and an
email; adding, changing and removing them follows
[Log-in contacts](#log-in-contacts-agreed-23-nov-2026)._

_Phase 3b, built: no column change. Every member of a home sees its
current members' phone and email; past members' stay with the owner and
managers._

| Column | Type | Null | Default | Constraint                           | Why                                                                              |
| ------ | ---- | ---- | ------- | ------------------------------------ | -------------------------------------------------------------------------------- |
| id     | uuid | no   | UUIDv7  | PK                                   | Convention                                                                       |
| phone  | text | yes  | —       | UNIQUE; CHECK `^\+[1-9][0-9]{7,14}$` | E.164 (`01712 345678` → `+8801712345678`), so one number can't become two people |
| email  | text | yes  | —       | UNIQUE; CHECK `email = lower(email)` | Log-in by email, stored in lower case                                            |

CHECK `phone IS NOT NULL OR email IS NOT NULL`: at least one way to log in,
so the last one can't be removed (Phase 1c).

| Index                  | Serves                                   |
| ---------------------- | ---------------------------------------- |
| `person(phone)` UNIQUE | Finding the person on log-in and sign-up |
| `person(email)` UNIQUE | The same, by email                       |

### home _(Phase 1, built)_

The tenant. Every home-owned table points here.

| Column           | Type | Null | Default        | Constraint                          | Why                                                                                                                                                                        |
| ---------------- | ---- | ---- | -------------- | ----------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| id               | uuid | no   | UUIDv7         | PK                                  | Convention                                                                                                                                                                 |
| code             | text | no   | generated      | UNIQUE; CHECK `^[A-Z]{2}-[0-9]{4}$` | Home ID `OF-4827` for support (FR-88); two letters from the name, four random digits                                                                                       |
| name             | text | no   | —              | CHECK 1–80 characters after trim    | FR-83                                                                                                                                                                      |
| first_month      | date | no   | —              | CHECK day of month = 1              | "First month" at sign-up; seeds the `month` table in Phase 3                                                                                                               |
| time_zone        | text | no   | `'Asia/Dhaka'` | —                                   | NFR-10; "today" for join and deactivation dates, the meal lock in Phase 3                                                                                                  |
| address          | text | yes  | —              | CHECK 1–200 characters after trim   | Optional at sign-up, edited on Home & landlord, shown on Choose a home; text only, no map (FR-57). Replaced Phase 1's `area` in group 12. _(Phase 2, built: groups 3, 12)_ |
| lease_started_on | date | yes  | —              | —                                   | The lease start (FR-28). _(Phase 2, built: group 3)_                                                                                                                       |

| Index               | Serves              |
| ------------------- | ------------------- |
| `home(code)` UNIQUE | Home ID for support |

### membership _(Phase 1, built)_

_Phase 1b, built: one index change, no column change (below), in `a8f729dfae84_several_homes`._
_Phase 1c, built: one more index change, no column change (below), in `1c59687c8639_change_contact`._

A person in one home. Everything in a home points here, never to `person`.

| Column                 | Type        | Null | Default    | Constraint                              | Why                                                                                                        |
| ---------------------- | ----------- | ---- | ---------- | --------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| id                     | uuid        | no   | UUIDv7     | PK                                      | Convention                                                                                                 |
| home_id                | uuid        | no   | —          | FK `home`                               | Tenant                                                                                                     |
| person_id              | uuid        | no   | —          | FK `person`                             | The log-in                                                                                                 |
| name                   | text        | no   | —          | CHECK 1–80 characters after trim        | The name in this home (FR-04, FR-86)                                                                       |
| role                   | text        | no   | `'member'` | CHECK in (`owner`, `manager`, `member`) | [Roles](#roles-agreed-19-nov-2026)                                                                         |
| status                 | text        | no   | `'active'` | CHECK in (`active`, `inactive`)         | Who may log in now (FR-80); Phase 7 adds `notice_served`                                                   |
| created_by             | uuid        | yes  | —          | FK `membership`                         | Who added them ("Added by Rabbi Hasan"); null for the owner. Group 4 migration                             |
| details_checked_at     | timestamptz | yes  | —          | —                                       | The first log-in check (FR-86) is shown until this is set; set at sign-up for the owner. Group 4 migration |
| photo_id               | uuid        | yes  | —          | FK `attachment`                         | Profile photo in this home (FR-59, FR-86). _(Phase 2, built: group 5)_                                     |
| uses_home_meal_default | boolean     | no   | `true`     | —                                       | False when the member turns the home's default meals off for themselves. _(Phase 3, built: group 10)_      |

CHECK `role <> 'owner' OR status = 'active'`: the owner can't be
deactivated.

| Index                                                             | Serves                                                                                                                                                                                              |
| ----------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `membership(home_id, person_id)` UNIQUE                           | The members list per home; one membership per person per home, so a returning member is reactivated                                                                                                 |
| `membership(person_id) WHERE status = 'active'` UNIQUE            | One active home per person (FR-85). _(Phase 1b, built: dropped, `uq_membership_active_person_id`)_                                                                                                  |
| `membership(person_id) WHERE status = 'active'`                   | A person's active homes: log-in, the home picker and switcher, the `X-Colivo-Home` check. _(Phase 1b, built: `ix_membership_active_person_id`; Phase 1c, built: dropped, replaced by the next one)_ |
| `membership(person_id)`                                           | "Is this person in any other home, active or past?" (Phase 1c's log-in change rule), and a person's active homes as above. _(Phase 1c, built: `ix_membership_person_id`)_                           |
| `membership(home_id) WHERE role = 'owner'` UNIQUE                 | Exactly one owner per home (FR-63)                                                                                                                                                                  |
| `membership(home_id, lower(name)) WHERE status = 'active'` UNIQUE | Names unique among active members, ignoring case (FR-04)                                                                                                                                            |

### membership_period _(Phase 1, built)_

The stays: when a member lives here and is charged
([Stays](#stays-membership-periods-agreed-21-nov-2026)).

_Phase 3b, built: no column change. The owner or a manager changes a
stay's dates and undoes a leaving, which joins two stays into one row
([Stay corrections](#stay-corrections-agreed-10-dec-2026)); the index
below is built in `4d733c08d8b1_stay_corrections`._

| Column        | Type | Null | Default | Constraint                   | Why                                                    |
| ------------- | ---- | ---- | ------- | ---------------------------- | ------------------------------------------------------ |
| id            | uuid | no   | UUIDv7  | PK                           | Convention                                             |
| home_id       | uuid | no   | —       | FK `home`                    | Tenant                                                 |
| membership_id | uuid | no   | —       | FK `membership`              |                                                        |
| starts_on     | date | no   | —       | —                            | The join date, or the date charges start again (FR-92) |
| ends_on       | date | yes  | —       | CHECK `ends_on >= starts_on` | The deactivation date; null while the stay is open     |

| Index                                                           | Serves                                                                                                                             |
| --------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| `membership_period(membership_id) WHERE ends_on IS NULL` UNIQUE | At most one open stay per member                                                                                                   |
| `membership_period(home_id, membership_id, starts_on)`          | A member's stays: the Stays card and the overlap check; "who lived here in October" (Phase 6). _(Phase 3b, built: `4d733c08d8b1`)_ |

### change_log _(Phase 1, built)_

Proof of who changed what (FR-27,
[History of non-money records](#history-of-non-money-records-agreed-19-nov-2026)).
Append-only: `created_at` only, no `updated_at`. Created by the group 4
migration.

| Column     | Type  | Null | Default | Constraint                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     | Why                                                                                                                                                                                    |
| ---------- | ----- | ---- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| id         | uuid  | no   | UUIDv7  | PK                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             | Convention                                                                                                                                                                             |
| home_id    | uuid  | no   | —       | FK `home`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | Tenant                                                                                                                                                                                 |
| changed_by | uuid  | yes  | —       | FK `membership`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                | Who; null for system changes (month close, Phase 6)                                                                                                                                    |
| entity     | text  | no   | —       | CHECK from `ChangeEntity` (`membership`, `membership_period`; Phase 2, built: `room`, `room_assignment`, `home_rules_version` in group 2, `home`, `contact` in group 3, `bill_category` in group 4; Phase 3, built: `meal_session`, `meal_entry` in group 2, `meal_session_day` in group 4, `meal_change_request` in group 9, `meal_default` in group 10; Phase 3c, built: `absence` in group 2; Phase 4, built: `entry` in group 2, `fund_keeper` in group 3; Phase 5, built: `bill` in group 3; planned: `fund` in group 21) | What was changed; later phases add values. Rent edits are under `room` and `home`; a contact's phones, photo and documents under `contact`; ID documents and photos under `membership` |
| entity_id  | uuid  | no   | —       | —                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              | Which row                                                                                                                                                                              |
| action     | text  | no   | —       | CHECK in (`create`, `update`, `delete`)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        | `delete` is the soft delete of Phase 8                                                                                                                                                 |
| old_values | jsonb | yes  | —       | —                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              | Null on create                                                                                                                                                                         |
| new_values | jsonb | yes  | —       | —                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              | Null on delete                                                                                                                                                                         |
| reason     | text  | yes  | —       | —                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              | Optional now; required for edits and deletes later (FR-77)                                                                                                                             |

| Index                                                | Serves                    |
| ---------------------------------------------------- | ------------------------- |
| `change_log(home_id, entity, entity_id, created_at)` | The history of one record |

Redis, not tables (Phase 1): one-time codes, wrong-code counts, locks, send
limits and sessions (Phase 1c adds change codes and `person_sessions`; see
[Log-in contacts](#log-in-contacts-agreed-23-nov-2026)); see
[Phase 1 requirements → API](2026-11-21-accounts-and-login/requirements.md#api).

### room _(Phase 2, built)_

A room of the home ([Home setup](#home-setup-agreed-23-nov-2026)). Group 2
migration. Its photos are in `room_photo` (group 15, which dropped group 5's
`photo_id` here).

| Column      | Type        | Null | Default | Constraint                       | Why                                       |
| ----------- | ----------- | ---- | ------- | -------------------------------- | ----------------------------------------- |
| id          | uuid        | no   | UUIDv7  | PK                               | Convention                                |
| home_id     | uuid        | no   | —       | FK `home`                        | Tenant                                    |
| name        | text        | no   | —       | CHECK 1–40 characters after trim | FR-02                                     |
| beds        | integer     | no   | 1       | CHECK `beds >= 1`                | The most people it holds (FR-02)          |
| archived_at | timestamptz | yes  | —       | —                                | Removed rooms are archived, never deleted |

| Index                                                         | Serves                                                         |
| ------------------------------------------------------------- | -------------------------------------------------------------- |
| `room(home_id, lower(name)) WHERE archived_at IS NULL` UNIQUE | The Rooms list; names unique in a home, ignoring case (NFR-03) |

### room_rent _(Phase 2, built)_

A room's total rent from a month (FR-51). _(Phase 6 group 11, planned:)_ gains
`rent_revision_id` (uuid, null, FK `rent_revision`), the change that wrote it.
Group 2 migration.

| Column    | Type          | Null | Default | Constraint             | Why                                        |
| --------- | ------------- | ---- | ------- | ---------------------- | ------------------------------------------ |
| id        | uuid          | no   | UUIDv7  | PK                     | Convention                                 |
| home_id   | uuid          | no   | —       | FK `home`              | Tenant                                     |
| room_id   | uuid          | no   | —       | FK `room`              |                                            |
| starts_on | date          | no   | —       | CHECK day of month = 1 | The month this rent starts                 |
| amount    | numeric(12,2) | no   | —       | CHECK `amount >= 0`    | Room total rent; Each pays ÷ people (BR-3) |

| Index                                  | Serves                        |
| -------------------------------------- | ----------------------------- |
| `room_rent(room_id, starts_on)` UNIQUE | The rent in force for a month |

### room_assignment _(Phase 2, built)_

Who lives in which room, and when; the same shape as `membership_period`.
Group 2 migration.

| Column        | Type | Null | Default | Constraint                   | Why                                                              |
| ------------- | ---- | ---- | ------- | ---------------------------- | ---------------------------------------------------------------- |
| id            | uuid | no   | UUIDv7  | PK                           | Convention                                                       |
| home_id       | uuid | no   | —       | FK `home`                    | Tenant                                                           |
| room_id       | uuid | no   | —       | FK `room`                    |                                                                  |
| membership_id | uuid | no   | —       | FK `membership`              |                                                                  |
| starts_on     | date | no   | —       | —                            | A month's 1st (group 16; a day before it)                        |
| ends_on       | date | yes  | —       | CHECK `ends_on >= starts_on` | The first day they no longer live there; may be next month's 1st |

The beds cap compares rows, so the service checks it inside the transaction
after locking the room row (`SELECT … FOR UPDATE`).

| Index                                                         | Serves                             |
| ------------------------------------------------------------- | ---------------------------------- |
| `room_assignment(membership_id) WHERE ends_on IS NULL` UNIQUE | One room per member at a time      |
| `room_assignment(home_id, room_id) WHERE ends_on IS NULL`     | Who is in each room now; Each pays |

### expense_share _(Phase 2, built)_

A bill that a member with no room shares, from a month (agreed 3 Dec 2026).
No row: they don't. Group 16 migration. _(Phase 6 group 10, planned:)_ rows for
any bill type, not only Landlord rent; the table doesn't change.

| Column           | Type | Null | Default | Constraint                   | Why                                       |
| ---------------- | ---- | ---- | ------- | ---------------------------- | ----------------------------------------- |
| id               | uuid | no   | UUIDv7  | PK                           | Convention                                |
| home_id          | uuid | no   | —       | FK `home`                    | Tenant                                    |
| membership_id    | uuid | no   | —       | FK `membership`              | Who                                       |
| bill_category_id | uuid | no   | —       | FK `bill_category`           | Landlord rent now; every bill in Phase 6  |
| starts_on        | date | no   | —       | CHECK the 1st of a month     | From this month                           |
| ends_on          | date | yes  | —       | CHECK `ends_on >= starts_on` | Got a room, left, or the owner stopped it |

| Index                                                                         | Serves                |
| ----------------------------------------------------------------------------- | --------------------- |
| `expense_share(membership_id, bill_category_id) WHERE ends_on IS NULL` UNIQUE | One open row per bill |

### home_rules_version _(Phase 2, built)_

The home's rules from a date (FR-28, FR-55, US-R1). No row until the owner
first saves them. Group 2 migration.

| Column          | Type     | Null | Default | Constraint                                                                                      | Why                                                           |
| --------------- | -------- | ---- | ------- | ----------------------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| id              | uuid     | no   | UUIDv7  | PK                                                                                              | Convention                                                    |
| home_id         | uuid     | no   | —       | FK `home`                                                                                       | Tenant                                                        |
| starts_on       | date     | no   | —       | —                                                                                               | A joiner gets the version in force on their join date (BR-11) |
| deposit_months  | smallint | no   | —       | CHECK 0–12                                                                                      | Months of rent a new member pays first                        |
| notice_months   | smallint | no   | —       | CHECK 0–12                                                                                      | Minimum notice to leave (FR-34)                               |
| rent_split      | text     | no   | —       | CHECK from `RentSplit` (`equal`, `percent`)                                                     | Default way to share a rent change (BR-19)                    |
| rent_gap_policy | text     | no   | —       | CHECK from `RentGapPolicy` (`split_equally`, `split_by_rent_share`, `home_fund`, `ask_members`) | Who covers a rent gap (BR-20)                                 |

| Index                                           | Serves                       |
| ----------------------------------------------- | ---------------------------- |
| `home_rules_version(home_id, starts_on)` UNIQUE | The rules in force on a date |

### home_rent _(Phase 2, built)_

The landlord's monthly rent from a month (FR-28, US-C5). Group 3 migration.
_(Phase 6 group 11, planned:)_ gains `rent_revision_id` (uuid, null, FK
`rent_revision`), the change that wrote it.

| Column    | Type          | Null | Default | Constraint                        | Why                                                       |
| --------- | ------------- | ---- | ------- | --------------------------------- | --------------------------------------------------------- |
| id        | uuid          | no   | UUIDv7  | PK                                | Convention                                                |
| home_id   | uuid          | no   | —       | FK `home`                         | Tenant                                                    |
| starts_on | date          | no   | —       | CHECK day of month = 1            | The month this rent starts                                |
| amount    | numeric(12,2) | no   | —       | CHECK `amount >= 0`               | Compared with the rooms' total                            |
| reason    | text          | yes  | —       | CHECK 1–200 characters after trim | Why it changed (FR-48); none for the first rent. Group 12 |

| Index                                  | Serves                                        |
| -------------------------------------- | --------------------------------------------- |
| `home_rent(home_id, starts_on)` UNIQUE | The landlord's rent for a month; the gap line |

### home_rent_basis _(Phase 2, built)_

How the home shares its rent, from a month (BR-3). No row means By room.
Group 12 migration, filled from `home_rules_version.rent_basis`, which goes.

| Column     | Type | Null | Default | Constraint                                  | Why                                             |
| ---------- | ---- | ---- | ------- | ------------------------------------------- | ----------------------------------------------- |
| id         | uuid | no   | UUIDv7  | PK                                          | Convention                                      |
| home_id    | uuid | no   | —       | FK `home`                                   | Tenant                                          |
| starts_on  | date | no   | —       | CHECK day of month = 1                      | The month this way starts: this one or the next |
| rent_basis | text | no   | —       | CHECK from `RentBasis` (`by_room`, `equal`) | By room, or everyone equally                    |

| Index                                        | Serves                        |
| -------------------------------------------- | ----------------------------- |
| `home_rent_basis(home_id, starts_on)` UNIQUE | The way of sharing in a month |

### contact _(Phase 2, built)_

Everyone the home deals with
([Contacts and files](#contacts-and-files-agreed-19-nov-2026)). Never
deleted. Group 3 migration; `photo_id` in group 5.

| Column      | Type | Null | Default | Constraint                                                                                            | Why                                                                   |
| ----------- | ---- | ---- | ------- | ----------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------- |
| id          | uuid | no   | UUIDv7  | PK                                                                                                    | Convention                                                            |
| home_id     | uuid | no   | —       | FK `home`                                                                                             | Tenant                                                                |
| kind        | text | no   | —       | CHECK from `ContactKind` (`landlord`, `cook`, `internet`, `electricity`, `gas`, `caretaker`, `other`) | FR-109                                                                |
| name        | text | no   | —       | CHECK 1–80 characters after trim                                                                      |                                                                       |
| account_ref | text | yes  | —       | CHECK 1–80 characters after trim                                                                      | "Account or customer ID"; not `account_id`, which would read as an FK |
| note        | text | yes  | —       | CHECK 1–500 characters after trim                                                                     |                                                                       |
| photo_id    | uuid | yes  | —       | FK `attachment`                                                                                       | Group 5                                                               |
| started_on  | date | no   | —       | —                                                                                                     | "Since 1 Oct 2026"; the landlord's follows `home.lease_started_on`    |
| ended_on    | date | yes  | —       | CHECK `ended_on >= started_on`                                                                        | Mark as left (FR-110)                                                 |

| Index                                                                  | Serves                       |
| ---------------------------------------------------------------------- | ---------------------------- |
| `contact(home_id) WHERE kind = 'landlord' AND ended_on IS NULL` UNIQUE | One active landlord (FR-109) |
| `contact(home_id, ended_on)`                                           | Current and Past lists       |

### contact_method _(Phase 2, built)_

A contact's phones and emails. Removing one deletes its row; the old value
is in `change_log`. Group 3 migration.

| Column     | Type    | Null | Default | Constraint                                                                  | Why                                   |
| ---------- | ------- | ---- | ------- | --------------------------------------------------------------------------- | ------------------------------------- |
| id         | uuid    | no   | UUIDv7  | PK                                                                          | Convention                            |
| home_id    | uuid    | no   | —       | FK `home`                                                                   | Tenant                                |
| contact_id | uuid    | no   | —       | FK `contact`                                                                |                                       |
| kind       | text    | no   | —       | CHECK in (`phone`, `email`)                                                 |                                       |
| value      | text    | no   | —       | CHECK phone `^\+[1-9][0-9]{7,14}$` or email `value = lower(value)`, by kind | Checked like log-in phones and emails |
| label      | text    | yes  | —       | CHECK 1–30 characters after trim                                            | "bKash", "Support"                    |
| is_primary | boolean | no   | false   | —                                                                           | Used for calls and on Bills to pay    |

| Index                                                      | Serves                                  |
| ---------------------------------------------------------- | --------------------------------------- |
| `contact_method(contact_id, kind) WHERE is_primary` UNIQUE | One primary phone and one primary email |
| `contact_method(contact_id)`                               | A contact's phones and emails           |

### bill_category _(Phase 2, built)_

A bill the home pays (FR-05, FR-100, FR-111). Household and Landlord rent
are added to every home and can't be archived; `starting` marks them. Group 4 migration, which
inserts them for existing homes.

| Column             | Type          | Null | Default | Constraint                                                      | Why                                                                                                                                                          |
| ------------------ | ------------- | ---- | ------- | --------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| id                 | uuid          | no   | UUIDv7  | PK                                                              | Convention                                                                                                                                                   |
| home_id            | uuid          | no   | —       | FK `home`                                                       | Tenant                                                                                                                                                       |
| name               | text          | no   | —       | CHECK 1–40 characters after trim                                |                                                                                                                                                              |
| bill_class         | text          | no   | —       | CHECK from `BillClass` (`rent`, `prepaid`, `postpaid`, `other`) | The design's "Group"; the split follows it                                                                                                                   |
| paid_to_contact_id | uuid          | yes  | —       | FK `contact`                                                    | One payee (FR-111); a current contact when chosen                                                                                                            |
| default_estimate   | numeric(12,2) | yes  | —       | CHECK `default_estimate >= 0`                                   | Every month's estimate; null is "Actual only" (FR-100)                                                                                                       |
| archived_at        | timestamptz   | yes  | —       | —                                                               | Removed bills are archived                                                                                                                                   |
| starting           | text          | yes  | —       | CHECK in (`household`, `landlord_rent`)                         | Which starting bill this is; null for bills the home added. Not removable; Landlord rent is paid to the landlord. _(Added at group 4's sketch, 25 Nov 2026)_ |

| Index                                                                  | Serves                                       |
| ---------------------------------------------------------------------- | -------------------------------------------- |
| `bill_category(home_id, lower(name)) WHERE archived_at IS NULL` UNIQUE | The bills list; names unique in a home       |
| `bill_category(home_id, starting) WHERE starting IS NOT NULL` UNIQUE   | One Household and one Landlord rent per home |

### attachment _(Phase 2, built)_

Every uploaded file ([Files](#files-s3-and-presigned-urls-agreed-21-nov-2026));
the bytes are at `homes/<home_id>/<id>` in the private bucket. Group 5
migration.

| Column       | Type    | Null | Default     | Constraint                                                                                                                                                  | Why                                                           |
| ------------ | ------- | ---- | ----------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| id           | uuid    | no   | UUIDv7      | PK                                                                                                                                                          | Also the object key                                           |
| home_id      | uuid    | no   | —           | FK `home`                                                                                                                                                   | Tenant                                                        |
| purpose      | text    | no   | —           | CHECK from `AttachmentPurpose` (`profile_photo`, `id_document`, `contact_photo`, `contact_document`, `home_photo`, `room_photo`; Phase 4, built: `receipt`) | Allowed types and size, who may upload and see it, encryption |
| status       | text    | no   | `'pending'` | CHECK in (`pending`, `ready`)                                                                                                                               | Ready once the API has checked the object                     |
| content_type | text    | no   | —           | —                                                                                                                                                           | From the purpose's list; checked again on finish              |
| size_bytes   | integer | no   | —           | CHECK `size_bytes > 0`                                                                                                                                      | Within the purpose's limit                                    |
| filename     | text    | no   | —           | CHECK 1–200 characters after trim                                                                                                                           | "Lease agreement.pdf"                                         |
| created_by   | uuid    | no   | —           | FK `membership`                                                                                                                                             | Who uploaded it                                               |

| Index                                             | Serves                             |
| ------------------------------------------------- | ---------------------------------- |
| `attachment(created_at) WHERE status = 'pending'` | The clean-up of unfinished uploads |

### id_document _(Phase 2, built)_

A member's ID (FR-60, FR-61). Replacing one sets `replaced_at` on the old.
Seen only by the owner, managers and the member. Group 5 migration.

| Column        | Type        | Null | Default | Constraint                                                                                       | Why                           |
| ------------- | ----------- | ---- | ------- | ------------------------------------------------------------------------------------------------ | ----------------------------- |
| id            | uuid        | no   | UUIDv7  | PK                                                                                               | Convention                    |
| home_id       | uuid        | no   | —       | FK `home`                                                                                        | Tenant                        |
| membership_id | uuid        | no   | —       | FK `membership`                                                                                  |                               |
| doc_type      | text        | no   | —       | CHECK from `IdDocType` (`nid`, `passport`, `driving_licence`, `birth_certificate`, `student_id`) | FR-60                         |
| number        | text        | no   | —       | CHECK 1–40 characters after trim                                                                 |                               |
| front_id      | uuid        | no   | —       | FK `attachment`                                                                                  |                               |
| back_id       | uuid        | yes  | —       | FK `attachment`; CHECK `back_id IS NOT NULL OR doc_type = 'passport'`                            | A passport has one photo page |
| replaced_at   | timestamptz | yes  | —       | —                                                                                                | The old one stays in history  |

| Index                                                         | Serves                                  |
| ------------------------------------------------------------- | --------------------------------------- |
| `id_document(membership_id) WHERE replaced_at IS NULL` UNIQUE | One current ID per member; "ID missing" |

### contact_document, home_photo, room_photo _(Phase 2, built)_

Link tables for records with several files. Removing one sets `removed_at`.
Group 5 migration; `room_photo` in group 15.

| Column        | Type        | Null | Default | Constraint              | Why                             |
| ------------- | ----------- | ---- | ------- | ----------------------- | ------------------------------- |
| id            | uuid        | no   | UUIDv7  | PK                      | Convention                      |
| home_id       | uuid        | no   | —       | FK `home`               | Tenant                          |
| contact_id    | uuid        | no   | —       | FK `contact`            | `contact_document` only         |
| room_id       | uuid        | no   | —       | FK `room`               | `room_photo` only               |
| attachment_id | uuid        | no   | —       | FK `attachment`; UNIQUE | A file belongs to one record    |
| removed_at    | timestamptz | yes  | —       | —                       | Off the record, kept in history |

| Index                                                   | Serves                |
| ------------------------------------------------------- | --------------------- |
| `contact_document(contact_id) WHERE removed_at IS NULL` | A contact's documents |
| `home_photo(home_id) WHERE removed_at IS NULL`          | Home photos           |
| `room_photo(room_id) WHERE removed_at IS NULL`          | A room's photos       |

### meal_session _(Phase 3, built)_

A meal the home serves each day
([Meals](#meals-sessions-guests-and-confirmation-agreed-19-nov-2026), FR-106).
Every home starts with Breakfast (off), Lunch and Dinner (on), made at
sign-up; the owner or a manager adds, renames, orders and removes them.
Built in `02f87232b295_meal_entries` (group 2), `f19362aee933_session_closing_times`
(group 6) and `2209e1080a39_own_sessions` (group 11, which replaced `kind`).

| Column     | Type        | Null | Default | Constraint                       | Why                                                                                                       |
| ---------- | ----------- | ---- | ------- | -------------------------------- | --------------------------------------------------------------------------------------------------------- |
| id         | uuid        | no   | UUIDv7  | PK                               | Convention                                                                                                |
| home_id    | uuid        | no   | —       | FK `home`                        | Tenant                                                                                                    |
| name       | text        | no   | —       | CHECK 1–30 characters after trim | "Lunch", "Evening snack"; the group 11 migration filled it from `kind`                                    |
| sort_order | smallint    | no   | —       | CHECK `sort_order >= 1`          | The order of the day                                                                                      |
| is_on      | boolean     | no   | —       | —                                | On or off from today; past meals are kept                                                                 |
| closes_at  | time        | no   | —       | —                                | A member's meals lock at this time on its date, in the home's time zone; starts at 07:00, 12:00 and 18:00 |
| removed_at | timestamptz | yes  | —       | —                                | Removed: no meals from today, past meals kept                                                             |

| Index                                                                | Serves                                                                                    |
| -------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| `meal_session(home_id, lower(name)) WHERE removed_at IS NULL` UNIQUE | Names unique among a home's sessions, ignoring case; a removed session's name can be used |

### meal_session_weight _(Phase 3, built)_

How many meals one serving of a session counts as, from a month (FR-106).
Every session has a row from the home's `first_month` (breakfast 0.5, the
others and new sessions 1). Built in `7c4e1a9d2b60_meal_confirmation`
(group 4) and `f19362aee933_session_closing_times` (group 6).

| Column          | Type         | Null | Default | Constraint                          | Why                               |
| --------------- | ------------ | ---- | ------- | ----------------------------------- | --------------------------------- |
| id              | uuid         | no   | UUIDv7  | PK                                  | Convention                        |
| home_id         | uuid         | no   | —       | FK `home`                           | Tenant                            |
| meal_session_id | uuid         | no   | —       | FK `meal_session`                   |                                   |
| starts_on       | date         | no   | —       | CHECK day of month = 1              | A change covers the whole month   |
| weight          | numeric(4,2) | no   | —       | CHECK `weight > 0 AND weight <= 10` | Any weight; the cap catches typos |

| Index                                                    | Serves                          |
| -------------------------------------------------------- | ------------------------------- |
| `meal_session_weight(meal_session_id, starts_on)` UNIQUE | The weight in force for a month |
| `meal_session_weight(home_id)`                           | Convention                      |

### meal_entry _(Phase 3, built)_

A member's meals for one date and session (FR-08), set by hand, by Plan
days, or written from the default at confirm. Changed in place; a member's
undo deletes it so the default is read live again; every change is in
`change_log`. Built in `02f87232b295_meal_entries` (group 2),
`7cf1b0626e3e_own_meals` (group 7) and `4698c40276c5_meal_change_requests`
(group 9).

| Column          | Type         | Null | Default | Constraint                                                  | Why                                                                                      |
| --------------- | ------------ | ---- | ------- | ----------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| id              | uuid         | no   | UUIDv7  | PK                                                          | Convention                                                                               |
| home_id         | uuid         | no   | —       | FK `home`                                                   | Tenant                                                                                   |
| membership_id   | uuid         | no   | —       | FK `membership`                                             | Entries point to membership                                                              |
| meal_session_id | uuid         | no   | —       | FK `meal_session`                                           |                                                                                          |
| served_on       | date         | no   | —       | —                                                           | The day, in the home's time zone                                                         |
| own             | numeric(3,1) | no   | 0       | CHECK `own >= 0 AND own <= 10 AND own * 2 = floor(own * 2)` | Own meals in half steps                                                                  |
| guests          | numeric(4,1) | no   | 0       | CHECK `guests >= 0 AND guests * 2 = floor(guests * 2)`      | The member's guests, kept apart                                                          |
| sure_at         | timestamptz  | yes  | —       | —                                                           | The member answered: with own above 0 eating (✓), with own 0 not eating (✗); not billing |

| Index                                                          | Serves                                 |
| -------------------------------------------------------------- | -------------------------------------- |
| `meal_entry(membership_id, served_on, meal_session_id)` UNIQUE | One entry per member, date and session |
| `meal_entry(home_id, served_on)`                               | The month grid and today's meals       |

### meal_session_day _(Phase 3, built)_

Home guests and the confirmation of one session on one date (FR-107,
FR-108). Made when home guests are first set or the session is confirmed.
Built in `7c4e1a9d2b60_meal_confirmation` (group 4).

| Column          | Type        | Null | Default | Constraint                                              | Why                                                                                   |
| --------------- | ----------- | ---- | ------- | ------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| id              | uuid        | no   | UUIDv7  | PK                                                      | Convention                                                                            |
| home_id         | uuid        | no   | —       | FK `home`                                               | Tenant                                                                                |
| meal_session_id | uuid        | no   | —       | FK `meal_session`                                       |                                                                                       |
| served_on       | date        | no   | —       | —                                                       |                                                                                       |
| home_guests     | smallint    | no   | 0       | CHECK `home_guests >= 0`                                | Cooked for, never billable                                                            |
| confirmed_by    | uuid        | yes  | —       | FK `membership`                                         | Who confirmed                                                                         |
| confirmed_at    | timestamptz | yes  | —       | CHECK `(confirmed_by IS NULL) = (confirmed_at IS NULL)` | When; cleared by an undo before the session's closing time (group 8), in `change_log` |

| Index                                                 | Serves                           |
| ----------------------------------------------------- | -------------------------------- |
| `meal_session_day(meal_session_id, served_on)` UNIQUE | One row per session and date     |
| `meal_session_day(home_id, served_on)`                | The month grid and today's meals |

### meal_default _(Phase 3, built)_

Default meals for a session: the home's for everyone (`membership_id`
null), or one member's own, which beats the home's. Read live; it counts
only on today and earlier days, where a member has no `meal_entry` for that
date and session (a later day counts only what was planned, group 23).
Confirming writes it as entries for members with none. Every home starts
with a home default of 1 per session (sign-up, adding a session, and the
`30cd954ee225_home_default_one` data migration). Changed in place; every
change is in `change_log`. Built in `5f9314dc74e7_meal_defaults` (group 10).

| Column          | Type         | Null | Default | Constraint                                                  | Why                                |
| --------------- | ------------ | ---- | ------- | ----------------------------------------------------------- | ---------------------------------- |
| id              | uuid         | no   | UUIDv7  | PK                                                          | Convention                         |
| home_id         | uuid         | no   | —       | FK `home`                                                   | Tenant                             |
| membership_id   | uuid         | yes  | —       | FK `membership`                                             | A member's own; null is the home's |
| meal_session_id | uuid         | no   | —       | FK `meal_session`                                           |                                    |
| own             | numeric(3,1) | no   | —       | CHECK `own >= 0 AND own <= 10 AND own * 2 = floor(own * 2)` | As `meal_entry.own`                |

| Index                                                                             | Serves                                               |
| --------------------------------------------------------------------------------- | ---------------------------------------------------- |
| `meal_default(home_id, membership_id, meal_session_id)` UNIQUE NULLS NOT DISTINCT | One home default and one per member for each session |

### meal_change_request _(Phase 3, built)_

A member's request to change their own meals after the lock (the session's
closing time, its confirmation, or an earlier day). The owner or a manager
approves it, which changes the `meal_entry` in the same transaction, or
declines it; either way the member can ask again. Built in
`4698c40276c5_meal_change_requests` (group 9).

| Column          | Type         | Null | Default     | Constraint                                                                                          | Why                  |
| --------------- | ------------ | ---- | ----------- | --------------------------------------------------------------------------------------------------- | -------------------- |
| id              | uuid         | no   | UUIDv7      | PK                                                                                                  | Convention           |
| home_id         | uuid         | no   | —           | FK `home`                                                                                           | Tenant               |
| membership_id   | uuid         | no   | —           | FK `membership`                                                                                     | Whose meal, who asks |
| meal_session_id | uuid         | no   | —           | FK `meal_session`                                                                                   |                      |
| served_on       | date         | no   | —           | —                                                                                                   |                      |
| own             | numeric(3,1) | no   | —           | as `meal_entry.own`                                                                                 | What they ask for    |
| guests          | numeric(4,1) | no   | —           | as `meal_entry.guests`                                                                              |                      |
| status          | text         | no   | `'pending'` | CHECK from `RequestStatus` (`pending`, `approved`, `declined`)                                      |                      |
| requested_at    | timestamptz  | no   | now         | —                                                                                                   |                      |
| decided_by      | uuid         | yes  | —           | FK `membership`                                                                                     | Owner or manager     |
| decided_at      | timestamptz  | yes  | —           | CHECK `(decided_by IS NULL) = (decided_at IS NULL) AND (status = 'pending') = (decided_at IS NULL)` | Set when decided     |

| Index                                                                                            | Serves                         |
| ------------------------------------------------------------------------------------------------ | ------------------------------ |
| `meal_change_request(membership_id, meal_session_id, served_on) WHERE status = 'pending'` UNIQUE | One open request per meal      |
| `meal_change_request(home_id, status)`                                                           | The owner's and managers' list |

### absence _(Phase 3c, built)_

A member's away days: from `first_day` to `last_day`, both counted, while
they still live in the home
([Away days](#away-days-agreed-11-dec-2026)). Only `approved` rows make
someone away; their meals are written as entries (own 0, Not eating).
Changed in place; every change is in `change_log` (`entity = absence`).
Group 2 creates it with `approved` and `cancelled`; group 4 adds
`pending`, `declined`, `decided_by` and `decided_at`.

| Column        | Type        | Null | Default      | Constraint                                                                                          | Why                                                                      |
| ------------- | ----------- | ---- | ------------ | --------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| id            | uuid        | no   | UUIDv7       | PK                                                                                                  | Convention                                                               |
| home_id       | uuid        | no   | —            | FK `home`                                                                                           | Tenant                                                                   |
| membership_id | uuid        | no   | —            | FK `membership`                                                                                     | Whose away days                                                          |
| first_day     | date        | no   | —            | —                                                                                                   | The first day away                                                       |
| last_day      | date        | no   | —            | CHECK `last_day >= first_day`                                                                       | The last day away (counted), as typed                                    |
| note          | text        | yes  | —            | CHECK 1–200 characters after trim                                                                   | "Visiting family"; blank is stored as null; seen by the member and staff |
| status        | text        | no   | `'approved'` | CHECK from `AbsenceStatus` (`approved`, `cancelled`; `pending`, `declined` in group 4)              | Only `approved` makes someone away; `pending` is a request for past days |
| created_by    | uuid        | no   | —            | FK `membership`                                                                                     | Who added it: the member, or the owner or a manager                      |
| decided_by    | uuid        | yes  | —            | FK `membership`                                                                                     | Who answered a request (group 4)                                         |
| decided_at    | timestamptz | yes  | —            | CHECK `(decided_by IS NULL) = (decided_at IS NULL)` and `status <> 'pending' OR decided_at IS NULL` | When; empty on direct adds (group 4)                                     |

| Index                                                  | Serves                                                                                               |
| ------------------------------------------------------ | ---------------------------------------------------------------------------------------------------- |
| `absence(home_id, last_day) WHERE status = 'approved'` | Home's away line (today to the month end), the Members tags, the grid's month, the guard on defaults |
| `absence(membership_id, first_day)`                    | The overlap check under the member's row lock; a member's own list                                   |
| `absence(home_id) WHERE status = 'pending'`            | The open away requests on Needs you and Change requests (group 4)                                    |

### fund _(Phase 4, built)_

A pot of shared cash ([Funds and holders](#funds-and-holders-agreed-17-nov-2026),
[Groceries and funds](#groceries-and-funds-agreed-14-dec-2026)). Every home
has one `grocery` and one `home` fund, made at sign-up; the group 3
migration adds both to existing homes. Its cash is never stored: it is
summed from `entry`.

| Column    | Type        | Null | Default | Constraint                                                                       | Why                                                                                       |
| --------- | ----------- | ---- | ------- | -------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| id        | uuid        | no   | UUIDv7  | PK                                                                               | Convention                                                                                |
| home_id   | uuid        | no   | —       | FK `home`                                                                        | Tenant                                                                                    |
| kind      | text        | no   | —       | CHECK from `FundKind` (`grocery`, `home`, `custom`)                              | Rules hang on the kind; `custom` is made from Phase 5 group 21                            |
| name      | text        | yes  | —       | CHECK 1–40 characters after trim; CHECK `(kind = 'custom') = (name IS NOT NULL)` | _(Phase 5 group 21, built)_ "New sofa"; the grocery and home funds' names are fixed words |
| closed_at | timestamptz | yes  | —       | CHECK `closed_at IS NULL OR kind = 'custom'`                                     | _(Phase 5 group 21, built)_ Closed, never deleted: its entries name it                    |

| Index                                                                            | Serves                                                               |
| -------------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| `fund(home_id, kind) WHERE kind <> 'custom'` UNIQUE                              | One grocery fund and one home fund per home                          |
| `fund(home_id, lower(name)) WHERE closed_at IS NULL AND name IS NOT NULL` UNIQUE | _(Phase 5 group 21, built)_ No two open funds of a home share a name |

Closing a fund checks its cash and what waits in the service, with its row
locked; money going into it locks the same row.

### fund_keeper _(Phase 4, built)_

A member chosen to keep a fund (FR-65), any number per fund; the owner and
managers hold both funds without a row. Removed keepers are ended, never
deleted; every add and end is in `change_log` (`entity = fund_keeper`).
Group 3 migration.

| Column        | Type | Null | Default | Constraint                     | Why                                      |
| ------------- | ---- | ---- | ------- | ------------------------------ | ---------------------------------------- |
| id            | uuid | no   | UUIDv7  | PK                             | Convention                               |
| home_id       | uuid | no   | —       | FK `home`                      | Tenant                                   |
| fund_id       | uuid | no   | —       | FK `fund`                      | Which fund                               |
| membership_id | uuid | no   | —       | FK `membership`                | Who keeps it                             |
| started_on    | date | no   | today   | —                              | History                                  |
| ended_on      | date | yes  | —       | CHECK `ended_on >= started_on` | Removed keepers are ended, never deleted |

| Index                                                               | Serves                                                    |
| ------------------------------------------------------------------- | --------------------------------------------------------- |
| `fund_keeper(fund_id, membership_id) WHERE ended_on IS NULL` UNIQUE | One current link per fund and member; who holds this fund |
| `fund_keeper(home_id, membership_id)`                               | Which funds a member keeps (holders, the removal check)   |

### entry_item _(Phase 4, built)_

An entry's priced items
([Entry items, editing and deleting](#entry-items-editing-and-deleting-agreed-16-dec-2026)).
Replaced, never edited, while its entry waits; never changed after.

| Column     | Type          | Null | Default | Constraint                            | Why                             |
| ---------- | ------------- | ---- | ------- | ------------------------------------- | ------------------------------- |
| id         | uuid          | no   | UUIDv7  | PK                                    | —                               |
| entry_id   | uuid          | no   | —       | FK `entry`                            | Whose item                      |
| position   | smallint      | no   | —       | UNIQUE `(entry_id, position)`, `>= 0` | The order typed                 |
| name       | text          | no   | —       | CHECK 1–100 characters after trim     | "Rice"                          |
| price      | numeric(12,2) | no   | —       | CHECK `price > 0`                     | The entry's amount is their sum |
| created_at | timestamptz   | no   | `now()` | —                                     | —                               |

The UNIQUE index on `(entry_id, position)` serves reading an entry's items.

### entry _(Phase 4, built)_

One movement of money: the ledger's header table
([Ledger shape](#ledger-shape-one-header-table-agreed-19-nov-2026),
[Groceries and funds](#groceries-and-funds-agreed-14-dec-2026)). Only
`confirmed` rows count. Never updated except its decision; every confirm,
reject, withdraw, edit of a waiting entry and delete is in `change_log`
(`entity = entry`). Built up over the
Phase 4 groups: group 2 creates it for `grocery`; group 4 adds
`shared_from`, `fund_id`, `holder_id` and `fund_in`; group 5 adds `give`,
`handover` and `given`; group 6 adds `to_fund_id`; group 9 adds `deleted`,
`delete_reason` and `delete_note`; group 15 adds `member_confirmed_at`.
[Phase 5](#entry-phase-5-changes-phase-5-built) adds bills, returns,
corrections and refunds, and changes some of the constraints below.

| Column              | Type          | Null | Default            | Constraint                                                                                                                                                              | Group | Why                                                                                                      |
| ------------------- | ------------- | ---- | ------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----- | -------------------------------------------------------------------------------------------------------- |
| id                  | uuid          | no   | sent by the client | PK                                                                                                                                                                      | 2     | A retried save reuses the id and never counts twice (NFR-08)                                             |
| home_id             | uuid          | no   | —                  | FK `home`                                                                                                                                                               | 2     | Tenant                                                                                                   |
| kind                | text          | no   | —                  | CHECK from `EntryKind`: `grocery` (2), `fund_in` (4), `give`, `handover` (5)                                                                                            | 2     | One table for every money event                                                                          |
| occurred_on         | date          | no   | —                  | —                                                                                                                                                                       | 2     | The day bought, paid or handed over; its month is the month it counts in                                 |
| amount              | numeric(12,2) | no   | —                  | CHECK `amount > 0`                                                                                                                                                      | 2     | The whole amount; the cost per meal uses all of it (FR-98)                                               |
| pocket_part         | numeric(12,2) | no   | —                  | CHECK `pocket_part >= 0 AND pocket_part <= amount`                                                                                                                      | 2     | The member's own money, credited to them (BR-6); shared part = `amount − pocket_part`                    |
| shared_from         | text          | yes  | —                  | CHECK from `SharedFrom` (`held` (4), `given` (5)); CHECK `(shared_from IS NULL) = (pocket_part = amount)`                                                               | 4     | Which cash of the person spending it: the fund cash they hold, or money given to them                    |
| fund_id             | uuid          | yes  | —                  | FK `fund`; CHECK `(fund_id IS NULL) = (shared_from IS NULL)` for `grocery`; not null for the other kinds                                                                | 4     | Which fund's cash moved                                                                                  |
| to_fund_id          | uuid          | yes  | —                  | FK `fund`; CHECK `to_fund_id <> fund_id`, `handover` only                                                                                                               | 6     | Moving cash between the two funds (FR-105)                                                               |
| member_id           | uuid          | no   | —                  | FK `membership`                                                                                                                                                         | 2     | Whose entry: the buyer, the payer in, the shopper given money, the giver of a handover                   |
| holder_id           | uuid          | yes  | —                  | FK `membership`; not null for `fund_in`, `give`, `handover`; CHECK `holder_id <> member_id` for `give` and `handover` (group 6: unless `to_fund_id` is set)             | 4     | The other side: who received money put in, who gave grocery money, who receives a handover               |
| note                | text          | yes  | —                  | CHECK 1–200 characters after trim                                                                                                                                       | 2     | Groceries' items (required by the API for `grocery`); a note on the others                               |
| receipt_id          | uuid          | yes  | —                  | FK `attachment`, UNIQUE; CHECK not null for `grocery` and `fund_in`                                                                                                     | 2     | FR-74; optional proof on a handover                                                                      |
| status              | text          | no   | —                  | CHECK from `EntryStatus` (`waiting`, `confirmed`, `rejected`, `withdrawn`; `deleted` group 9)                                                                           | 2     | Only `confirmed` counts (FR-75)                                                                          |
| created_by          | uuid          | no   | —                  | FK `membership`                                                                                                                                                         | 2     | Who entered it decides who confirms it (FR-75)                                                           |
| decided_by          | uuid          | yes  | —                  | FK `membership`                                                                                                                                                         | 2     | Who confirmed, rejected or withdrew it; null when saved confirmed                                        |
| decided_at          | timestamptz   | yes  | —                  | CHECK `(decided_by IS NULL) = (decided_at IS NULL)`                                                                                                                     | 2     | When                                                                                                     |
| reject_reason       | text          | yes  | —                  | CHECK from `RejectReason` (`amount_mismatch`, `receipt_unclear`, `not_received`, `wrong_purpose`, `other`); CHECK `(status = 'rejected') = (reject_reason IS NOT NULL)` | 2     | FR-91                                                                                                    |
| reject_note         | text          | yes  | —                  | CHECK 1–200 characters after trim                                                                                                                                       | 2     | FR-91's optional note                                                                                    |
| delete_reason       | text          | yes  | —                  | CHECK from `DeleteReason` (`entered_twice`, `wrong_amount`, `wrong_date`, `other`); CHECK `(status = 'deleted') = (delete_reason IS NOT NULL)`                          | 9     | FR-96: a delete needs a reason                                                                           |
| delete_note         | text          | yes  | —                  | CHECK 1–200 characters after trim                                                                                                                                       | 9     | The delete's optional note                                                                               |
| member_confirmed_at | timestamptz   | yes  | —                  | CHECK `member_confirmed_at IS NULL OR kind = 'fund_in'`                                                                                                                 | 15    | When the member confirmed money put in that someone else recorded for them; the holder confirms after it |

| Index                                                          | Serves                                                               |
| -------------------------------------------------------------- | -------------------------------------------------------------------- |
| `entry(home_id, kind, occurred_on) WHERE status = 'confirmed'` | The cost per meal: a month's confirmed groceries; the Expenses total |
| `entry(home_id, fund_id)`                                      | Cash per holder, the Funds page, the spending caps (group 4)         |
| `entry(home_id) WHERE status = 'waiting'`                      | Needs you and the Waiting rows                                       |
| `entry(home_id, member_id, occurred_on)`                       | A member's own entries; the removal check                            |

#### entry: Phase 5 changes _(Phase 5, built)_

From [Bills, payments, returns and corrections](#bills-payments-returns-and-corrections-agreed-22-dec-2026).
`kind` gains `bill` (group 3), `return` (group 6) and `refund` (group 8);
`status` gains `replaced` (group 7). Existing rows are unchanged; the new
columns are null on them.

| Column             | Type          | Null | Default | Constraint                                                                                                                          | Group | Why                                                                                                     |
| ------------------ | ------------- | ---- | ------- | ----------------------------------------------------------------------------------------------------------------------------------- | ----- | ------------------------------------------------------------------------------------------------------- |
| paid_for           | text          | yes  | —       | CHECK from `PaidFor` (`rent`, `prepaid`, `postpaid`, `general`); CHECK `paid_for IS NULL OR kind = 'fund_in'`                       | 2     | A payment into the home fund's purpose; the service requires it there                                   |
| method             | text          | yes  | —       | CHECK from `PaymentMethod` (`cash`, `bkash`, `nagad`, `bank`); CHECK `method IS NULL OR kind IN ('fund_in', 'refund')` (8)          | 2     | FR-16; required by the API for new payments in and refunds                                              |
| transaction_ref    | text          | yes  | —       | CHECK 1–40 characters after trim; CHECK `transaction_ref IS NULL OR method IS NOT NULL`                                             | 2     | "TrxID 8K2Q…"                                                                                           |
| bill_category_id   | uuid          | yes  | —       | FK `bill_category`; CHECK `(kind = 'bill') = (bill_category_id IS NOT NULL)`                                                        | 3     | Which bill was paid                                                                                     |
| bill_id            | uuid          | yes  | —       | FK `bill`; CHECK `bill_id IS NULL OR kind = 'bill'` (group 4: `OR kind = 'give'`)                                                   | 3     | The owed bill this pays, or the bill money was given for                                                |
| paid_to_contact_id | uuid          | yes  | —       | FK `contact`; CHECK `paid_to_contact_id IS NULL OR kind IN ('bill', 'grocery')` _(groceries since group 16)_                        | 3     | FR-111: whom it was paid to; past payments never change                                                 |
| original_id        | uuid          | yes  | —       | FK `entry`; CHECK `kind <> 'return' OR original_id IS NOT NULL`                                                                     | 6     | The chain's first entry, for a return (6) or a correction (7)                                           |
| returned           | numeric(12,2) | yes  | —       | CHECK `(kind = 'return') = (returned IS NOT NULL)`, `returned > 0`                                                                  | 6     | Value given back to the shop                                                                            |
| taken              | numeric(12,2) | yes  | —       | CHECK `(kind = 'return') = (taken IS NOT NULL)`, `taken >= 0`, `amount = returned - taken`                                          | 6     | Value taken instead; `amount` is the money back                                                         |
| taken_receipt_id   | uuid          | yes  | —       | FK `attachment`, UNIQUE; CHECK `(kind = 'return' AND taken > 0) = (taken_receipt_id IS NOT NULL)`                                   | 6     | The receipt for what was taken instead                                                                  |
| return_reason      | text          | yes  | —       | CHECK from `ReturnReason` (`not_needed`, `wrong_item`, `damaged`, `other`); CHECK `(kind = 'return') = (return_reason IS NOT NULL)` | 6     | The design's reasons                                                                                    |
| split_id           | uuid          | yes  | —       | FK `entry`; CHECK `split_id IS NULL OR kind IN ('grocery', 'bill')`                                                                 | 25    | The first part's id, on every part of an expense paid by several people or sources; null = not in parts |

Changed constraints:

- `amount`: `amount > 0 OR (kind = 'return' AND amount >= 0)` (6).
- `receipt`: required for `grocery`, `fund_in`, `bill` (3), `return` (6)
  and `refund` (8).
- `holder`: none for `grocery`, `bill` and `return`; required for the
  others. `two_people` covers `refund` (8).
- `fund`: `grocery`, `bill` and `return` name a fund exactly when they have
  a shared part; the others always do.
- `receipt_id`'s UNIQUE becomes a partial unique index
  `WHERE original_id IS NULL OR kind = 'return'` (7): a correction may keep
  the receipt of the version it replaces. Since group 25 the predicate has `AND (split_id IS NULL OR split_id = id)`, so only an expense's first
  part claims the receipt its parts share.

| Index                                                                                    | Serves                                                    |
| ---------------------------------------------------------------------------------------- | --------------------------------------------------------- |
| `entry(bill_id) WHERE bill_id IS NOT NULL` (3)                                           | What is paid of each bill; Bills to pay; the bill cap     |
| `entry(original_id) WHERE original_id IS NOT NULL` (6)                                   | An entry's returns and versions; the "left to return" cap |
| `(COALESCE(original_id, id)) WHERE kind <> 'return' AND status = 'confirmed'` UNIQUE (7) | Only one version of an entry counts                       |
| `entry(original_id) WHERE kind <> 'return' AND status = 'waiting'` UNIQUE (7)            | One waiting correction per entry                          |
| `entry(home_id, occurred_on, created_at, id)` (14)                                       | A page of a month's entries, latest first                 |
| `entry(split_id) WHERE split_id IS NOT NULL` (25)                                        | An expense's parts                                        |

### bill _(Phase 5, built)_

A bill the home owes before it is paid
([Bills, payments, returns and corrections](#bills-payments-returns-and-corrections-agreed-22-dec-2026)).
Bills paid on the spot are `entry` rows of kind `bill`, with no `bill` row.
Edited in place and removed with `removed_at`; every change is in
`change_log` (`entity = bill`). Group 3 migration.

| Column             | Type          | Null | Default | Constraint                          | Why                                                |
| ------------------ | ------------- | ---- | ------- | ----------------------------------- | -------------------------------------------------- |
| id                 | uuid          | no   | UUIDv7  | PK; sent by the client              | A retried save is saved once (NFR-08)              |
| home_id            | uuid          | no   | —       | FK `home`                           | Tenant                                             |
| bill_category_id   | uuid          | no   | —       | FK `bill_category`                  | Cook, Service charge, Landlord rent…               |
| month              | date          | no   | —       | CHECK `EXTRACT(DAY FROM month) = 1` | The month it is charged in (Phase 6's statement)   |
| amount             | numeric(12,2) | no   | —       | CHECK `amount > 0`                  | What the home owes                                 |
| due_on             | date          | yes  | —       | —                                   | "Due 5 Nov"                                        |
| note               | text          | yes  | —       | CHECK 1–200 characters after trim   | "October salary"                                   |
| paid_to_contact_id | uuid          | yes  | —       | FK `contact`                        | Whom it is owed to; null is no one _(group 16)_    |
| created_by         | uuid          | no   | —       | FK `membership`                     | Who added it                                       |
| removed_at         | timestamptz   | yes  | —       | —                                   | Added by mistake; only while nothing is paid on it |

| Index                                           | Serves                                                                      |
| ----------------------------------------------- | --------------------------------------------------------------------------- |
| `bill(home_id, month) WHERE removed_at IS NULL` | Bills to pay and Expenses → Bills for a month; earlier months' unpaid bills |

#### entry and bill: Phase 6 changes _(Phase 6, planned)_

From [Statement, month close and charges](#statement-month-close-and-charges-agreed-31-dec-2026);
group 6 migration. Existing rows are unchanged.

- `entry.kind` gains `opening`: cash someone held, or was given, before the
  home's first month. It names `fund_id`, `member_id` (who has it) and
  `shared_from` (`held` or `given`), with `pocket_part` 0, no `holder_id` and no
  receipt; `occurred_on` is the day before the first month, so no list shows it.
  The `holder` CHECK counts it among the kinds with none.
- `bill.estimated` (boolean, not null, default false): its month was closed, or
  its starting balance entered, before the real bill came.

### closed_month _(Phase 6, planned)_

A month that is closed (FR-25, FR-89). No row: it is open. Never deleted. The
month before the home's first holds the starting balances (FR-24). Group 6
migration.

| Column    | Type        | Null | Default | Constraint             | Why           |
| --------- | ----------- | ---- | ------- | ---------------------- | ------------- |
| id        | uuid        | no   | UUIDv7  | PK                     | Convention    |
| home_id   | uuid        | no   | —       | FK `home`              | Tenant        |
| month     | date        | no   | —       | CHECK day of month = 1 | Which month   |
| closed_by | uuid        | no   | —       | FK `membership`        | Who closed it |
| closed_at | timestamptz | no   | —       | —                      | When          |

| Index                                 | Serves                                                   |
| ------------------------------------- | -------------------------------------------------------- |
| `closed_month(home_id, month)` UNIQUE | Is this month closed, on every save; a month closes once |

### statement_line _(Phase 6, planned)_

One member's figures for a closed month (FR-20, FR-25). Group 6 migration.

| Column          | Type          | Null | Default | Constraint                                                                                     | Why                                                  |
| --------------- | ------------- | ---- | ------- | ---------------------------------------------------------------------------------------------- | ---------------------------------------------------- |
| id              | uuid          | no   | UUIDv7  | PK                                                                                             | Convention                                           |
| home_id         | uuid          | no   | —       | FK `home`                                                                                      | Tenant                                               |
| closed_month_id | uuid          | no   | —       | FK `closed_month`                                                                              | Which month                                          |
| membership_id   | uuid          | no   | —       | FK `membership`                                                                                | Whose                                                |
| meals           | numeric(9,3)  | no   | 0       | CHECK `meals >= 0`                                                                             | Billable meals; half meals × a weight of 2 decimals  |
| meal_cost       | numeric(12,2) | no   | 0       | CHECK `>= 0`                                                                                   | BR-2                                                 |
| prepaid         | numeric(12,2) | no   | 0       | CHECK `>= 0`                                                                                   | BR-4, the Other group included                       |
| postpaid        | numeric(12,2) | no   | 0       | CHECK `>= 0`                                                                                   | BR-4                                                 |
| rent            | numeric(12,2) | no   | 0       | CHECK `>= 0`                                                                                   | BR-3, a share of a rent gap included                 |
| opening         | numeric(12,2) | no   | 0       | —                                                                                              | From the month before: + credit, − due               |
| adjusted        | numeric(12,2) | no   | 0       | —                                                                                              | The adjustments that count in this month             |
| paid            | numeric(12,2) | no   | 0       | CHECK `>= 0`                                                                                   | BR-6, without the opening credit                     |
| refunded        | numeric(12,2) | no   | 0       | CHECK `>= 0`                                                                                   | BR-7                                                 |
| balance         | numeric(12,2) | no   | —       | CHECK `balance = opening + adjusted + paid - refunded - meal_cost - prepaid - postpaid - rent` | The line adds up; corrected with its figures         |
| carried         | numeric(12,2) | no   | —       | —                                                                                              | The balance at the close, the next month's `opening` |

| Index                                                   | Serves                                    |
| ------------------------------------------------------- | ----------------------------------------- |
| `statement_line(closed_month_id, membership_id)` UNIQUE | A closed month's statement; one line each |
| `statement_line(home_id, membership_id)`                | A member's past bills                     |

### carried_cash _(Phase 6, planned)_

Who held a fund's cash when a month closed (FR-99): proof, read by no
calculation. Group 6 migration.

| Column          | Type          | Null | Default | Constraint                                | Why                                      |
| --------------- | ------------- | ---- | ------- | ----------------------------------------- | ---------------------------------------- |
| id              | uuid          | no   | UUIDv7  | PK                                        | Convention                               |
| home_id         | uuid          | no   | —       | FK `home`                                 | Tenant                                   |
| closed_month_id | uuid          | no   | —       | FK `closed_month`                         | Which close                              |
| fund_id         | uuid          | no   | —       | FK `fund`                                 | Which fund                               |
| membership_id   | uuid          | no   | —       | FK `membership`                           | Who had it                               |
| source          | text          | no   | —       | CHECK from `SharedFrom` (`held`, `given`) | A holder's cash, or money with a shopper |
| amount          | numeric(12,2) | no   | —       | CHECK `amount > 0`                        | How much; ৳0 has no row                  |

| Index                                                                  | Serves                  |
| ---------------------------------------------------------------------- | ----------------------- |
| `carried_cash(closed_month_id, fund_id, membership_id, source)` UNIQUE | Previous month balances |

### adjustment _(Phase 6, planned)_

One member's difference from a correction of a closed month (FR-90, BR-22).
Never changed. Group 9 migration.

| Column          | Type          | Null | Default | Constraint                                      | Why                                  |
| --------------- | ------------- | ---- | ------- | ----------------------------------------------- | ------------------------------------ |
| id              | uuid          | no   | UUIDv7  | PK                                              | Convention                           |
| home_id         | uuid          | no   | —       | FK `home`                                       | Tenant                               |
| closed_month_id | uuid          | no   | —       | FK `closed_month`                               | The month corrected                  |
| membership_id   | uuid          | no   | —       | FK `membership`                                 | Whose share                          |
| month           | date          | no   | —       | CHECK day of month = 1                          | The open month it counts in          |
| amount          | numeric(12,2) | no   | —       | CHECK `amount <> 0`                             | + credit, − due                      |
| bill_id         | uuid          | yes  | —       | FK `bill`                                       | "November cook adjustment"           |
| entry_id        | uuid          | yes  | —       | FK `entry`; CHECK exactly one of the two is set | "October correction"                 |
| created_by      | uuid          | no   | —       | FK `membership`                                 | Who confirmed or made the correction |

| Index                                        | Serves                            |
| -------------------------------------------- | --------------------------------- |
| `adjustment(home_id, month)`                 | The adjustment lines of a month   |
| `adjustment(closed_month_id, membership_id)` | `balance = carried + adjustments` |

### bill_estimate _(Phase 6, planned)_

A bill type's estimate for one month, instead of its default (FR-100). Group 5
migration.

| Column           | Type          | Null | Default | Constraint             | Why                              |
| ---------------- | ------------- | ---- | ------- | ---------------------- | -------------------------------- |
| id               | uuid          | no   | UUIDv7  | PK                     | Convention                       |
| home_id          | uuid          | no   | —       | FK `home`              | Tenant                           |
| bill_category_id | uuid          | no   | —       | FK `bill_category`     | Which bill type                  |
| month            | date          | no   | —       | CHECK day of month = 1 | Which month                      |
| amount           | numeric(12,2) | yes  | —       | CHECK `amount > 0`     | Null: no estimate for this month |

| Index                                           | Serves                                          |
| ----------------------------------------------- | ----------------------------------------------- |
| `bill_estimate(bill_category_id, month)` UNIQUE | The estimate of a month; one per bill and month |
| `bill_estimate(home_id, month)`                 | To pay and the statement of a month             |

### charge_override _(Phase 6, planned)_

What one member pays for one bill type instead of the usual share (FR-06, FR-50,
BR-3, BR-4). Group 10 migration; `rent_revision_id` in group 11.

| Column           | Type          | Null | Default | Constraint                                                                                 | Why                                               |
| ---------------- | ------------- | ---- | ------- | ------------------------------------------------------------------------------------------ | ------------------------------------------------- |
| id               | uuid          | no   | UUIDv7  | PK                                                                                         | Convention                                        |
| home_id          | uuid          | no   | —       | FK `home`                                                                                  | Tenant                                            |
| membership_id    | uuid          | no   | —       | FK `membership`                                                                            | Who                                               |
| bill_category_id | uuid          | no   | —       | FK `bill_category`                                                                         | Which bill type; Landlord rent for their own rent |
| starts_on        | date          | no   | —       | CHECK day of month = 1                                                                     | From this month                                   |
| ends_on          | date          | yes  | —       | CHECK `ends_on >= starts_on`                                                               | The first month without it; null: runs on         |
| amount           | numeric(12,2) | yes  | —       | CHECK `amount >= 0`; CHECK `(amount IS NULL) = by_days`                                    | The fixed amount                                  |
| by_days          | boolean       | no   | false   | CHECK `NOT by_days OR ends_on IS NOT DISTINCT FROM` the 1st of the month after `starts_on` | Rent for the days stayed, exactly one month       |
| rent_revision_id | uuid          | yes  | —       | FK `rent_revision`                                                                         | Set when Change rent wrote it _(group 11)_        |
| reason           | text          | no   | —       | CHECK 1–200 characters after trim                                                          | Shown to the member                               |
| created_by       | uuid          | no   | —       | FK `membership`                                                                            | Who set it                                        |

| Index                                                                           | Serves                                   |
| ------------------------------------------------------------------------------- | ---------------------------------------- |
| `charge_override(membership_id, bill_category_id) WHERE ends_on IS NULL` UNIQUE | One running row per member and bill type |
| `charge_override(home_id, starts_on)`                                           | The overrides of a month                 |

Rows of one member and bill type don't overlap, checked in the service under the
member's row lock; a row by days may lie over their own rent, whose amount it
then uses. One replaced before it starts ends on the day it starts, as
`expense_share`.

### rent_revision _(Phase 6, planned)_

One rent change (FR-48 to FR-55). It writes the `home_rent`, `room_rent` or
`charge_override` rows that name it. One that hasn't started can be removed: its
rows and it are deleted, kept in `change_log`, as Phase 2's. Group 11 migration.

| Column     | Type          | Null | Default | Constraint                                                                                                      | Why                                       |
| ---------- | ------------- | ---- | ------- | --------------------------------------------------------------------------------------------------------------- | ----------------------------------------- |
| id         | uuid          | no   | UUIDv7  | PK                                                                                                              | Convention                                |
| home_id    | uuid          | no   | —       | FK `home`                                                                                                       | Tenant                                    |
| scope      | text          | no   | —       | CHECK from `RentScope` (`home`, `room`, `member`)                                                               | What it changes                           |
| starts_on  | date          | no   | —       | CHECK day of month = 1                                                                                          | From which month                          |
| change     | numeric(12,2) | no   | —       | CHECK `change <> 0`                                                                                             | How much the rent goes up or down         |
| split      | text          | yes  | —       | CHECK from `RentSplit`; CHECK null unless `scope = 'home'`                                                      | BR-19; null under Everyone equally        |
| gap_policy | text          | yes  | —       | CHECK in (`split_equally`, `split_by_rent_share`, `home_fund`); CHECK `(scope = 'home') = (gap_policy IS NULL)` | BR-20: who covers the difference it makes |
| reason     | text          | no   | —       | CHECK 1–200 characters after trim                                                                               | FR-48                                     |
| created_by | uuid          | no   | —       | FK `membership`                                                                                                 | Who changed it                            |

| Index                               | Serves                                     |
| ----------------------------------- | ------------------------------------------ |
| `rent_revision(home_id, starts_on)` | Rent history; the gaps in force in a month |

## Change log

| Phase                     | Change                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Design (17 Nov 2026)      | Money storage decided as a ledger; returns and corrections are linked entries                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| Design (17 Nov 2026)      | Funds are rows; fund cash is tracked per holder; fund keeper is chosen per fund                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| Design (19 Nov 2026)      | Meal sessions are rows with a weight; own and guest meals stored apart; home guests and confirmation per session day                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| Design (19 Nov 2026)      | One contact table with phones and emails as rows; one attachment table; payee per bill category; fund kind added                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| Design (19 Nov 2026)      | Domain sketch agreed for all phases; ledger is one header table with detail tables; person and membership split                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| Design (19 Nov 2026)      | UUIDv7 keys (`uuid-utils`), text + `CHECK` value sets, singular table names, effective-dated rows plus one change log                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| Phase 0                   | UUIDv7 keys from the standard library's `uuid.uuid7()` (Python 3.14), replacing the planned `uuid-utils` package                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| Phase 0                   | No tables; Alembic set up with no revisions, the test database built with `alembic upgrade head`; first table in Phase 1                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| Phase 1 (21 Nov 2026)     | Planned `person`, `home`, `membership`, `membership_period`, `change_log`; name on `membership`; stays as periods; sessions in Redis                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| Phase 1 (21 Nov 2026)     | Actor columns `created_by` / `changed_by` (no `_id`), no `updated_by`; files in private S3 via presigned POST and GET, linked by FK columns and link tables                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| Phase 1 (built)           | Built in `e56c6933166b_sign_up`, `d0fcb4a7b7ad_add_members` and `2b0784c0023a_member_status`; constraint names follow the naming convention (`uq_`, `ck_`, `ix_`); the `membership_period(home_id, membership_id, starts_on)` index waits for its first query                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| Phase 1 (21 Nov 2026)     | Phase 1b planned: a person in several homes replaces "one active home per person" (FR-85), after the security review                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| Phase 1b (22 Nov 2026)    | Planned: drop the unique index on active `membership(person_id)`, add a plain one; the current home travels per request in `X-Colivo-Home`, sessions unchanged. Settles the open question on several homes                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| Phase 1b (built)          | Built in `a8f729dfae84_several_homes`: `uq_membership_active_person_id` dropped, `ix_membership_active_person_id` (partial, not unique) added; Phase 1 data migrates unchanged                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| Phase 1c (23 Nov 2026)    | Planned: a person may have a phone and an email, each added or changed with a code; `ix_membership_person_id` replaces `ix_membership_active_person_id`; change codes and `person_sessions` in Redis; one `change_log` row per home for a log-in change                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| Phase 1c (built)          | Built in `1c59687c8639_change_contact`: `ix_membership_active_person_id` dropped, `ix_membership_person_id` added; Redis keys `otp:change:{person_id}:{contact}` (with `:wrong:`, `:lock:`, `:old:`) and `person_sessions:{person_id}`; Phase 1b data migrates unchanged                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| Phase 2 (23 Nov 2026)     | Planned: `room`, `room_rent`, `room_assignment`, `home_rules_version` (group 2); `home.address`, `home.lease_started_on`, `home_rent`, `contact`, `contact_method` (group 3); `bill_category` with Household and Landlord rent on every home (group 4); `attachment`, `id_document`, `contact_document`, `home_photo` and `photo_id` on `membership`, `contact`, `room` (group 5); `change_log` gains six entity values. Rent as rows from a month, Each pays by people, rules versions from a date; the deposit and notice snapshot waits for Phase 7                                                                                                                                                                                                                                                       |
| Phase 2 (25 Nov 2026)     | Planned: `home_rules_version.rent_basis` (`by_room`, `equal`), existing rows `by_room` (group 7); a month uses the version in force on its 1st. Rejected: a column on `home`, reusing `rent_split`, a separate "from" date                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| Phase 2 (2 Dec 2026)      | Planned (group 12): `home_rent.reason`; new `home_rent_basis`, filled from `home_rules_version.rent_basis`, which is dropped; `home.area` dropped, copied into an empty `address`. Rejected: a "starts from" date on `home_rules_version` (two saves on one day update one row, so the earlier way would be lost)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| Phase 2 (3 Dec 2026)      | Planned (group 15): new `room_photo` (several photos per room); `room.photo_id` dropped, its photo moved. Rejected: a `room_id` on `home_photo` (two things with different rules)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| Phase 2 (3 Dec 2026)      | Planned (group 16): new `expense_share`; `room_assignment` rows start and end on a month's 1st, next month's being a plan. Rejected: a yes or no on `membership`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| Phase 2 (built)           | Built in `93bd0ab9c896_rooms_and_rules`, `c596cd206ce3_contacts`, `245a408a5cf7_bill_categories`, `d90e3c8286f3_files`, `e2cfcde7282e_contact_files`, `b907ef5b7866_rent_basis`, `55f4a30f315e_rent_changes`, `6d1f0c7a92be_room_photos` and `b3e8d15f40c7_expense_share`, matching the tables above; optional text columns are CHECK 1–N characters after trim (empty is stored as null); every home gets Household and Landlord rent, and Phase 1c data migrates unchanged                                                                                                                                                                                                                                                                                                                                 |
| Phase 3 (6 Dec 2026)      | Planned: `meal_session` and `meal_entry` (group 2), `meal_session_day` and `meal_session_weight` (group 4); `change_log` gains `meal_session`, `meal_entry`, `meal_session_day`. Settles the open question: weights are rows from a month. Sessions are fixed kinds; every meal change is logged; no `month` table yet                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| Phase 3 (7 Dec 2026)      | Planned (second Gate 0, groups 6–11): `meal_session.closes_at` and weights above 0 to 10 (6); own meals up to 10 (7); a confirmation undone before the closing time (8); `meal_change_request` and `meal_entry.sure_at` (9); `meal_default` and `membership.uses_home_meal_default`, defaults written as entries at confirm (10); `meal_session.name`, `sort_order`, `removed_at` replacing `kind` (11). Rejected: defaults with start dates, opting out with 0 defaults                                                                                                                                                                                                                                                                                                                                     |
| Phase 3 (8 Dec 2026)      | Planned (third Gate 0, groups 12–14): no new column; the answer is `sure_at` plus the count, Plan days writes one entry per date and session, undo deletes the entry, the home default of 1 is written as rows. Rejected: an `answer` column, a plan row read live                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| Phase 3 (built)           | Built in `02f87232b295_meal_entries`, `7c4e1a9d2b60_meal_confirmation`, `f19362aee933_session_closing_times`, `7cf1b0626e3e_own_meals`, `4698c40276c5_meal_change_requests`, `5f9314dc74e7_meal_defaults`, `2209e1080a39_own_sessions` and `30cd954ee225_home_default_one`, matching the tables above; `change_log` gains five entity values; Phase 2 data migrates with the starting sessions, weights and defaults                                                                                                                                                                                                                                                                                                                                                                                         |
| Phase 3b (10–11 Dec 2026) | Built: no new table or column. Stays corrected in place; undo a leaving joins two stays into one row (the later deleted, kept in `change_log`); meals follow a corrected stay: the days added take the meals entered (an entry for every day before today and session that is on, 0 included; changed on 11 Dec 2026 from defaults on confirmed days), entries removed and pending requests declined on removed days; Deactivate from a past day removes later meals too; the `membership_period(home_id, membership_id, starts_on)` index built (`4d733c08d8b1`). Open question added: a correction reaching into a closed month (Phase 6)                                                                                                                                                                  |
| Phase 3c (11 Dec 2026)    | Planned: new `absence` (group 2: `approved`, `cancelled`; group 4: `pending`, `declined`, `decided_by`, `decided_at`); `change_log` gains `absence`. Meals written as entries (own 0, Not eating) with one guard on defaults; requests are pending rows; cancelling keeps the row. Rejected: away days read live in every meal query, an `absence_request` table, deleting cancelled rows                                                                                                                                                                                                                                                                                                                                                                                                                    |
| Phase 3c (built)          | Built in `ef55b0af52de_away_days` (`absence` with `approved`, `cancelled`; `ix_absence_home_id_last_day` partial on approved, `ix_absence_membership_id_first_day`; `change_log` gains `absence`) and `d302aecf25f0_away_requests` (`pending`, `declined`, `decided_by`, `decided_at`, `ck_absence_decided`, `ix_absence_home_id_pending`), matching the table above; Phase 3b data migrates unchanged. Group 6 (Home's away line and buttons) added no column                                                                                                                                                                                                                                                                                                                                               |
| Phase 4 (14 Dec 2026)     | Planned: new `entry` (group 2: `grocery`; group 4: `shared_from`, `fund_id`, `holder_id`, `fund_in`; group 5: `give`, `handover`, `given`; group 6: `to_fund_id`), `fund` and `fund_keeper` (group 3, with two funds for every existing home); `attachment.purpose` gains `receipt`; `change_log` gains `entry` and `fund_keeper`. Entry ids sent by the client; items in `entry.note`; the receipt as `entry.receipt_id`; the cap under a lock on the spender's row; the month from `occurred_on`. Rejected: `entry_grocery` and `entry_attachment` now, a cached `holder_cash`, a `month_start` column                                                                                                                                                                                                     |
| Phase 4 (16 Dec 2026)     | Planned (second Gate 0, groups 8–9, after the group 2 manual check): new `entry_item` (priced items, the amount their sum); `entry.status` gains `deleted`, with `delete_reason` and `delete_note`; a waiting entry is edited in place, its old values in `change_log`. Rejected: a JSON items column, a hard delete, a cancelling entry                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| Phase 4 (21 Dec 2026)     | Planned (third Gate 0, group 15, after the user's check of the funds): `entry.member_confirmed_at`, filled with `created_at` for money put in already waiting that someone else recorded; a `give` is saved `waiting`. Rejected: a status `waiting_member`, a confirmations table                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| Phase 4 (built)           | Built in `26ae41022968_groceries` (`entry` for `grocery`, `receipt`, `change_log` gains `entry`), `7227775558b6_funds` (`fund`, `fund_keeper`, both funds for every home, `change_log` gains `fund_keeper`), `c925e91ce785_fund_cash`, `d050f41166c7_given_money`, `b8c2e8f05c40_handovers`, `3a7e91c4d2b8_entry_items`, `9c4f2e7a1b35_entry_delete` and `5b1e8d3f6a72_member_confirms`, matching the tables above. Phase 3c data migrates unchanged (checked 22 Dec 2026 on a copy of the development database: 27 tables, 488 homes)                                                                                                                                                                                                                                                                       |
| Phase 5 (22 Dec 2026)     | Planned: new `bill` (group 3); `entry` gains `paid_for`, `method`, `transaction_ref` (group 2), kind `bill` with `bill_category_id`, `bill_id`, `paid_to_contact_id` (group 3), `bill_id` on `give` (group 4), kind `return` with `original_id`, `returned`, `taken`, `taken_receipt_id`, `return_reason` (group 6), status `replaced` with one counting version and one waiting correction per chain and a partial unique `receipt_id` (group 7), kind `refund` (group 8); `change_log` gains `bill`. Corrections are versions; payments in are `fund_in`; kind-specific columns on `entry`; bills paid on the spot have no `bill` row. Settles the ledger's link column (`original_id`). Rejected: corrections in place, delta entries, a `payment` kind, detail tables, a `bill` row for every bill entry |
| Phase 5 (built)           | Built in `f281df520585_payments` (`paid_for`, `method`, `transaction_ref`), `55b7f0d4aab5_bills` (`bill`, kind `bill`, `change_log` gains `bill`), `6855d116d29c_bill_money` (`bill_id` on `give`), `a3c9e2f1b7d4_returns`, `7110b2665a71_corrections` and `c4d81f0a9e52_refunds`, matching the tables above. Phase 4 data migrates unchanged (checked 24 Dec 2026 on a copy of the development database: 97 entries, 17 items, 1,024 funds, 13 fund keepers)                                                                                                                                                                                                                                                                                                                                                |
| Phase 5 (24 Dec 2026)     | Planned (groups 10 and 11, Expenses and Funds): no new table, column or migration; `entry_item` also on bills paid on the spot, `entry.note` on general payments and on money given from the home fund, one-off bills under Household. Rejected: a bill with no category, a `bill` row for money given for a one-off bill                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| Phase 5 (27 Dec 2026)     | Built (groups 10 and 11) as planned, with no migration. A new bill saved with a bill paid, a bill owed or money given is an ordinary `bill_category` row, written in the same transaction as the entry                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| Phase 5 (28 Dec 2026)     | Planned (group 14, a long month in pages): index `entry(home_id, occurred_on, created_at, id)`; no table or column changes. Rejected: page numbers (no index helps far pages), an index per filter (a month's rows are few once found)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| Phase 5 (28 Dec 2026)     | Planned (group 16, Paid to on every expense): `bill` gains `paid_to_contact_id`, filled from its category; `entry.paid_to_contact_id` allowed on groceries. Rejected: the payee as plain text, null on a bill meaning the category's contact                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| Phase 5 (30 Dec 2026)     | Planned (group 21, new funds): `fund` gains `name` and `closed_at`, both for `custom` only, and a unique index on the open funds' names; `change_log` gains `fund`. Groups 19 and 20 change nothing. Rejected: names stored for the two starting funds, a table for custom funds, deleting a fund                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| Phase 5 (30 Dec 2026)     | Planned (group 23, money from any fund): no new table, column or migration; any fund gives for and pays any expense, and money given is counted per fund, not per purpose. A closed fund's entries can't be returned, deleted or corrected. Group 22 changes nothing. Rejected: a balance of money given per purpose                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| Phase 5 (31 Dec 2026)     | Planned (group 25, an expense paid by several people): `entry` gains `split_id`, for groceries and bills; the unique `receipt_id` index lets an expense's parts share one receipt; new index `entry(split_id)`; priced items of such an expense add up to its total, not to their entry's amount. Group 24 changes nothing. Rejected: a table `expense_split`, a table of payers inside an entry                                                                                                                                                                                                                                                                                                                                                                                                             |
| Phase 5 (31 Dec 2026)     | Built (groups 12 to 25) in `d2a7c3f48b16_entry_pages` (group 14's index), `e81b5c27d940_paid_to`, `a94e6d2c70f3_new_funds` and `c7f2a9d4e156_split_payments`, matching the tables above; groups 12, 13, 15, 17 to 20 and 22 to 24 needed none. Checked again on a copy of the development database: taken down to Phase 4 and back up, its 275 entries, 59 items, 1,326 funds and 34 fund keepers are unchanged. Going down deletes what the older tables can't hold: new funds and expenses in parts, with their history                                                                                                                                                                                                                                                                                    |
| Phase 6 (31 Dec 2026)     | Planned: new `bill_estimate` (group 5); `closed_month`, `statement_line`, `carried_cash`, `entry` kind `opening`, `bill.estimated` (group 6); `adjustment` (group 9); `charge_override` (group 10); `rent_revision` with its links on `home_rent`, `room_rent` and `charge_override` (group 11); `expense_share` for any bill type; `change_log` gains `bill_estimate`, `closed_month`, `statement_line`, `charge_override` and `rent_revision`. Settles three open questions: a carried bill is the same `bill` row, and stays and away days can't change in a closed month. Rejected: only the carried balance stored, unpaid bills copied each month, differences as entries, waiting entries moved to the next month, separate tables for deals and rents                                                |
