# Phase 6 — Statement and Month Close: Requirements

## Context

Phase 6 follows Phase 5 in the [roadmap](../roadmap.md). Phases 1 to 3c
delivered members and their stays, rooms and rent, bill types with estimates,
meals and away days. Phases 4 and 5 delivered the money: groceries, bills,
the funds and who holds their cash, payments, returns, corrections and
refunds, on two pages, **Expenses** and **Funds**.

So far Colivo records what happened. This phase works out **what each member
owes**, and closes the month:

- **Unpaid bills stay until paid** (asked for by the user on 31 Dec 2026):
  everything the home still owes from earlier months is on the new month's To
  pay from the 1st, and is paid from there.
- **Statement and My bill:** every member's meals, bills, rent, payments and
  balance, live while the month is open.
- **Month close:** a checklist, one Close button, and balances, cash, money
  with shoppers and unpaid bills carried into the next month.
- **After closing:** a closed month is never reopened. A correction, or the
  real bill replacing an estimate, puts each member's difference in the open
  month.
- **Starting balances**, **custom deals**, **members with no room** and
  **rent changes**.

It serves these promises of the [mission](../mission.md): October 2026 gives
the same balances as the spreadsheet to the paisa, unpaid bills are never
charged twice, and closing a month takes under 10 minutes.

**What Phase 5 already does, and what is missing.** A bill entered and not
fully paid already shows under "From \<month>". A line that is only worked
out, Landlord rent or a default estimate, is shown for the month looked at
and no other. So December's rent leaves To pay on 1 January if nobody entered
it as a bill. Group 2 fixes that first.

Design references:

- `colivo-design/web/WebStatement.html`: Statement and Before closing.
- `colivo-design/web/WebMyBill.html`: My bill.
- `colivo-design/web/WebCloseCheck.html`: Before closing the month.
- `colivo-design/web/WebPrevMonth.html`: Previous month balances.
- `colivo-design/web/WebBillsToPay.html`: bills "From September".
- `colivo-design/web/WebUtilities.html`: one month's estimate.
- `colivo-design/web/WebSetStart.html`: Starting balances.
- `colivo-design/web/WebSetDeals.html`: Custom deals.
- `colivo-design/web/WebRent.html`, and
  `colivo-design/mobile/ChangeRent.html` for the room and member choices.
- `colivo-design/web/WebMemberDetail.html`: what a member owes and paid.
- `colivo-design/web/WebDashboard.html`, `WebManagerHome.html`,
  `WebMemberHome.html`: Home's balance, Utilities and Rent cards, and Close.

Technical rules: [tech-stack.md](../tech-stack.md); schema:
[data-model.md](../data-model.md).

## Scope

**In scope**

- **Unpaid bills stay until paid**, worked-out ones included
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Statement** for every member, and **My bill**
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Balances** on Home and a member's page, and the warning on a refund above
  a member's credit
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **One month's estimate**, without changing the default
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Starting balances**, typed once
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Before closing** checklist and **Close**
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Previous month balances**, view only
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Corrections, returns, late confirmations and real bills** of a closed
  month ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Custom deals**, and **members with no room** sharing all or some bills
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Rent page** and **rent changes** for the home, a room or a member
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Rent for the days stayed**, for one member and one month
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).

**Out of scope**

- Deposits, the home fund's reserved cash, notice, final settlement and Past
  members' records: Phase 7. Free to spend stays all the home fund's cash.
- The **Ask members** rent gap policy, which needs each member to agree in
  the app: Phase 8, with the Inbox. Until then a rent change uses another
  policy.
