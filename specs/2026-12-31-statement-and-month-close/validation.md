# Phase 6 — Statement and Month Close: Validation

Setup from a clean checkout: `cp .env.example .env`, `docker compose up -d`,
`cd backend && uv sync && uv run alembic upgrade head`,
`cd web && pnpm install --frozen-lockfile`. `alembic upgrade head` must
apply this phase's migrations cleanly to a Phase 5 database that has two
homes, bills paid, part paid and unpaid over two months, estimates, money in
every state, returns, corrections, an expense in parts, new funds and a
landlord's rent change. Every Phase 5 row is unchanged and every month is
open.

## Behaviours

**Gate 1** of [testing-workflow.md](../testing-workflow.md#spec-time-feature-spec),
approved on 31 Dec 2026.
Phase 1 to 5 behaviours still hold, except where a behaviour below names the
one it changes.

### Unpaid bills stay until paid (group 2)

- B1 — From the 1st of a month, To pay lists what the home still owes from
  every earlier month under "From \<month>", oldest first: bills entered, and
  the Landlord rent and estimates of that month nobody entered, tagged
  Estimated. [backend] [web]
- B2 — An earlier bill leaves To pay only once it is paid in full. Part paid,
  it shows what is left, however many months pass. [backend] [web]
- B3 — The owner or a manager pays an earlier month's Estimated line from the
  new month: they enter the real amount, it becomes that earlier month's bill,
  and the payment is dated in the new month. The new month's own estimate of
  that bill stays. [backend] [web]
- B4 — Total to pay, Short by, Expenses' Still to pay and Home's Bills to pay
  include the earlier Estimated lines. [backend] [web]
- B5 — A payment of an earlier month's bill is marked with that month on
  Expenses, as in "December's bill". [web]
- B6 — To pay asks the database the same number of questions however many
  earlier months there are. [backend]

### Statement (group 3)

- B7 — Everyone in the home opens Statement for any month from the home's
  first to this one: each member's room, meals, meal cost, prepaid, postpaid,
  rent, total cost, paid and balance, and the totals. [backend] [web]
- B8 — A member's meal cost is their confirmed meals, guests included, times
  the cost per meal, rounded to the paisa. With no meals or no groceries it is
  ৳0. [backend]
- B9 — A bill is shared equally between those who had a room in its month, for
  the full month even if they lived there one day of it. The shares add up to
  the bill exactly; left-over paisa go to the member who joined first.
  [backend]
- B10 — A bill counts in its own month, paid or not. December's bill paid in
  January is in December's statement and not in January's. [backend]
- B11 — A bill type with only an estimate is charged at it and marked
  Estimated, until the real bill is entered or a bill paid on the spot is
  confirmed. [backend] [web]
- B12 — Rent is the room's rent shared by the people in it that month, or the
  landlord's rent shared equally, as the home rules said for that month.
  [backend]
- B13 — A member with no room pays only for their meals, unless they are
  included in a bill. [backend]
- B14 — When the members' rent doesn't add up to the landlord's, Statement
  shows the gap and that the home fund covers it, and nobody is charged for
  it. [backend] [web]
- B15 — Paid is the member's own confirmed money that month, less returns; a
  confirmed refund lowers their balance. Waiting and rejected entries don't
  count. [backend]
- B16 — Statement says the books balance when what the members are charged and
  what the home fund covers add up to what the month cost, or by how much they
  don't, as when nobody shares a bill. [backend] [web]
- B17 — October 2026 entered in Colivo gives the spreadsheet's figures: cost
  per meal ৳97.48, Rabbi +৳293.65 and Hijam +৳3,713.77, each column included.
  [backend]
- B18 — A month before the home's first or after this one is refused (400),
  and another home's figures are never shown. [backend]

### My bill and balances (group 4)

- B19 — My bill shows what I owe or my credit, my costs by purpose, and each
  payment that counts with a link to its entry. It adds up to my line on
  Statement. [backend] [web]
- B20 — A return has its own line on My bill, and a waiting entry is marked
  Pending and doesn't count. [backend] [web]
- B21 — The owner and managers see the same for any member on the member's
  page. A member asking for another member's is refused (403); another home's
  member isn't found (404). [backend] [web]
- B22 — Home shows my balance. For the owner and managers it also shows every
  member's balance and the month's Utilities and Rent. [backend] [web]
- B23 — Refunding a member more than their credit shows a warning, and can
  still be saved. [web]

### One month's estimate (group 5)

- B24 — The owner or a manager changes a bill's estimate for one month on To
  pay. The default and the other months stay. [backend] [web]
- B25 — They set no estimate for one month: the bill isn't charged or listed
  that month until a real one is entered. They can go back to the default.
  [backend] [web]
- B26 — A new default estimate counts from this month; an earlier month still
  open keeps the one it had. [backend]
- B27 — Refused: a member (403); Landlord rent, and a month after the next
  (400); ৳0 or less (422). [backend]
- B28 — Each change of an estimate keeps who, when, and the old and new
  amount. A bill has one estimate per month even when two are saved at once.
  [backend]

### Starting balances (group 6)

- B29 — The owner or a manager enters each member's balance (Owes, Credit or
  Zero), each holder's cash in each fund, money with shoppers, and unpaid
  bills, for the end of the month before the home's first. [backend] [web]
