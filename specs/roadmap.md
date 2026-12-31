# Colivo — Roadmap

High-level implementation order. Phases are **vertical slices**: each ships one
usable, demoable piece end to end (data → API → UI). Keep every phase small.
Every phase follows the directory and naming rules in
[tech-stack.md → Project conventions](tech-stack.md#project-conventions), and
every phase's UI meets the
[responsive design standard](tech-stack.md#responsive-design).

**Build order:** backend and web are built together, one feature at a time.
The mobile app comes after web v1 works and reuses the same API. Each phase is
tagged with the parts it touches: `[backend]`, `[web]`, `[mobile]`.

Screen designs: `colivo-design/web/` and `colivo-design/mobile/` (index in
`colivo-design/README.md`). Behaviour rules: `colivo-design/requirements.md`.

## Phase 0 — Project skeleton ✅ Complete

`[backend] [web] [infra]`

- Scaffold the monorepo: `backend/`, `web/`, `api/`, `infra/`, `docs/`. The
  backend follows the `fastapi-orm-scaffold` layout with uv, the web follows
  the `ember-scaffold` layout with pnpm (see
  [tech-stack.md → Project conventions](tech-stack.md#project-conventions)).
- Test setup for both parts as in [testing.md](testing.md): pytest with a
  rolled-back test database, QUnit + MSW, Playwright, and the root `Makefile`
  targets (`test-fast`, `test`, `lint`, `format-check`, `api-types`).
- Backend answers `GET /api/v1/health` with the database and Redis status,
  inside the
  [`StandardResponse` envelope](tech-stack.md#api-response-format).
- `api/openapi.json` is exported and the web's API types are generated from it.
- Web: the store is wired with the error, auth and envelope handlers; the
  Colivo design tokens are in `@theme`; the app shell renders.
- `docker compose up` starts PostgreSQL, Redis and the backend.
- Smoke end-to-end test: Playwright opens the web app against the running
  backend.
- CI runs lint, format check and tests for the backend and the web on every
  push.
- The mobile skeleton comes later, once its structure is decided
  ([tech-stack.md → Deferred decisions](tech-stack.md#deferred-decisions)).

## Phase 1 — Accounts and log-in ✅ Complete

`[backend] [web]`

After this phase, an owner can sign up, which creates a **home**, and anyone
added to it can log in.

### Sign-up and log-in

- Model **user**, **home** and **membership** (role per home).
- Sign-up with name and phone or email, a 6-digit code, then home name.
- Log-in with a one-time code; wrong code, expired code, lock after 5 tries.
- "Not added yet" when a phone or email belongs to no home.

### Members and roles

- Owner or manager adds a **member** by phone or email; they get an SMS or
  email.
- Roles: owner, manager, member; owner gives and removes the Manager role.
  Any number of managers. Fund keepers moved to Phase 4, where funds hold
  cash (decided in the Phase 1 spec).
- Deactivate and reactivate a member.
- New home shows the setup checklist and empty states.

## Phase 1b — A person in several homes ✅ Complete

`[backend] [web]`

After this phase, one person can be an active member of several homes at
once, and chooses which home to use after logging in (decided 21 Nov 2026,
after Phase 1's security review; replaces the MVP's one-active-home rule,
FR-85).

- Adding a phone or email that is already in **this** home is refused (409);
  one active in another home can be added.
- Sign-up and reactivation no longer refuse someone active in another home.
- Log-in with several active homes asks which home; a person in one home
  goes straight there, as now.
- The session knows the current home; switch homes from the shell.
- Run `/security-review`, including Phase 1's deferred 22 Nov web changes
  (the 403 role re-check above all).
- Data model at the phase's Gate 0: drop "one active membership per person",
  and how a session keeps its current home
  ([data-model.md → Open questions](data-model.md#open-questions)).

## Phase 1c — Change a member's phone or email ✅ Complete

`[backend] [web]`

After this phase, the owner or a manager can change the phone or email a
member logs in with (asked for on 22 Nov 2026, while checking Phase 1's
Members page; Phase 1 edits only the name and join date, FR-86). After
Phase 1b, because a phone belongs to the person, not one home: changing it
changes how they log in to every home they are in.

- To decide at the phase's Gate 0: whether the new phone or email must be
  confirmed with a code first (a typo would lock the member out), and
  whether the member's open sessions end.
- Refused if the new phone or email already belongs to someone else.
- The change is kept in `change_log` (FR-27), and the member is told on
  both the old and the new phone or email.

## Phase 2 — Home setup ✅ Complete

`[backend] [web]`

After this phase, the owner can describe the home the app will calculate for.

### Rooms, rent and rules

- Model **room** (rent, beds) and room assignment per member.
- **Home rules**: deposit months, notice period, rent-gap policy.
- Home and landlord details: address, photos, landlord rent, landlord deposit.

### Home contacts

- Model **contact** (landlord, cook, internet, electricity, gas, caretaker,
  other) with any number of phones and emails, optional photo, account ID,
  note and documents
  ([data-model.md → Contacts and files](data-model.md#contacts-and-files-agreed-19-nov-2026)).
- Shared **attachment** model for files (contact documents, lease; receipts
  reuse it later); sensitive files encrypted.
- The landlord is the landlord contact on Home & landlord; one active
  landlord at a time.
- Mark a contact as left (cook or provider changes); past contacts are kept.
- Members see cook and provider names and phones; landlord details and
  documents for the owner and managers only. Members read every Home
  settings page without private details (decided 2 Dec 2026).

### Bills

- **Bill** categories: rent, prepaid, postpaid, other; a default
  **Household** category for non-food items (shared like a bill, not by
  meals). Custom deals moved to Phase 6.
- Optional **Paid to** contact per bill category (one per category).
- Optional default **estimate** per bill category, used every month.
- Starting balances moved to Phase 6 (they need the ledger and funds).

### ID documents and profile photos (last group)

Decided 22 Nov 2026, while checking Phase 1's Members page; builds on the
`attachment` model above.

- **ID document** (FR-60, FR-61): type, number, front and back images. Added
  on "Add a member" or later from the member's Edit tab; optional when
  adding, and the members list shows "ID missing" until there is one
  (Phase 1 members start missing). Replacing one keeps the old in history.
- Only the owner and managers see ID images, through short-lived links; a
  member sees only their own (profile page). Encrypted, kept after leaving.
- **Profile photo** (FR-86): the member sets their own at the first log-in
  check or on their profile; the owner or a manager can also set it from
  the Edit tab. Shown instead of initials.

## Phase 3 — Meals and cost per meal ✅ Complete

`[backend] [web]`

After this phase, every member logs meals and sees today's count.

_As built (6–10 Dec 2026, `specs/2026-12-06-meals/`, groups 1–31): the
home's own sessions with closing times, weights by month and defaults;
a member changes today directly, plans later days with Plan days (to the
end of this month) and asks to change locked or earlier days; the owner
and managers confirm, plan for others and answer requests (Needs you on
Home). Cost per meal shows "—" until Phase 4 records groceries._

### Meal grid

- Model **meal session** per home (breakfast, lunch, dinner; on/off, order,
  weight) and **meal entry** (member, date, session, own, guests)
  ([data-model.md → Meals](data-model.md#meals-sessions-guests-and-confirmation-agreed-19-nov-2026)).
- **Home guests** per date and session (owner and managers).
- **Confirm** a session after it is cooked, one or several at once.
- Members change their own meals until the session is confirmed or the day
  ends; owner and manager change anyone's, logged.
- Today's meals and **Cook for** totals (members + guests + home guests) on
  every home page.

### Cost per meal

- Live **cost per meal** = groceries ÷ billable meals (confirmed sessions,
  own + guests × session weight; home guests left out); 0 when there are
  none.

## Phase 3b — Member details: phones, emails and stays ✅ Complete

`[backend] [web]`

_As built (10–11 Dec 2026, `specs/2026-12-10-member-details/`, groups
1–4, then the changes agreed in the manual check): every member sees
current members' phones and emails; the owner and managers see a member's
Stays card (Living here, Lived here, Moved out), change a stay's dates and
undo a leaving, entering the meals of the days added (before today);
Deactivate from a past day removes later meals; a refused save no longer
empties a cached read. Away days for a member still living in the home:
Phase 3c._

Asked for on 10 Dec 2026, while checking Phase 3. Its own branch, after
Phase 3 is merged.

- **Phones and emails for everyone:** every member sees the other
  members' phone and email on Members and on a member's page. It reverses
  Phase 2's B80, which kept them from members; ID documents and past
  members stay hidden.
- **Correct a stay:** the owner or a manager fixes a stay entered by
  mistake (for example a member made inactive on 2 Dec and active again
  from 3 Dec, leaving 2 Dec outside the stay): undo a leaving, or change a
  past stay's dates, kept in history. To decide at the phase's Gate 0:
  what happens to meals, rent and shares already counted for the days a
  correction adds or removes.

## Phase 3c — Away days ✅ Complete

`[backend] [web]`

_As built (11–13 Dec 2026, `specs/2026-12-11-away-days/`, groups 1–6,
group 6 added after the manual check): a member says "I'm away" from
today to a day, with a note and guest meals per session, and their meals
are Not eating on those days; past days are a request the owner or a
manager approves on Needs you or Change requests; the owner and managers
add, change and cancel anyone's on the member's page. Home shows
everyone's away days from today to the month end, and a member's I'm
away… and Plan days… say until when; Members tags who is away today and
the meal grid shades away days._

Asked for on 11 Dec 2026, during Phase 3b's manual check. A member who
still lives in the home is sometimes not in for a few days (visiting
family); it is not leaving the home (Deactivate, the Stays card's Moved
out). Today Plan days → Not eating covers future days only, and says
nothing about where they are.

- **"I'm away"** from a date to a date, with an optional note: the
  member adds it for today or later; for past days it is a request the
  owner or a manager approves (those days may be confirmed and billed).
- **The owner and managers add, change and cancel any member's away
  days**, past days included, kept in history.
- **Meals follow:** every session on those days is Not eating (own 0);
  guest meals stay, and can be set over the range. Shortening or
  cancelling puts the days back to the usual meals.
- **Everyone sees it:** Home ("Away today: Maruf, until 15 Dec"), a tag
  on their Members row, and their column shaded on the meal grid.
- **Nothing else changes:** rent, bills, room and log-in stay as they are.
- To decide at the phase's Gate 0: the `absence` table (member, from, to,
  note, status, who added it), overlap with stays and with other away
  days, and how a request for past days is answered.

## Phase 4 — Groceries and the grocery fund ✅ Complete

`[backend] [web]`

_As built (14–22 Dec 2026, `specs/2026-12-14-groceries-and-funds/`, groups
1–17; groups 7–16 came from the manual checks): Expenses lists the month's
groceries and its Funds tab shows each fund's cash, who holds it and what
waits. Groceries are one amount or priced items, with a receipt, from the
buyer's pocket, a fund they hold or money given, or one of these plus the
pocket; the owner or a manager confirms a member's. Money goes in, out to a
shopper, back and between holders, each step confirmed by whoever received
it; the owner or a manager chooses fund keepers. Waiting groceries are
edited, and groceries deleted, with a history. Meals shows the cost per meal,
matching October 2026 to the paisa._

After this phase, groceries are recorded with who paid and from where.

### Grocery entries

- Model **grocery entry** with source: own pocket, grocery fund, home fund,
  money given.
- Receipt required; entries count toward the cost per meal.
- Grocery entries are the first **ledger** entries
  ([data-model.md → Decisions](data-model.md#decisions)): once saved they are
  never edited in place, only changed by linked entries.
- **Split funding**: one entry mixes a shared source (grocery fund, home
  fund or money given) with own pocket; the shared part is capped at what is
  available and only the pocket part is credited.

### Grocery fund and give money first

- **Funds** as rows (grocery fund and home fund) and **cash per holder**
  ([data-model.md → Funds and holders](data-model.md#funds-and-holders-agreed-17-nov-2026)).
- **Fund keepers**, chosen per fund (grocery fund, home fund or both); any
  number per fund (moved here from Phase 1).
- **Grocery fund** balance and top-ups; a top-up names the holder who
  received it, and that holder confirms it.
- A holder gives grocery money to a shopper; nobody gives out more than they
  hold; spending is capped at what was given; leftover is handed back.
- **Handover** of cash between holders, confirmed by the receiver.
- **Removing a holder** (taking away the Manager or fund keeper role, or
  deactivating) is blocked while they hold cash or given money, or have a
  top-up or handover waiting for their confirmation; they hand over first
  (FR-104, decided 22 Nov 2026 for the Manager role). Phase 5 adds payments
  waiting for them to the same check.

### Fixing entries (added 16 Dec 2026, from the group 2 manual check)

- Groceries as **priced items**; the amount is their sum.
- The **entry page** with its history; a **waiting** entry is edited by its
  sender, the owner or a manager (moved here from Phase 5).
- **Deleting groceries** (soft, with a reason, FR-96): the sender while it
  waits, the owner or a manager any (moved here from Phase 8; other kinds
  later).
- Home: quick **Add groceries**, and **Your entries** showing a member
  their rejected or deleted entries until the Inbox.

### Feedback fixes (added 20 Dec 2026, from the groups 7–10 check)

- Item lines keep the cursor; a whole Expenses row opens its entry; the
  entry page shows the receipt as a picture and has "‹ Expenses"; a delete
  goes back to Expenses.
- **Your entries** also tells a member what someone else recorded for
  them (groceries, money put in).
- Home's **I put in**: my money put in the grocery fund this month.

### Funds check (added 21 Dec 2026, from the user's check of the funds)

- The entry page shows what each source paid; Home's **I paid** adds my
  money put in and my pocket; Paid from always names both funds.
- Fewer, faster requests: Expenses reads the funds only where they show, a
  save's answer brings the changed funds, and Home opens at once with cards
  that load by themselves.
- The **shopper confirms** money given; money someone else recorded as a
  member's is confirmed by **that member, then the holder**.

### Manual check of group 15 (added 21 Dec 2026)

- Money put in and groceries say **who added them**.
- Each page of Expenses asks only for what it shows; Give money has a
  "‹ Funds" link; logging out asks nothing more.

## Phase 5 — Bills, payments and confirmation ✅ Complete

`[backend] [web]`

_As built (22–31 Dec 2026, `specs/2026-12-22-bills-and-payments/`): money is
entered in two places with one form each. **Expenses** has what left the
home, groceries, bills and household things, and what is still to pay,
earlier months and estimates included, against the home fund's cash.
**Funds** has what is still in someone's hands: money put in, given, handed
over and refunded. The owner or a manager records a payment for anyone;
whoever got the money confirms it. A bill or a purpose that isn't in the
list is typed in, and the owner or a manager can save a new bill in the same
save. Rejected entries are fixed and sent again, groceries are recorded for
another member, purchases are returned or exchanged, and confirmed entries
are corrected with every version kept. A refund counts once the member
confirms it. Rabbi's I paid matches October 2026 to the paisa. The user's
manual checks added the rest: the owner and managers make their own funds, and
any fund gives, pays and refunds; one expense can be paid by several people;
every expense can name whom it was paid to; long months come in pages; and a
save is one request with no list read after it. Deposits wait for Phase 7,
balances and month close for Phase 6._

After this phase, every money movement is reported with proof and confirmed.

### I paid and confirmation

- One **I paid** flow for every purpose, receipt required.
- Confirmation rules by role; reject with a reason; fix and resend; withdraw.
- Manager records a payment directly.

### Bills to pay

- **Bills to pay** list; mark paid; a home fund holder pays a bill or gives
  money for it, capped at what they hold and at free-to-spend cash; member
  reports it paid.
- Every payment into the home fund names who received it; that holder
  confirms it.
- Split funding for bills (home fund or given money + own pocket).
- Carried bills shown as "From \<month>"; estimated bills tagged "Estimated".

### Returns and corrections

- **Return / exchange** on a grocery or bill entry: amount returned, an
  optional item taken instead with its receipt, reason and proof; confirmed
  like the original. Money back lowers the pocket part first; any shared part
  that comes back is money with the payer until handed back.
- A member sends a **correction** of their own confirmed entry for
  confirmation; the owner or a manager corrects any entry directly and the
  member is told. On the web this is the entry page's **Edit** on a
  confirmed entry (asked for at Phase 4's 20 Dec 2026 check).
- A member records **groceries another member bought** (paid from the
  buyer's pocket); the owner or a manager confirms; the buyer is told when
  it is added, and both members when it is confirmed or rejected (asked for
  at Phase 4's 20 Dec 2026 check; changes FR-75's "groceries they bought").
- A **refund** to a member counts only after the member confirms receipt;
  "Not received" sends it back.

### Expenses and Funds (added 24 Dec 2026)

- **Expenses**: money that left the home. One list and one **Add expense**
  form for groceries, bills and household things, with unpaid bills on **To
  pay**.
- **Funds**: money still in someone's hands. One list and one **Move money**
  form to put money in, give it, hand it over or refund a member.
- A bill that isn't in our bills is paid by name and, if wanted, saved to them
  in the same save.
- Replaces I paid, Bills to pay, Record a payment, Give money and Hand over
  cash. Phase 10's mobile screens follow the same two places.
- The owner and managers make **their own funds** ("New sofa"), and money is given
  and spent **from any fund**, for groceries, a bill or anything else (added
  30 Dec 2026).
- **An expense paid by several people** or from several places is added once, with
  one receipt and one confirmation (added 31 Dec 2026).

## Phase 6 — Statement and month close ⏳ Not started

`[backend] [web]`

After this phase, a month can be closed and balances carry forward.

Spec: `specs/2026-12-31-statement-and-month-close/`.

### Unpaid bills stay until paid (added 31 Dec 2026)

- From the 1st of a month, **everything still owed from earlier months** is on
  its To pay under "From \<month>" and can be paid from there, whether or not
  the earlier month is closed. A line leaves only once it is paid in full.
- Phase 5 already does this for bills entered. This phase adds the **Landlord
  rent and estimates nobody entered**, which now leave To pay on the 1st.
- A bill is charged to members only in its own month, whenever it is paid.

### Statement

- Utilities split (prepaid, postpaid), rent shares, rent gap handling.
- **Monthly statement** for everyone, read by everyone; **my bill** for each
  member. No separate Utilities page: its parts are on To pay, the statement
  and My bill.

### Month close and corrections

- Pre-close checklist; close the month; credits and dues carry over.
- Close records what is carried: each fund's cash, money with shoppers and
  member balances. An unpaid bill stays the same bill until it is paid, and an
  estimate nobody replaced becomes one. Paying it lowers cash only and is never
  split among members again.
- A closed month is never reopened; owner or manager corrects an entry (a
  return on a closed month's entry included) and the difference goes into the
  open month.
- The checklist also lists returns and corrections waiting for confirmation,
  refunds waiting for the member, and meal sessions not yet confirmed
  (closing anyway confirms them as logged).
- Cash count and carry-forward **per holder** for each fund; payments and
  handovers still waiting for their receiver are listed.
- Previous month balances (view only).

### Estimated bills

- Change one month's estimate without changing the default.
- Members are charged the estimate until the actual bill is entered; the
  actual replaces it.
- Month closed on an estimate: the difference is added to the open month as
  an adjustment line (reuses the correction logic above).

### Starting balances

Moved from Phase 2 (6 Dec 2026): they are ledger entries, so they come with
the month close.

- **Starting balances** imported once from the old spreadsheet: member
  balances, home fund and grocery fund cash **per holder**, money with
  shoppers and unpaid bills.

### Custom charges

- **Custom deals**: a fixed amount for one member and bill, the rest shared.
- **Rent for the days stayed**: a full month by default; an option to charge one
  member, for one month, by the days they stayed (asked for on 3 Dec 2026). The others who share that rent cover the rest, split equally: in their room by room, or everyone who shares it under Everyone equally.
- **Members with no room**: the owner includes them in all or some bills
  (`expense_share`; the rent part is in Phase 2).

### Rent changes

- Change rent for the home, a room or a member from a chosen month. Phase 2
  already changes the landlord's rent from a month, with a reason and its
  history; this phase shares that change between members, with a preview,
  and adds room and member changes, on a **Rent** page of its own. The
  **Ask members** rent gap policy waits for the Inbox (Phase 8).
- A closed month keeps its way of sharing rent: "From this month" (Phase 2)
  only ever means the open month.

## Phase 7 — Deposits, notice and settlement ⏳ Not started

`[backend] [web]`

After this phase, members can join and leave cleanly.

- Member **deposits** and the deposit ledger.
- **Notice** to leave with the minimum notice period.
- **Final settlement**: deposit applied to the last months, deactivation.
- **Past members** list (owner and managers only).

## Phase 8 — Inbox, messages and history ⏳ Not started

`[backend] [web]`

After this phase, everyone sees what needs them and nothing is lost.

- **Inbox** per role: things to confirm and updates.
- **Messages**: home group chat and one-to-one.
- **History** on every entry; soft delete with a reason, per the deletion
  rules (groceries' delete and entry page came in Phase 4). Home's **Your
  entries** card (Phase 4) folds into the Inbox.
- **Meal change requests notify** (asked for on 10 Dec 2026): when a
  member asks, the owner and managers get a notification; when one of
  them approves or declines, the member gets one with the answer. Then
  update what Phase 3 built without notifications:
  - Home's **Needs you** card and Meals' **Change requests** card
    (Phase 3 group 28) read the open requests fresh on every visit and
    don't update on a page left open: they follow the Inbox instead.
  - The member sees "Approved" or "Declined" only on Home, for today's
    meals (group 9, B41); an answer for an earlier day (group 27) shows
    only as the changed count in the grid. The notification carries it.
  - Fold the Needs you rows into the Inbox's "things to confirm" (the
    design's Needs you rows link to the Inbox).

- **Ask members** (moved from Phase 6 on 31 Dec 2026): a rent change under
  this rent gap policy waits until every member agrees in the app (FR-56).

## Phase 9 — Web MVP ⏳ Not started

`[backend] [web] [infra]`

Closes the mission's unmet promises and makes the web version shippable.

### Parallel run

- Replay October 2026 and check every balance against the spreadsheet.
- Run one month side by side with the spreadsheet.

### Ship-readiness

- Production deploy, HTTPS, backups, health checks, error tracking.
- A real SMS and email provider, with a per-home limit on texts for adding
  a member and changing a phone or email (Phase 2 security review,
  6 Dec 2026).
- Schedule the unfinished-upload clean-up
  (`python -m app.modules.files.cli clean-up`).
- Receipt and ID document storage is private.
- README and runbook.

## Phase 10 — Mobile app ⏳ Not started

`[mobile]`

After this phase, members use a phone app on the same API.

### Mobile slices (one spec each)

- Skeleton, log-in and home for each role.
- Meals, groceries and I paid.
- Inbox, messages, my bill and notice.
- Owner and manager tools (confirm, give money, close month).
- Store release (Play Store first).

## Clean-up backlog

Work that changes no behaviour, done between phases on its own branch, with
every test green before and after.

- [ ] **Apply KISS and DRY to existing code** (rule added 27 Nov 2026, see
      [CLAUDE.md → Code design](../CLAUDE.md)). Covers code written before
      that date: Phases 0–2. One module per pull request (backend module or
      web feature folder); refactor only, no behaviour or test-meaning
      change. Start by listing, per module, what over-abstracts (KISS) and
      what repeats a rule (DRY); agree the list with the user first.
      Already noticed:
  - `backend/app/modules/accounts/service.py` (about 1,560 lines) and
    `homes/service.py` (about 1,200) each hold several topics in one file:
    split only if the pieces get simpler.
  - `refusable()` exists in both `auth/log-in-form.gts` and
    `auth/sign-up-form.gts`: two copies are fine under the rule of three;
    extract if a third form needs it.

## Later (out of v1 scope)

Short-notice waiver voting, whole-home
move-out with landlord deposit settlement, PDF/Excel export and WhatsApp
sharing, importing starting balances from a file, meal cut-off times and default meal patterns, reminders, grocery
shopping roster, Bangla and other languages, currencies other than ৳ (BDT),
split methods other than meal-based groceries (flatshare, bills-only, paying
guest), payment gateway integration, transferring ownership, notification
settings.

Next version (after the MVP): **collecting for a custom fund** (repair,
festival): chosen members pay in a set amount split equally. The funds
themselves moved to Phase 5, group 21 (30 Dec 2026), where money put in counts
as the home fund's does.
