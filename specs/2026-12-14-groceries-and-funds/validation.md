# Phase 4 — Groceries and Funds: Validation

Setup from a clean checkout: `cp .env.example .env`, `docker compose up -d`,
`cd backend && uv sync && uv run alembic upgrade head`,
`cd web && pnpm install --frozen-lockfile`. `alembic upgrade head` must
apply this phase's migrations cleanly to a Phase 3c database that has two
homes, a past member, an owner who doesn't live in the home, confirmed meal
sessions, away days and uploaded files; each home gets a grocery fund and a
home fund.

## Behaviours

**Gate 1** of [testing-workflow.md](../testing-workflow.md#spec-time-feature-spec).
Money results match the October 2026 spreadsheet to the paisa (B5). Phase 1
to 3c behaviours still hold, except that B5 replaces Phase 3's B25 (the
cost per meal no longer shows "—" once groceries are confirmed) and B32
adds a refusal to changing a role and deactivating.

### Groceries from your own pocket and the cost per meal (group 2)

- B1 — A member records groceries they bought from their own pocket (date,
  amount, items, receipt); the entry waits for the owner or a manager and
  shows on Expenses as Waiting. [backend] [web]
- B2 — The owner or a manager records groceries for themselves or for any
  current member (Bought by); the entry is saved confirmed at once, and the
  form says so. [backend] [web]
- B3 — The owner or a manager confirms a waiting grocery entry, or rejects
  it with a reason (amount doesn't match, receipt not clear, money not
  received, wrong purpose, other) and an optional note, from Home's Needs
  you or its Waiting row on Expenses; the sender sees the reason on the
  entry. Nobody confirms their own entry. [backend] [web]
- B4 — The sender withdraws their own waiting entry; a withdrawn or rejected
  entry counts nowhere. A confirmed entry is never edited (B41, B42 add
  editing a waiting entry and deleting). [backend] [web]
- B5 — The cost per meal for a month is its confirmed groceries (whole
  amounts, every source) ÷ the home's billable meals, in full precision,
  shown to 2 decimals, 0 with no billable meals; By member's Cost column is
  each member's billable meals × the cost per meal. October 2026: ৳10,430 ÷
  107 = ৳97.48; Rabbi ৳2,729.35, Hijam ৳3,216.73, Maruf ৳4,483.93, to the
  paisa. Replaces Phase 3's B25. [backend] [web]
- B6 — Expenses lists the month's groceries (Date, Items, By, Paid from,
  Amount, Status), latest first, filtered by Everyone, Any source and Any
  status, with the month's confirmed total; the month picker moves between
  months. Every member sees every entry and its receipt. [backend] [web]
- B7 — A receipt (PDF, JPEG, PNG or WebP, up to 10 MB) is required on
  groceries; any member uploads their own; every member of the home can
  open it; a receipt can't be used on two entries, and one that isn't ready
  or is another home's is refused. [backend] [web]
- B8 — Groceries are refused with a clear message, and nothing is saved,
  when the amount is ৳0 or less or has more than 2 decimals, the items are
  empty or over 200 characters (422), or the date is in the future or
  before the home's first month (400). A rejection with no reason, or a
  note over 200 characters, is refused (422). [backend] [web]
- B9 — A save sent twice with the same id (a retry on slow data) is saved
  once and answers the saved entry; the same id with different values is
  refused (409). [backend] [web]
- B10 — Confirming, rejecting or withdrawing an entry that is no longer
  waiting is refused (409); a member confirming or rejecting, or anyone
  withdrawing another's entry, is refused (403); a member recording
  groceries for someone else is refused (403); another home's entry or
  member answers 404 and nothing of it is shown. [backend] [web]
- B11 — Every confirm, reject and withdraw is kept in history (who, when,
  the reason). [backend]

### Funds and fund keepers (group 3)

- B12 — Every home has exactly one grocery fund and one home fund, from
  sign-up; homes made before this phase get both when migrated. [backend]