- B30 — The first month starts with those balances ("Credit from September")
  and that cash, which can be spent, given and handed over as any other.
  [backend] [web]
- B31 — Those unpaid bills are on To pay under "From September" until paid, and
  are never charged to members. [backend] [web]
- B32 — Starting balances can be changed until the first month is closed, and
  are then refused (400). Every change keeps its history. [backend] [web]
- B33 — A holder's starting cash can't go below what has been spent or given
  from it, nor a bill below what is paid on it (400). [backend]
- B34 — Only someone who can hold a fund is given its cash (400), only the
  owner and managers save (403), and another home's member, fund or bill type
  isn't found (404). Members read the page. [backend] [web]
- B35 — With September's ৳270.93 credit, October 2026 gives Maruf −৳1,240.00,
  beside B17's figures. [backend]

### Before closing and Close (group 7)

- B36 — Before closing lists each thing to look at with its count or amount and
  a link: days without meals, sessions not confirmed, requests not answered,
  the books, members who owe, unpaid bills, bills on an estimate, money with
  shoppers, everything waiting for a confirmation, and each holder's cash.
  [backend] [web]
- B37 — A month can be closed with warnings. The confirmation first shows what
  moves into the next month and that it can't be undone. [web]
- B38 — A month can be closed only after its last day in the home's time zone,
  and only when every earlier month is closed (400). [backend] [web]
- B39 — After the close, each member's balance is the next month's "Credit
  from" or "Due from", counted in it once. [backend] [web]
- B40 — Closing confirms the sessions not confirmed as they were logged, usual
  meals included, and their meals count. [backend]
- B41 — Closing enters each Estimated line, Landlord rent included, as a bill
  of that month marked Estimated. It stays on To pay until paid. [backend]
- B42 — Every holder's cash, every shopper's money and every bill still to pay
  is the same just before and just after the close. [backend]
- B43 — Closing declines the month's open meal change and away requests.
  [backend]
- B44 — Two people closing the same month at once close it once; the second is
  told it is already closed (409). [backend]
- B45 — An expense saved while the month is being closed is either in it or
  refused, never saved and left out. [backend]
- B46 — A closed month takes no new expense, money movement or bill (400,
  naming the month and the first open one), and the forms offer no date in
  it. [backend] [web]
- B47 — Meals, stays, away days and a member's leaving or joining can't be
  changed on a closed month's days (400). [backend] [web]
- B48 — A room's rent edited later counts from the oldest open month; the
  closed month keeps its own. [backend]
- B49 — A closed month's statement stays the same when a bill type's group, a
  room, a rent or a member's name is changed later, except for the name shown.
  [backend]
- B50 — Only the owner and managers see the checklist and close a month (403).
  [backend] [web]