- Notifications ("the owner corrected your October groceries"): Phase 8.
- Exporting a statement and importing starting balances from a file:
  [roadmap.md → Later](../roadmap.md#later-out-of-v1-scope).
- A separate Utilities page: its parts are on To pay, Statement and My bill.
- Reopening a closed month, ever (FR-89).
- Adding a new entry, or changing meals, stays, away days, deals or rent, in
  a closed month.
- The mobile app: Phase 10.

## Features

### Unpaid bills stay until paid (group 2)

Who: everyone reads To pay; the owner and managers enter bills; whoever holds
fund cash pays them, as in Phase 5.

- From the 1st, To pay lists **everything still owed from every earlier
  month** under "From December", oldest month first: entered bills with
  something left, and that month's Landlord rent and estimates nobody has
  entered. The last are tagged **Estimated**. Nothing waits for the close.
- A line leaves **only when it is paid in full**. A part payment leaves the
  rest. It stays through as many months as it takes.
- **Paying an earlier month's Estimated line** (the owner and managers) asks
  for the real amount first, as today's lines do. That becomes December's
  bill, and the payment, dated in January, pays it. January's own estimate of
  the same bill is untouched.
- **A bill is charged in its own month** and nowhere else (FR-99). Paying
  December's gas in January lowers January's cash, or credits the member who
  paid from their pocket in January. It is never January's expense on the
  Statement. Expenses, which lists money that left the home, still lists the
  payment in January, marked "December's bill".
- Total to pay, Short by, Expenses' Still to pay and Home's Bills to pay count
  these lines too.

### Statement (group 3)

Who: everyone reads it, every member's figures included; nobody edits it.

- **Per member:** room, meals, meal cost, prepaid, postpaid, rent, total
  cost, paid and balance, and an **All** row. The title line has the cost per
  meal, the meals and the groceries. Any month from the home's first to this
  one.
- **Who is on it:** everyone who lived in the home in the month, and anyone
  else with a balance, a payment or an adjustment in it.
- **Meals** (BR-2): billable meals × cost per meal, each member's cost
  rounded to the paisa as in the spreadsheet. The total may differ from the
  groceries by less than one paisa per member.
- **Bills** (BR-4, BR-21): for each bill type, the month's bills owed (paid or
  not) and its confirmed bills paid on the spot, less returns. When there are
  none, the month's estimate, tagged **Estimated**. The amount is split
  equally between those who share it.
- **Columns:** a bill type in the Other group (Household, bulbs) is in
  Prepaid, as in the design. A bill type the home added in the Rent group (a
  garage) is split equally and is in Rent.
- **Rent** (BR-3): by room, the room's rent ÷ the people who had it that
  month; or everyone equally, the landlord's rent ÷ everyone who shares it.
- **Who shares:** members with a room that month, for the full month even if
  they lived there one day of it, and members with no room for the bills they
  are included in.
- **Left-over paisa** of a split go to one member, always the one who joined
  first, so a split adds up to its bill exactly (BR-10).
- **Rent gap:** the landlord's rent less what the members pay is shown as
  "Short ৳1,200 · home fund covers it". A gap there since setup is never
  charged to anyone; a rent change's gap follows its policy (group 11).
- **Paid** (BR-6): the member's own confirmed money in the month: put into a
  fund, or from their pocket for groceries and bills, less returns.
  Confirmed refunds are taken off (BR-7).
- **Books balance** (BR-1): what members are charged, plus what the home fund
  covers, equals what the month cost. The page says so, or says by how much
  it doesn't.

### My bill and balances (group 4)

Who: a member sees their own; the owner and managers see anyone's.

- **My bill:** "December so far · you owe ৳1,240.00", "you have ৳293.65
  credit" or "settled". **Your costs:** meals (count × cost), prepaid,
  postpaid, rent with its room. **What you paid:** each entry with its date and
  method, linking to its page; the balance from the month before; a return on
  its own line; a waiting entry marked **Pending** and not counted.
- **A member's page** gains the same two tables for the owner and managers,
  "What Maruf owes, by purpose" and "What Maruf paid, by purpose".
- **Home:** My balance for everyone; Member balances, Utilities and Rent for
  the owner and managers. All are this month's.
- **Refund a member** warns when the amount is above their credit, and still
  saves (FR-18).

### One month's estimate (group 5)

Who: the owner and managers.

- On To pay, an Estimated line has **Change for December only**: another
  amount, no estimate this month, or back to the default (FR-100). Landlord
  rent has none; it follows the rent.
- From the oldest open month to next month. Every change keeps who, when, and
  the old and new amounts.
- **Changing the default** on Bill types counts from this month. An earlier
  month still open keeps the estimate it had.

### Starting balances (group 6)

Who: the owner and managers enter them; members read them.