- B13 — On Settings → Funds the owner adds and removes each fund's keepers
  from the home's current members, any number per fund, a member keeping
  both if chosen; the page says the owner and managers always hold both.
  [backend] [web]
- B14 — A removed keeper's link is ended, not deleted, and kept in history
  with who and when; a member is a keeper of a fund only once at a time.
  [backend]
- B15 — Only the owner chooses keepers (403; managers too since B52); a
  keeper who is not a current
  member of the home is refused (400); another home's fund or member
  answers 404. [backend] [web]

### Money put in and spending from the fund (group 4)

- B16 — A member puts money into the grocery fund, naming the holder who
  got it, with a receipt; it waits for that holder and is in nobody's cash
  until they confirm. Confirmed, it is in the holder's cash and credited to
  the member. [backend] [web]
- B17 — A holder records money a member gave them (+ Money put in); it is
  saved confirmed. Naming someone who doesn't hold the fund is refused
  (400). [backend] [web]
- B18 — Only the holder named confirms or rejects money put in ("Not
  received"); anyone else is refused (403). [backend] [web]
- B19 — A holder records groceries paid from the grocery fund cash they
  hold; their cash drops at once, while the entry waits too; a rejected or
  withdrawn entry gives it back. A fund keeper's entry waits for the owner
  or a manager. [backend] [web]
- B20 — Nobody spends more than they hold of a fund, even when the fund as a
  whole has enough: "Can't save: not enough money" (400), nothing saved.
  [backend] [web]
- B21 — Groceries paid from the fund + the buyer's pocket are one entry with
  one receipt: the shared part defaults to all the buyer holds, up to the
  total, and can be lowered, never raised above it; the rest is the pocket
  part, credited to the buyer; the cost per meal counts the total. With a
  pocket part of ৳0 it is saved as from the fund alone; with nothing held it
  is all pocket. [backend] [web]
- B22 — Two spends from the same holder at the same moment can't both pass
  the cap. [backend]
- B23 — Expenses → Grocery fund shows each fund's total and each holder's
  cash, and the grocery fund's money put in (credited to whom) and spent
  this month; "Running low" shows when its cash is under ৳500. [backend]
  [web]
- B24 — On Home a grocery fund holder sees "Grocery fund · you hold ৳140"
  with I spent from the fund and + Money put in, and the fund's in and out
  this month; Needs you lists money put in waiting for them. Members who
  hold nothing see no card. [backend] [web]

### Give money for groceries (group 5)

- B25 — A grocery fund holder gives money to a member who is shopping;
  it moves at once from the holder's cash to money with that shopper, with
  no confirmation (since group 15 the shopper confirms it first, B65); the
  fund's total doesn't change. [backend] [web]
- B26 — A give is refused when it is more than the giver holds ("You can't
  give more than the cash you hold, even if another holder has more"), to
  themselves, or to someone who is not a current member (400); a member
  who holds no fund can't give (403). [backend] [web]
- B27 — The shopper records groceries paid from money given to them, up to
  what is left; above it, "+ my pocket" makes the rest their pocket part,
  credited; without it the save is refused. These entries wait for the
  owner or a manager. [backend] [web]
- B28 — The shopper hands the leftover back to a grocery fund holder, who
  confirms it; until then it stays with the shopper, locked; "Not received"
  gives it back to the shopper. [backend] [web]
- B29 — Expenses → Grocery fund and Give money show money with shoppers:
  Shopper, Given, Spent, Left, or Settled when nothing is left; Home's
  grocery fund card says "Plus ৳500 given to Maruf for shopping". [backend]
  [web]

### Handovers, the home fund and removing a holder (group 6)

- B30 — A holder hands cash over to another holder of the same fund, with
  an optional photo; it stays in the giver's cash, locked, until the
  receiver confirms; "Not received" releases it; the fund's total never
  changes; more than they hold is refused ("Can't send: more than you
  hold"). [backend] [web]
- B31 — The owner or a manager moves cash between the grocery fund and the
  home fund, to any holder of the other fund (to themselves: saved
  confirmed); both totals change by the same amount. A fund keeper or member
  moving cash between funds is refused (403); a handover to yourself within
  one fund, or to someone who doesn't hold the fund, is refused (400).
  [backend] [web]
- B32 — Taking a fund keeper or the Manager role away, or deactivating a
  member, is refused (400) while they hold cash or given money of any fund,
  or money put in or a handover waits for them; the dialog says how much
  and to hand it over first. [backend] [web]
- B33 — A holder records groceries paid from the home fund cash they hold
  (and + their pocket), capped at what they hold of it; they count toward
  the cost per meal. [backend] [web]
- B34 — On Home a home fund holder sees "Home fund · you hold" with Hand
  over cash and any handover waiting ("Handing to Rabbi · waiting"); Needs
  you lists handovers waiting for me. [backend] [web]
- B36 — Home's stat cards show the home fund's total, the cost per meal
  with the month's meals, and the month's groceries, as the API answers
  them; with no groceries the cost per meal keeps "—" (added at group 6's
  Gate 2, 16 Dec 2026). [web]

### No second read (group 7, added 16 Dec 2026)

- B37 — Saving groceries and confirming an entry answer the month's new
  confirmed total; Expenses shows the entry and the total without reading
  the month again. [backend] [web]

### Items with prices (group 8, added 16 Dec 2026)

- B38 — Groceries can be recorded as 1–50 items, each with a name (1–100
  characters) and a price above ৳0; the entry's amount is the sum of the
  prices, worked out by the backend, and paid from, the split and the cap
  use it. Sending both an amount and items, or neither, or an item without
  a price is refused (422). [backend] [web]
- B39 — Add groceries shows the running sum of the item prices while they
  are typed, and lines can be added and removed; Expenses and Needs you
  name the items ("Rice, Oil, Chicken"). [web]

### The entry page, editing and deleting (group 9, added 16 Dec 2026)

- B40 — Any member of the home opens an entry from its Expenses row or
  Needs you's Details ›: amount, date, bought by, paid from, the items with
  prices or the description, the receipt, the status with its reason, and
  its history (who, when, what changed, why); another home's entry is 404.
  [backend] [web]
- B41 — The sender, the owner or a manager edits a waiting grocery entry
  (date, amount or items, receipt, paid from); it still waits, the cap is
  checked again without counting the entry itself, and the history shows
  old and new values. A member editing another's entry is refused (403);
  editing an entry that isn't waiting, or isn't groceries, is refused
  (409). [backend] [web]
- B42 — A grocery entry is deleted with a reason and an optional note: by
  its sender while it waits, or by the owner or a manager whatever its
  status. It leaves Expenses' list, the month's total, the cost per meal
  and the buyer's spent fund cash; its page and history keep it. A member
  deleting another's entry or a decided one is refused (403); a deleted
  entry can't be confirmed, edited or deleted again (409). Withdraw is
  unchanged. [backend] [web]

### Home: quick add and Your entries (group 10, added 16 Dec 2026)

- B43 — Home's Quick actions → Add groceries opens the Add groceries form in
  a dialog for every role; saved, it closes and Home shows the entry
  (Needs you, the stat cards) as it would after saving on Expenses. [web]
- B44 — Home's Your entries lists my entries that someone else rejected or
  deleted in the last 30 days, latest first, with who, the reason and the
  note, each opening its entry page; no card when there are none. [backend]
  [web]

### Fixes, the entry page and I put in (group 11, added 20 Dec 2026)

- B45 — Typing in an item line's name or price keeps the cursor in that
  field, character after character. [web]
- B46 — A click anywhere on an Expenses row opens its entry page, except on
  its Confirm, Reject or Withdraw, which do only their own action; the
  items are a link to the page; there is no Open column. [web]
- B47 — The entry page shows the receipt: a photo as a picture, a PDF as a
  "PDF" tile; clicking it or Open receipt opens it in a new tab. An entry's
  own answer carries its receipt's link and type (`receipt_url`,
  `receipt_type`); lists carry none. [backend] [web]
- B48 — The entry page's "‹ Expenses" goes to Expenses at the entry's
  month. [web]
- B49 — A successful delete goes to Expenses at the entry's month, where
  the entry is no longer listed; a refused delete stays in the dialog.
  [web]
- B50 — Your entries also lists, for 30 days, groceries someone else
  recorded as bought by me and money put in someone else recorded as mine,
  with who; one rejected or deleted since by someone else reads as in B44.
  What I record myself is never listed. [backend] [web]
- B51 — _(replaced by B58 in group 13)_ Home's **I put in** shows my confirmed money put in the grocery
  fund this month and, while some waits, how much is waiting; ৳0 when
  none; for every role. Rejected and withdrawn money put in counts
  nowhere. [backend] [web]

### Keepers, whose money and the Funds name (group 12, added 20 Dec 2026)

- B52 — The owner and every manager add and remove each fund's keepers on
  Settings → Funds; a member gets 403 and reads plain chips; removing a
  keeper who still holds stays refused. [backend] [web]
- B53 — A fund's holders are listed keepers first, then the owner and
  managers, each A to Z: Who got it, Give it to and Who holds the funds;
  nothing is chosen for you. [backend]
- B54 — Put money in asks Whose money of everyone (me chosen at the
  start); any member records any current member's money, credited to that
  member and waiting for the holder who got it, or saved confirmed when I
  am that holder; a member who left is refused (400). [backend] [web]
- B55 — Expenses' second tab and Settings → Funds read **Funds**; the
  settings card reads **Fund keepers**. [web]
- B56 — The Funds tab has a **Home fund** stat card: the total and who
  holds it, worded as Home's; the grocery fund's card reads **Grocery
  fund**. [web]

### Who paid what (group 13, added 21 Dec 2026)

- B57 — The entry page lists what each source paid: the fund or money given,
  and the buyer's pocket ("My pocket" for the buyer); a source that paid
  nothing isn't listed. [web]
- B58 — Home's **I paid** shows my confirmed money put in plus the pocket
  part of my confirmed groceries this month, with "Fund … · Pocket …" and
  what still waits; groceries paid with fund cash or money given are not in
  it. The home fund, cost per meal and groceries cards show the same numbers
  as before. [backend] [web]
- B59 — Paid from always lists the grocery fund and the home fund; one the
  buyer can spend nothing of can't be chosen and says "৳0 to spend". [web]

### Fewer, faster requests (group 14, added 21 Dec 2026)

- B60 — Opening Expenses asks for the month's entries and the members, not
  the funds; Paid from still shows what the buyer can spend. The funds are
  asked for when Funds, Give money or Hand over cash first opens. _(which
  page asks for the entries and members: changed by B71 in group 16)_
  [backend] [web]
- B61 — Every save, confirm, reject, withdraw, edit and delete that names a
  fund answers with the changed funds as they are now; the page shows them
  with no `GET /funds`, except when another month than the entry's is on
  screen. [backend] [web]
- B62 — Reading the funds, or a month's entries, takes the same number of
  queries with 1 entry and with 20, and with 1 holder and with 5. [backend]
- B63 — Home shows its page as soon as `/me` answers; each card shows a
  placeholder, then its numbers; a card that can't load offers Try again and
  the others still show. [web]
- B64 — Home asks only for what it shows: no month grid for anyone, no funds
  for the owner and managers, and the members only when a form that lists
  them opens. [web]

### Money given and others' money, confirmed (group 15, added 21 Dec 2026)

- B65 — Money given waits for its shopper, who confirms it or says Not
  received; until then it stays in the giver's cash, locked; Not received
  or the giver's withdraw releases it. Nobody else confirms it (403).
  [backend] [web]
- B66 — A shopper can't spend or hand back money given before they confirm
  it (400); a give recorded before group 15 stays confirmed. [backend]
- B67 — A waiting entry says who it waits for. [backend] [web]
- B68 — Money put in that someone else recorded for a member waits for that
  member, then for the holder who got it; the holder confirming first is
  refused (403); either rejects it with a reason; the sender withdraws it
  until the holder confirms. It is in nobody's cash and credited to nobody
  until the holder confirms. The database refuses `member_confirmed_at` on
  any other kind of entry. [backend] [web]
- B69 — My own money needs only the holder; money the holder records is
  saved confirmed; a member who is also the holder confirms once; money
  already waiting before group 15 waits only for its holder. Each
  confirmation is in the history. [backend]
- B70 — A member can't be deactivated while money given or money put in
  waits for them to confirm (400). [backend]

### Who added it, and requests only where needed (group 16, added 21 Dec 2026)

- B71 — Each page of Expenses, opened or reloaded, asks only for what it
  shows: Groceries the entries, and the members for the owner and managers;
  Funds the funds, and the members once Put money in opens; Give money the
  funds and the members; Hand over cash the funds; an entry's page that
  entry. A save on Funds with another month on screen still shows the right
  cash. [web]
- B72 — The month picker on Groceries and Funds offers the home's first
  month to this month, with the month in the URL chosen. [web]
- B73 — Give money has a "‹ Funds" link that keeps the month. [web]
- B74 — Money put in says who added it, their role now, and the day and
  time in the home's time zone. [backend] [web]
- B75 — The Groceries table says who bought and who added each entry. [web]
- B76 — Logging out, or a session that ended, opens log-in without asking
  `/me`; logging in afterwards works as before, and opening the site logged
  out asks once. [web]

### Confirming what was seen (group 17, from the security review)

- B77 — Confirming names the version of the entry that was on screen. If it
  was edited since, even one item's name, nothing is confirmed and the page
  shows the entry as it is now, with why. [backend] [web]

### Across the phase

- B35 — Every endpoint answers another home's entries, funds and members
  with 404 and never shows them; a cap, a confirmation, a handover, an edit
  and a delete never reach across homes. [backend]

## Automated checks

| Check                     | Command                                                                                           | Pass criteria                                                                                                                                                                                              |
| ------------------------- | ------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Fast tests                | `make test-fast`                                                                                  | All pass; backend under 60 s, web under 90 s                                                                                                                                                               |
| All tests with end-to-end | `docker compose up -d && make test`                                                               | All pass, every earlier journey and `web/e2e/groceries-and-funds.spec.ts`; none skipped                                                                                                                    |
| Lint                      | `make lint`                                                                                       | Ruff, pyright, ESLint, ember-template-lint, Stylelint, Glint clean                                                                                                                                         |
| Format                    | `make format-check`                                                                               | Ruff format and Prettier report no changes                                                                                                                                                                 |
| No missing migration      | `make backend-migrations-check` (back up the dev database first)                                  | "No new upgrade operations detected"                                                                                                                                                                       |
| Migrations up and down    | `cd backend && uv run alembic downgrade base && uv run alembic upgrade head` on the test database | Both succeed                                                                                                                                                                                               |
| Phase 3c data migrates    | `alembic downgrade d302aecf25f0` (Phase 3c's head), seed the homes above, `alembic upgrade head`  | Succeeds; every home has one grocery fund and one home fund; meals, away days and files unchanged                                                                                                          |
| Value sets match enums    | `test_every_check_matches_its_enum`                                                               | Passes, with `EntryKind`, `EntryStatus`, `SharedFrom`, `RejectReason`, `FundKind`, `AttachmentPurpose.RECEIPT`, `ChangeEntity.ENTRY`, `ChangeEntity.FUND_KEEPER`, `EntryStatus.DELETED` and `DeleteReason` |
| October 2026 replay       | `backend/tests/meals/test_service.py` (B5)                                                        | The cost per meal and each member's meal cost match the spreadsheet to the paisa                                                                                                                           |
| Contract and web types    | `make api-export api-types && git diff --exit-code api/ web/app/data/types/`                      | No diff                                                                                                                                                                                                    |
| Web build                 | `cd web && pnpm build`                                                                            | Succeeds                                                                                                                                                                                                   |
| Security review           | `/security-review` on the branch                                                                  | No open high or medium finding; each fixed or explained in the pull request                                                                                                                                |
| CI                        | `CI OK` on the pull request                                                                       | Green                                                                                                                                                                                                      |

## TDD record

Every group's section in `tests.md` (groups 2–17) is complete: each selected
test is ✅, each unticked test has its reason, and no `xfail` or
`test.todo` mark is left. Every earlier test this phase changes (Phase 3's
B25 tests of "—" on the cost card and By member, and any test pinning the
exact fields of `GET /meals` or the starting rows of a new home) is named in
`tests.md` with what changed and why, and was approved at Gate 2. Group 1 is
groundwork and has no tests.

## Manual checks

1. **End-to-end walkthrough against the design.** As Rabbi (owner,
   Room A), with Hijam (manager), Maruf (member) and Shusil (member):
   - Settings → Funds (`WebSetGroceryFund.html`): make Shusil a grocery fund
     keeper.
   - Log in as Maruf: Expenses (`WebExpenses.html`) → Add groceries from my
     pocket, ৳620 with a receipt photo. It shows Waiting.
   - As Hijam: Home's Needs you lists it; open the receipt; reject it
     ("Receipt not clear") (`WebReject.html`). As Maruf, see the reason, add
     it again and withdraw it; add it once more. As Hijam, confirm it: the
     cost per meal on Meals (`WebMeals.html`) and By member's Cost change.
   - As Maruf: Expenses → Grocery fund → Put money in ৳2,000 to Shusil. As
     Shusil, Home (`WebKeeperHome.html`) lists it on Needs you; confirm it.
     The Funds page (`WebGroceryFund.html`) shows Shusil holding ৳2,000 and
     "credited to Maruf".
   - As Shusil: Give money (`WebGiveMoney.html`) ৳500 to Maruf; try ৳5,000:
     refused. Record "I spent from the fund" ৳900, fund + my pocket, with
     the fund part lowered to ৳740: ৳160 is her pocket part. Home shows ৳760
     and "Plus ৳500 given to Maruf".
   - As Maruf: confirm the ৳500 on Home; groceries ৳420 from money given; hand the ৳80 left back to
     Shusil; Shusil confirms. With shoppers shows Settled.
   - As Shusil: Hand over cash (`WebHandover.html`) ৳500 to Rabbi; Home shows
     it locked; as Rabbi confirm it. As Rabbi, move ৳300 from the grocery
     fund to the home fund to himself; record groceries from the home fund.
   - As Rabbi: try to take Shusil's fund keeper role away and to deactivate
     her while she holds cash (`WebConfirm.html`): refused with the amount.
     After she hands it over, both work.
   - Groups 7–10, as Maruf: from Home's Quick actions add groceries as
     three items (Rice ৳300, Oil ৳180, Chicken ৳420): the form shows
     ৳900 as they are typed. Open it from Expenses (`WebEntryHistory.html`),
     edit Oil to ৳200: the history shows ৳180 → ৳200. Add another and
     delete it ("Entered twice"): it leaves the list. As Hijam, reject the
     first ("Receipt not clear"); as Maruf, Home's Your entries shows it.
     As Rabbi, save groceries confirmed and watch the network: one POST,
     no `GET /entries`; delete a confirmed one: the total and the cost per
     meal drop.
   - Group 11: as Maruf, add groceries with three item lines, typing each
     name and price without clicking back into the field. Click a row (not
     its buttons) on Expenses: the entry opens with the receipt photo;
     click it: a new tab; "‹ Expenses" goes back to that month. Delete
     one: back on Expenses, it is gone. As Rabbi, add groceries bought by
     Maruf; as Maruf, Your entries says "Rabbi added groceries for you".
     As Maruf, put ৳1,000 in to Shusil: **I paid** (I put in until group 13) says ৳0 and "৳1,000
     waiting"; once Shusil confirms, ৳1,000.
   - Group 12: as a manager, open Settings → **Funds** and make Maruf a
     grocery fund keeper. As Salma, open Expenses → **Funds**: a **Home
     fund** card shows its total; Put money in lists Maruf first under Who
     got it; choose Whose money: Nurul, ৳500. As Maruf, confirm it on Home;
     as Nurul, Your entries says "Salma recorded ৳500 you put in the
     grocery fund". As a member, Settings → Funds has no Save.
   - Group 13: as Maruf, add groceries of ৳1,240 paid ৳800 from money given
     and the rest from the pocket: the entry page lists both amounts. Once
     confirmed, Home's **I paid** grows by ৳440, not ৳1,240. Paid from lists
     "Home fund (৳0 to spend)", which can't be chosen.
   - Group 14, watching the network: open Expenses (no `GET /funds`), then
     Funds (one). Put money in and give money: one POST each, no `GET
/funds`, and the cash changes. Log in with the network slowed: Home
     shows at once and its cards fill in one by one.
   - Group 15: as Shusil, give Maruf ৳500: her cash shows it locked. As
     Maruf, Home's Needs you shows it; before confirming, it can't be spent;
     after, it can. As Hijam, record ৳1,000 of Maruf's money that Shusil
     got: Maruf confirms, then Shusil, and only then does Shusil hold it.
   - Group 16, watching the network: reload Funds (`/me` and `/funds`
     only), then Put money in (the members). As Hijam, record money for
     Maruf: once listed, Added by says "Hijam · Manager" and the time.
     Groceries has Bought by and Added by. From Home open Give money:
     "‹ Funds" goes to Funds. Log out: no `/me`.
   - Group 17: with Home open as Hijam, showing Maruf's waiting groceries,
     edit them as Maruf in another browser. As Hijam, Confirm: the row says
     they were edited and shows the new amount; Confirm again confirms it.
   - Enter October 2026's groceries and meals: ৳97.48 per meal and each
     member's meal cost match the spreadsheet.
2. **Responsive:** Expenses (both tabs, the Add groceries form), Give money,
   Hand over cash, Settings → Funds, Home with the "you hold" cards and Needs
   you, and the reject dialog, at **320 px / 768 px / 1280 px**, in light and
   dark: nothing overflows, tables scroll or stack on a phone, money stays
   right-aligned.
3. **Keyboard only:** add groceries with a receipt, confirm and reject from
   Needs you, withdraw, put money in, give money, hand over, choose keepers;
   Escape closes each dialog and focus returns to its button.
4. **Polish:** Lighthouse accessibility 100 on Expenses, Funds, Give money,
   Hand over and Settings → Funds; a screen reader reads each amount with
   its taka sign and status; empty states (no groceries this month, nobody
   holding cash, no shoppers) read well.

## Done means

- Every automated check above passes and every manual check is done.
- `specs/data-model.md` (`fund`, `fund_keeper` and `entry` marked _built_
  and matching the migrations), `specs/tech-stack.md` (**Decided in
  Phase 4**, the `ledger` module, known limitations), `README.md` if setup
  changed, `specs/roadmap.md` (Phase 4 complete), `colivo-design/requirements.md`
  (change lines where the build differs) and `CHANGELOG.md` are updated.
- `api/openapi.json` is current.
- No secrets, `.env` or database files are committed.