- B51 — A member who left with a balance stays on later statements with it,
  and is charged nothing more. [backend]
- B52 — Every closed line adds up to its balance; the database refuses one that
  doesn't. [backend]

### Previous month balances (group 8)

- B53 — Everyone sees, for each closed month, the credits and dues, each fund's
  cash and who held it, money with shoppers, and the unpaid bills carried.
  Nothing on it can be edited. [backend] [web]
- B54 — A carried bill shows there when it has been paid since. [backend] [web]
- B55 — What a closed month carried never changes, whatever is corrected
  later. [backend]
- B56 — Statement and My bill open any closed month, marked Closed with who and
  when. [backend] [web]
- B57 — Home shows the owner and managers what the month opened with, and
  Close \<month> once a month can be closed. [backend] [web]
- B58 — Before the first close the page says so and links to Starting balances;
  a month not closed isn't found (404). [backend] [web]

### After closing (group 9)

- B59 — The owner or a manager corrects an entry of a closed month with a
  reason. That month's statement shows the corrected figures, marked
  Corrected, and each member's difference is a line in the oldest open month,
  as "October correction". [backend] [web]
- B60 — A member's correction or return of a closed month's entry does the
  same once it is confirmed, and nothing before. [backend] [web]
- B61 — An entry that was waiting when its month closed is confirmed later as
  a correction of that month. Rejected or withdrawn, it changes no balance.
  [backend] [web]
- B62 — The real bill of a closed estimate is entered on To pay. November's
  cook estimated ৳2,500 and really ৳2,800, for 3 members, adds "November cook
  adjustment" ৳100 to what each owes in the open month, and To pay shows what
  is left of ৳2,800. [backend] [web]
- B63 — A real bill of the same amount only stops being Estimated. One below
  what is already paid is refused (400). [backend]
- B64 — A carried bill the home doesn't owe is removed with a reason while
  nothing is paid or waiting on it, and the members charged get their shares
  back. [backend] [web]
- B65 — With October and November closed, a correction of October goes into
  December. November's statement doesn't change. [backend]
- B66 — Paying a carried bill changes nobody's balance, except a member's who
  paid it from their pocket. [backend]
- B67 — Refused in a closed month: deleting groceries, and a correction that
  moves an entry's date into or out of it (400). [backend] [web]
- B68 — Each adjustment names what caused it and links to it. Added to what was
  carried, they always give the closed month's corrected balance. [backend]
  [web]
- B69 — A member who has left gets their share of a difference too. [backend]

### Custom deals and members with no room (group 10)

- B70 — The owner or a manager sets a fixed amount for a member and a bill
  type, from this month or the next, with a reason. The others share the rest
  equally, and a preview shows it first: Internet ৳1,050 with Maruf at ৳200 is
  ৳425 each for the other two. [backend] [web]
- B71 — Statement and My bill mark a share that is a deal. [backend] [web]
- B72 — Deals that add up to more than the bill or its estimate are refused
  (400), and so is an estimate below its deals. [backend] [web]
- B73 — If the real bill is smaller than its deals, the deals come down in
  proportion and the others pay ৳0. [backend]
- B74 — When everyone who shares a bill has a deal, what is left shows as
  covered by the home fund. [backend] [web]
- B75 — A deal is stopped from this month or the next. A member has one running
  deal per bill type, even when two are saved at once (409). [backend] [web]
- B76 — Deals can't start or stop in a closed month (400), and a real bill that
  comes after the close keeps that month's deals. [backend]
- B77 — The owner includes a member with no room in all bills or chosen ones
  from this month, and the others pay less. It ends when they get a room or
  leave. [backend] [web]
- B78 — A member sees the deals but can't change them (403); a manager can't
  change what a member with no room shares (403). [backend] [web]

### Rent page and rent changes (group 11)

- B79 — Everyone sees, for a month, what the landlord asks and if it is paid,
  what the members pay, the gap and who covers it, and each member's rent with
  Paid, Part paid or Not paid. [backend] [web]