- **Settings → Starting balances**, for the end of the month before the home's
  first: each member Owes, Credit or Zero; each holder's cash in each fund;
  money with shoppers; unpaid bills, each marked actual or estimate (FR-24).
- They work as a closed month's do. The first month starts with "Credit from
  September" and the cash, and its To pay lists the bills "From September",
  which are never split again.
- They can be changed until the first month is closed, but not below what has
  been spent from that cash or paid on that bill since.
- **Cash check:** the page shows each holder's line and the totals, to compare
  with the cash in hand.

### Before closing and Close (group 7)

Who: the owner and managers.

- **Before closing December** lists, each with a link to where it is fixed
  (FR-78): days with no meals logged; sessions not confirmed; meal change and
  away requests not answered; whether the books balance; members who owe;
  bills not paid; bills on an estimate; money with shoppers; payments,
  handovers, expenses, returns, corrections and refunds waiting; and each
  holder's cash in each fund.
- Everything on it is a warning. **Close anyway** is always possible.
- **When:** once the month's last day has passed, and oldest month first.
- **The confirmation** shows what moves into January: credits, dues, each
  fund's cash, money with shoppers and unpaid bills. It can't be undone
  (FR-89).
- **Closing, in one transaction:**
  1. confirms the sessions not confirmed, as logged, usual meals included;
  2. declines the meal and away requests still open for its days;
  3. enters each Estimated line as a bill marked estimated, so it stays on To
     pay;
  4. writes each member's line and what is carried;
  5. records each holder's cash and each shopper's money.
- **Cash and unpaid bills are the same just before and just after.** Closing
  moves no money.
- **After it,** that month takes no new expense, money movement or bill, and
  no change of meals, stays, away days, deals or rent. The message names the
  month and the first open one. A room's rent edited later counts from the
  oldest open month, and the closed one keeps its own.
- An entry still waiting stays waiting, in its own month (group 9).

### Previous month balances (group 8)

Who: everyone, view only.

- A tab for each closed month, "Dec → Jan": members' credits and dues, each
  fund's cash and who held it, money with shoppers, and the unpaid bills with
  what has happened since ("paid 3 Jan").
- The figures are what was carried at the close and never change.
- Home says "Opened January with ৳4,120 from December". My bill and Statement
  open any past month.

### After closing (group 9)

Who: the owner and managers correct; a member sends a correction or a return,
as in Phase 5.

- **What can still happen to a closed month:** a correction or a return of its
  entries; a waiting entry confirmed; a real bill replacing an estimate, or a
  bill's wrong amount corrected.
- **What it does** (FR-90, BR-22): the closed month's statement shows the
  corrected figures, marked **Corrected**, and each member's difference goes
  into the **oldest open month** as its own line: "October correction −৳12.00"
  or "November cook adjustment −৳100.00". What was carried stays as it was.
- **A real bill** is entered on To pay's "From November" line. The bill then
  shows the real amount. The same amount only removes the Estimated tag.
- **An entry waiting when its month closed** still belongs to that month.
  Confirmed later, it is a correction of it. Rejected or withdrawn, it changes
  nothing.
- **A carried bill the home doesn't owe** after all (a cook who left) can be
  removed with a reason while nothing is paid or waiting on it. The members
  charged get their shares back the same way.
- **Not possible:** deleting groceries of a closed month (FR-96), or moving an
  entry's date into or out of one.
- A member who has left gets their share too; it waits on their record.

### Custom deals and members with no room (group 10)

Who: the owner and managers set deals; the owner alone says what a member
with no room shares, as in Phase 2.

- **Settings → Custom deals:** a member pays a fixed amount for one bill type,
  from this month or the next, with a reason. The others share the rest
  equally (BR-4). A preview shows everyone's share before and after.
- A deal runs until it is stopped, from this month or the next. A member has
  one running deal per bill type.
- Deals of one bill type can't add up to more than its bill or estimate. If a
  smaller real bill comes later, the deals come down in proportion and the
  others pay ৳0.
- When everyone who shares a bill has a deal, what they don't cover is shown
  as covered by the home fund.
- Statement and My bill mark a share that is a deal.
- **A member with no room:** the owner includes them in all bills or chosen
  ones, not only Landlord rent, from this month. It ends when they get a room
  or leave.

### Rent page and rent changes (group 11)