- B80 — The owner or a manager changes the home's rent from a month, shared as
  the same amount each or the same percent: ৳40,000 to ৳44,000 for 4 members is
  ৳1,000 more each, or 10% more each. [backend] [web]
- B81 — They raise or lower one room's rent; only the people in it change.
  [backend] [web]
- B82 — They raise or lower one member's rent; only that member changes, and a
  later change of the home or the room leaves it. [backend] [web]
- B83 — The gap a room or member change makes is shared by the others equally,
  by the others in proportion to their rent, or covered by the home fund, as
  chosen. The members changed don't pay it: ৳1,200 less with 4 others is ৳300
  more each. [backend] [web]
- B84 — Before saving, a preview shows each member's rent now, new and the
  change, and the gap. [backend] [web]
- B85 — A change needs a reason (422), starts in an open month up to 12 months
  ahead, and leaves no rent below ৳0 (400). Ask members isn't offered (400).
  [backend] [web]
- B86 — Under Everyone equally, a change of the landlord's rent is shared
  equally by itself, and one room can't be changed (400). [backend] [web]
- B87 — A change still to come is removed with all its parts; one that has
  started can't be (400). [backend] [web]
- B88 — My bill lists each change of my rent with its month, reason and how it
  was shared. The Rent page lists the home's. [backend] [web]
- B89 — A manager can change rent (Phase 2 allowed only the owner); a member
  can't (403). [backend] [web]

### Rent for the days stayed (group 12)

- B90 — The owner or a manager charges a member by days stayed for one open
  month: ৳3,000 of rent for 10 of 30 days is ৳1,000. [backend] [web]
- B91 — The others in the room cover the rest equally, or everyone who shares
  the rent under Everyone equally. With no one else in the room, the home fund
  covers it. [backend]
- B92 — It covers exactly that month, can be taken back while the month is
  open, and follows a stay that is corrected. [backend] [web]
- B93 — Refused: a closed month, a member with no rent that month (400), and a
  member doing it (403). [backend]

## Automated checks