Who: everyone reads the page; the owner and managers change rent (FR-64).

- **Rent:** what the landlord asks and whether it is paid; what the members
  pay; the gap and who covers it; each room and member with their rent and
  Paid, Part paid or Not paid, from their rent payments that month; and the
  recent changes.
- **Change rent**, up or down, from this month or up to 12 months ahead, with
  a reason and a preview of now, new and change for each member:
  - **Whole home:** the landlord's rent, shared as the same amount each or the
    same percent (BR-19). The home rules' choice is the default.
  - **One room:** shared by the people in it.
  - **One member:** their own rent from then on.
- **The gap a room or member change makes** (BR-20) is covered by the others
  equally, by the others in proportion to their rent, or by the home fund. The
  home rules' policy is the default; a home whose rule is Ask members, or that
  has no rules yet, starts at the home fund. The members changed never pay
  their own gap.
- Under **Everyone equally**, a change of the landlord's rent is shared
  equally by itself, and One room isn't offered, as rooms' rents aren't used.
- A change still to come can be removed, all its parts together.
- **Rent history** on My bill shows a member each change of their rent: date,
  reason and how it was shared (US-C4).

### Rent for the days stayed (group 12)

Who: the owner and managers.

- For one member and one open month, on the Rent page: **Charge by days
  stayed**. They pay their rent × the days they lived in the home ÷ the days
  of the month.
- The others who share that rent cover the rest equally: the others in their
  room, or everyone who shares it under Everyone equally. With no one else in
  the room, the home fund covers it.
- It follows their stay: a stay corrected while the month is open changes the
  amount.

## Screens

Every screen follows its design. The user answered the four questions about
who reads the Statement, Utilities, Rent, and Export and Import on
31 Dec 2026. The other differences follow from earlier decisions and were
approved at Gate 1 on 31 Dec 2026. The product is called "Colivo", not "Mess Manager". Everywhere:
no deposits (Phase 7), no Inbox or Messages (Phase 8), and the earlier phases'
differences still apply.

| Screen                                          | Design file                                                                            | Differences                                                                                                                                                                                                                                                  |
| ----------------------------------------------- | -------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Expenses → To pay                               | `colivo-design/web/WebBillsToPay.html`                                                 | As built in Phase 5. "From \<month>" also lists Estimated lines. **Change for December only** on an Estimated line comes from `WebUtilities.html`. Its note "Members were charged for it in September…" shows under From \<month>                            |
| Statement                                       | `colivo-design/web/WebStatement.html`                                                  | A menu item for every role, read-only _(user, 31 Dec)_. No **Export** _(user, 31 Dec)_. Before closing and Close only for the owner and managers. New: the Estimated, Deal and Corrected tags, and the rent gap line                                         |
| My bill                                         | `colivo-design/web/WebMyBill.html`                                                     | A menu item for every role, as everyone is a member. No Deposit card. "I paid" links to Expenses and "Pay the manager…" to Funds → Put money in, as those pages replaced I paid. New: adjustment lines and rent history                                      |
| Before closing                                  | `colivo-design/web/WebCloseCheck.html`                                                 | No deposit amounts. Requests not answered are listed too. The ✓ by a holder's cash is left out: the amount is shown to compare, and nothing is ticked                                                                                                        |
| Previous month balances                         | `colivo-design/web/WebPrevMonth.html`                                                  | Also lists the home's own funds. No deposit amounts                                                                                                                                                                                                          |
| Utilities                                       | `colivo-design/web/WebUtilities.html`                                                  | Not built as a page _(user, 31 Dec)_: estimates on To pay, shares on Statement and My bill                                                                                                                                                                   |
| Settings · Starting balances                    | `colivo-design/web/WebSetStart.html`                                                   | No **Import from spreadsheet** _(user, 31 Dec)_. Also the home's own funds                                                                                                                                                                                   |
| Settings · Custom deals                         | `colivo-design/web/WebSetDeals.html`                                                   | New: the list of running deals, each with **Stop** (the design shows only the empty state). Rent isn't offered; it is on the Rent page                                                                                                                       |
| Rent                                            | `colivo-design/web/WebRent.html`, `colivo-design/mobile/ChangeRent.html` for the scope | A menu item _(user, 31 Dec)_. No **Ask members** (Phase 8). Change rent opens as a popup, as built in Phase 2. New: recent changes (from `mobile/Rent.html`) and **Charge by days stayed**. Home & landlord keeps the landlord's rent history and links here |
| Member's page                                   | `colivo-design/web/WebMemberDetail.html`                                               | The two money tables join the page built in Phase 3b, for the owner and managers. **Record payment** opens Move money. No Deposit                                                                                                                            |
| Member's page → Edit, for a member with no room | none                                                                                   | The rent choice built in Phase 2 becomes "All bills" or a list of bill types                                                                                                                                                                                 |
| Home                                            | `colivo-design/web/WebDashboard.html`, `WebManagerHome.html`, `WebMemberHome.html`     | My balance, Member balances, Utilities, Rent, "Opened January with…" and **Close December**, which shows only when a month can be closed. Utilities opens the Statement. My meals' cost is on My bill                                                        |
| Refund a member                                 | `colivo-design/web/WebPayments.html`                                                   | The warning line, on Phase 5's Move money form                                                                                                                                                                                                               |