| Check                     | Command                                                                                                | Pass criteria                                                                                                                                                                                         |
| ------------------------- | ------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Fast tests                | `make test-fast`                                                                                       | All pass, inside each part's time budget as measured in group 1                                                                                                                                       |
| All tests with end-to-end | `docker compose up -d && make test`                                                                    | All pass, every earlier journey and `web/e2e/month-close.spec.ts`; none skipped                                                                                                                       |
| Lint                      | `make lint`                                                                                            | Ruff, pyright, ESLint, ember-template-lint, Stylelint, Glint clean                                                                                                                                    |
| Format                    | `make format-check`                                                                                    | Ruff format and Prettier report no changes                                                                                                                                                            |
| No missing migration      | `make backend-migrations-check` (back up the dev database first)                                       | "No new upgrade operations detected"                                                                                                                                                                  |
| Migrations up and down    | `cd backend && uv run alembic downgrade base && uv run alembic upgrade head` on the test database      | Both succeed                                                                                                                                                                                          |
| Phase 5 data migrates     | `alembic downgrade c7f2a9d4e156` (Phase 5's head), seed the homes above, `alembic upgrade head`        | Succeeds; every Phase 5 row unchanged; no month closed                                                                                                                                                |
| Value sets match enums    | `test_every_check_matches_its_enum`                                                                    | Passes, with `EntryKind.OPENING`, the rent change's scope and split, the gap policy without Ask members, and the new `ChangeEntity` values                                                            |
| **October 2026 replay**   | `backend/tests/statements/test_october.py`                                                             | Entered through the service functions, it gives every column of the sheet for Rabbi and Hijam and −৳1,240.00 for Maruf (B17, B35); after the close, November opens with the same balances             |
| **Trial close**           | On a copy of the development database, never the real one: each home's oldest finished month is closed | For each home, cash per holder, money with shoppers and the total to pay are the same before and after; every line adds up; the books balance, or the page names why not. The counts go in `tests.md` |
| Contract and web types    | `make api-export api-types && git diff --exit-code api/ web/app/data/types/`                           | No diff                                                                                                                                                                                               |
| Web build                 | `cd web && pnpm build`                                                                                 | Succeeds                                                                                                                                                                                              |
| Security review           | `/security-review` on the branch                                                                       | No open high or medium finding; each fixed or explained in the pull request                                                                                                                           |
| CI                        | `CI OK` on the pull request                                                                            | Green                                                                                                                                                                                                 |

## TDD record

Every group's section in `tests.md` (groups 2 to 12) is complete: each
selected test is ✅, each unticked test has its reason, and no `xfail` or
`test.todo` mark is left. Every earlier test this phase changes is named there
with what changed and why, and was approved at Gate 2. Expected: Phase 2's
refusal of a manager changing rent (B89) and its rent share endpoint (B77),
Phase 5's To pay with no earlier Estimated line (B1), and the exact fields of
`/home/summary`. Groups 1 and 13 have no behaviours of their own.

## Manual checks

1. **End-to-end walkthrough against the design**, as Rabbi (owner, Room A),
   Hijam (manager, Room B) and Maruf (member, Room B), in a home whose last
   month is over:
   - **Unpaid bills** (`WebBillsToPay.html`): on this month's To pay, last
     month's Landlord rent, cook's estimate and a part-paid gas bill are under
     "From \<month>". Pay half the gas: the rest stays. Pay the cook at its
     real price: it leaves, and this month's cook estimate is still there.
   - **Statement** and **My bill** (`WebStatement.html`, `WebMyBill.html`): as
     Maruf, both open and agree; Hijam's My bill doesn't. As Rabbi, Maruf's
     page shows what he owes and paid.
   - **Estimate:** change the cook's for this month only; Statement follows and
     Bill types keeps the default.
   - **Starting balances** (`WebSetStart.html`): in a new home, enter October
     2026's opening figures; the first month shows them.
   - **Close** (`WebCloseCheck.html`): with a session not confirmed, a payment
     waiting and money with Maruf, read the checklist, follow each link, then
     Close anyway. Time it: under 10 minutes.
   - **Previous month balances** (`WebPrevMonth.html`): the same figures as the
     confirmation showed. The unpaid bills are still on To pay; pay one, and
     nobody's bill changes.
   - **After closing:** confirm the payment that waited, correct a grocery
     entry, and enter the cook's real bill. Each shows as its own line on this
     month's My bill, and the closed statement says Corrected.
   - **Deals** (`WebSetDeals.html`): Maruf at ৳200 for the internet; check the
     preview, then Statement.
   - **Rent** (`WebRent.html`, `mobile/ChangeRent.html`): one change each for
     the home, Room B and Hijam, with each way of covering the gap; remove one
     still to come. Charge Maruf by days stayed.
2. **Responsive:** Statement, My bill, Before closing, Previous month
   balances, Starting balances, Custom deals, Rent, To pay, a member's page and
   Home at **320 px / 768 px / 1280 px**, in light (the app has no dark theme
   yet): no page scrolls sideways, wide tables scroll in their own box, and
   money stays right-aligned.
3. **Keyboard only:** close a month, enter starting balances, set and stop a
   deal, change rent, and enter a real bill. Escape closes each popup and focus
   returns to its button.
4. **Polish:** Lighthouse accessibility 100 on each new page. A screen reader
   reads each amount with its sign, and the tags Estimated, Deal, Corrected and
   Pending. Empty states read well: no bills, no deals, no closed month.

## Done means

- Every automated check above passes and every manual check is done.
- `specs/data-model.md` (this phase's tables marked _built_ and matching the
  migrations), `specs/tech-stack.md` (**Decided in Phase 6**, resolved
  limitations removed), `README.md` if setup changed, `specs/roadmap.md`
  (Phase 6 complete), `colivo-design/requirements.md` (change lines where the
  build differs) and `CHANGELOG.md` are updated.
- `api/openapi.json` is current.
- No secrets, `.env` or database files are committed, the trial close's copy
  included.