## API

All under `/api/v1/`, answering in the
[`StandardResponse` envelope](../tech-stack.md#api-response-format). A new
module, `statements`, holds the statement, the close, starting balances and
adjustments. Money is sent as text. **Any** is every active member; **Staff**
is the owner and managers. All also answer 401, and 403 `not_in_home`.

| Method | Path                                                                  | Role                  | Request                                                                               | Response                                                                                                                                                                                |
| ------ | --------------------------------------------------------------------- | --------------------- | ------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GET    | `/bills/to-pay` _(changed)_                                           | Any                   | `?month=`                                                                             | `earlier` also has Estimated lines (`bill_id` null). Same for `to_pay` in `/entries/summary` and `bills_to_pay` in `/home/summary`                                                      |
| GET    | `/statements`                                                         | Any                   | `?month=`                                                                             | 200 `StatementOut`: the months offered and which are closed, cost per meal, meals, groceries, a line per member, totals, the rent gap, whether the books balance; 400 month not offered |
| GET    | `/statements/members/{membership_id}`                                 | Own; Staff for anyone | `?month=`                                                                             | 200 `MemberBillOut`: costs, credits with their entries, adjustments, balance, rent history; 400; 403 another member's; 404 another home's                                               |
| GET    | `/home/summary` _(changed)_                                           | Any                   | —                                                                                     | Gains `my_balance`, and for Staff `balances`, `utilities`, `rent`, `opened_with`, `month_to_close`                                                                                      |
| POST   | `/entries/refund` _(changed)_                                         | Staff                 | as built                                                                              | Unchanged; the form reads the member's balance from `/statements/members/{membership_id}`                                                                                               |
| PUT    | `/bill-categories/{bill_id}/estimates/{month}`                        | Staff                 | `amount` (null: none this month)                                                      | 200 the month's To pay; 400 closed or later than next month, Landlord rent, below its deals; 404; 422                                                                                   |
| DELETE | `/bill-categories/{bill_id}/estimates/{month}`                        | Staff                 | —                                                                                     | 200 the month's To pay, back at the default; 400 closed; 404                                                                                                                            |
| GET    | `/starting-balances`                                                  | Any                   | —                                                                                     | 200 the month they are for, members, cash, shoppers, bills, and whether they can be changed                                                                                             |
| PUT    | `/starting-balances`                                                  | Staff                 | `members`, `cash`, `shoppers`, `bills`                                                | 200 the same; 400 first month closed, below what was spent or paid, someone who can't hold the fund; 404 another home's id; 422                                                         |
| GET    | `/months/{month}/checklist`                                           | Staff                 | —                                                                                     | 200 each check with its state, count, amount and what it names, and what moves on; 400 month not offered; 409 already closed                                                            |
| POST   | `/months/{month}/close`                                               | Staff                 | —                                                                                     | 201 what was carried; 400 not over yet, or an earlier month is open; 409 already closed                                                                                                 |
| GET    | `/months/{month}/carried`                                             | Any                   | —                                                                                     | 200 `CarriedOut`: credits, dues, cash, shoppers, bills; 404 not closed                                                                                                                  |
| PUT    | `/bills/{bill_id}` _(changed)_                                        | Staff                 | as built                                                                              | On a closed month's bill, the difference becomes adjustments and `estimated` ends; 400 below what is paid                                                                               |
| POST   | `/bills/{bill_id}/remove` _(changed)_                                 | Staff                 | as built; `reason` needed for a closed month's                                        | Same                                                                                                                                                                                    |
| POST   | `/entries/{entry_id}/corrections`, `/returns`, `/confirm` _(changed)_ | as built              | as built                                                                              | On a closed month's entry, adjustments are written; 400 a date moved into or out of a closed month                                                                                      |
| GET    | `/deals`                                                              | Any                   | —                                                                                     | 200 running deals and those to come                                                                                                                                                     |
| POST   | `/deals/preview`                                                      | Staff                 | `membership_id`, `bill_category_id`, `amount`, `starts_on`                            | 200 each member's share now and new; 400 above the bill; 404; 422                                                                                                                       |
| POST   | `/deals`                                                              | Staff                 | the same and `reason`                                                                 | 201 the deal; 400 above the bill, closed month, doesn't share it, Landlord rent; 404; 409 has one; 422                                                                                  |
| POST   | `/deals/{deal_id}/stop`                                               | Staff                 | `ends_on`                                                                             | 200 the deal; 400 closed month; 404; 409 already stopped                                                                                                                                |
| PUT    | `/members/{member_id}/bill-shares`                                    | Owner                 | `all_bills`, or `bill_category_ids`                                                   | 200 the member; 400 has a room; 404. Replaces `/members/{member_id}/rent-share`                                                                                                         |
| GET    | `/rent`                                                               | Any                   | `?month=`                                                                             | 200 the landlord's rent, members' rent, gap, each room and member with their paid state, changes and those to come; 400                                                                 |
| POST   | `/rent/changes/preview`                                               | Staff                 | `scope`, `room_id` or `membership_id`, `change`, `starts_on`, `split` or `gap_policy` | 200 now, new and change for each member, the gap; 400; 404; 422                                                                                                                         |
| POST   | `/rent/changes`                                                       | Staff                 | the same and `reason`                                                                 | 201 the change; 400 closed or too far ahead, below ৳0, Ask members, a room under Everyone equally; 404; 422. Replaces `POST /home/rent-changes`                                         |
| DELETE | `/rent/changes/{change_id}`                                           | Staff                 | —                                                                                     | 200 the rent; 400 already started; 404. Replaces `DELETE /home/rent-changes/{month}`                                                                                                    |
| PUT    | `/rent/days/{membership_id}/{month}`                                  | Staff                 | `by_days`, `reason`                                                                   | 200 the month's rent; 400 closed, no rent that month; 404; 422                                                                                                                          |

Every request that writes into a month also answers **400 "October 2026 is
closed. Use November 2026 or later."**

## Data model changes

The full tables and the ER diagram are in [data-model.md](../data-model.md);
the choices are in its
[Statement, month close and charges](../data-model.md#statement-month-close-and-charges-agreed-31-dec-2026).
Agreed at Gate 0 on 31 Dec 2026.

| Group | Change                                                                                                                                                               | Migration                   |
| ----- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------- |
| 2–4   | None                                                                                                                                                                 | —                           |
| 5     | New `bill_estimate`; `change_log` gains `bill_estimate`                                                                                                              | `<rev>_month_estimates.py`  |
| 6     | New `closed_month`, `statement_line`, `carried_cash`; `entry` gains kind `opening`; `bill` gains `estimated`; `change_log` gains `closed_month` and `statement_line` | `<rev>_closed_months.py`    |
| 7, 8  | None                                                                                                                                                                 | —                           |
| 9     | New `adjustment`                                                                                                                                                     | `<rev>_adjustments.py`      |
| 10    | New `charge_override`; `change_log` gains `charge_override`. `expense_share` takes any bill type, with no change to it                                               | `<rev>_charge_overrides.py` |
| 11    | New `rent_revision`; `home_rent`, `room_rent` and `charge_override` gain `rent_revision_id`; `change_log` gains `rent_revision`                                      | `<rev>_rent_revisions.py`   |
| 12    | None                                                                                                                                                                 | —                           |

- **A closed month stores each member's full line** (1A), so nothing changed
  later can rewrite it.
- **A carried bill is the same `bill` row until it is paid** (2A), so it can't
  be charged twice or disagree with a copy.
- **Differences after closing are `adjustment` rows** (3A): they move no cash,
  can be negative and need no receipt.
- **An entry waiting at the close stays in its month** (4A).
- **One `charge_override`** for deals and one member's rent (5A).
- **Ask members waits for Phase 8** (6A).

## Decisions

| Decision                         | Choice                                                                                                                              | Why                                                                                                                        |
| -------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| Scope                            | All four parts, custom deals and rent changes included                                                                              | User's choice (31 Dec 2026)                                                                                                |
| When unpaid bills carry          | From the 1st, Estimated lines included                                                                                              | User's choice: nothing disappears between the 1st and the close                                                            |
| Order of the groups              | Carried bills → statement → My bill → estimates → starting balances → close → previous months → after closing → deals → rent → days | User's choice: the maths is proven against the spreadsheet before anything can be closed                                   |
| Merge bar                        | Phase 5's checks, the October 2026 replay, and a trial close on a copy of the development database                                  | User's choice: a close can't be undone                                                                                     |
| Data model                       | 1A, 2A, 3A, 4A, 5A, 6A                                                                                                              | User's choice at Gate 0                                                                                                    |
| Who reads the Statement          | Everyone                                                                                                                            | User's choice; the 12 Nov decision. The mission's line is corrected                                                        |
| Utilities, Rent, Export, Import  | No Utilities page; a Rent page; neither Export nor Import                                                                           | User's choice                                                                                                              |
| Another member's My bill         | The owner and managers only                                                                                                         | The Statement shows totals; the list of payments is more personal                                                          |
| Who changes rent                 | The owner or a manager; it was the owner in Phase 2                                                                                 | FR-64 and the mission. Home & landlord's other details stay the owner's                                                    |
| Who shares a bill                | Whoever had a room that month, for the full month                                                                                   | Decided 12 Nov and 3 Dec 2026: no pro-rating but by days stayed                                                            |
| Meal cost                        | Rounded for each member, not spread                                                                                                 | It is what the spreadsheet does; October matches to the paisa                                                              |
| Left-over paisa                  | To the member who joined first                                                                                                      | BR-10 wants one named member; this one never changes                                                                       |
| A bill paid on the spot, waiting | The estimate counts until it is confirmed                                                                                           | Only confirmed money counts (FR-75)                                                                                        |
| Adjustments                      | In the oldest open month                                                                                                            | It is the next to close, and its opening balance comes from the closed one                                                 |
| Removing a carried bill          | Allowed while nothing is paid on it, with a reason                                                                                  | An exception to FR-96: an estimate may never become a bill, and an amount can't be ৳0                                      |
| Requests open at the close       | Declined                                                                                                                            | Their days can't change any more; the checklist names them first                                                           |
| Closing runs in the request      | No background job                                                                                                                   | A home has about 15 members; one transaction takes well under a second. Settles "month close _(to confirm)_" in tech-stack |
| Cash count                       | Shown to compare, not ticked or stored                                                                                              | No rule says what a difference would do; the holder fixes it with an entry                                                 |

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
  transaction. Shares keep full precision until they are rounded once.
- **An open month is worked out, a closed month is read.** One function works
  out a month's lines. The Statement, My bill, the close and a correction all
  use it, so they can't disagree.
- **The close locks the home's row** (`FOR UPDATE`). Every write into a month
  first takes a shared lock on that row and checks the month is open, before
  the locks in Phase 5's order (the entry, the people by id, the bill, the
  fund). So a save is in the month or refused, never lost.
- Every query is scoped to the current home; roles are checked in the router.
- Nothing is erased: edits and deletes keep history in `change_log`.
- The web adds up no money; every total comes from the API.
- `api/openapi.json` is exported and the web types regenerated
  (`make api-types`) after any endpoint change. The mobile client comes with
  Phase 10.
- Config comes from env vars, with `.env.example` updated and no secrets
  committed (this phase adds none).
- Alembic migrations apply cleanly to a Phase 5 database.
