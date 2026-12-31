# Phase 5 — Bills and Payments: Requirements

## Context

Phase 5 follows Phase 4 in the [roadmap](../roadmap.md). Phases 1 to 3c
delivered accounts, members and roles, the home's setup (rooms, rent, rules,
contacts, bill categories with Paid to and default estimates), meals and
the meal grid, corrected stays and away days. Phase 4 wrote the first money:
the `ledger` module with groceries, the grocery fund and the home fund, fund
keepers, money put in, money given to a shopper, split funding, handovers,
the entry page, editing a waiting entry and deleting groceries.

This phase makes **every money movement reported with proof and
confirmed**:

- **I paid:** one page for everything a member pays. Rent, utilities and
  general payments go to a home fund holder who confirms them, with a
  method and a transaction ID. The owner or a manager records a payment for
  a member.
- **Bills:** the bills the home owes (`bill`), **Bills to pay**, paying a
  bill from the home fund, money given to a member to pay a bill, and a
  member reporting a bill they paid.
- **Returns and corrections:** a return or exchange on a grocery or bill
  entry, a member's correction of their own confirmed entry, the owner's or
  a manager's direct correction, fixing and resending a rejected entry, and
  groceries recorded for another member.
- **Refunds:** the home pays a member back; it counts once the member
  confirms they received it.

It serves the [mission](../mission.md)'s promises that "every payment has a
receipt, so 'who paid what' is never argued about" and that members log
their own payments, so the manager no longer types them in. It prepares
Phase 6 (the statement and month close), which reads the same entries and
bills for each member's credits (BR-6) and the bills to pay (BR-9).

Design references:

- `colivo-design/web/WebIPaid.html`: I paid (everyone).
- `colivo-design/web/WebPayments.html`: Record a payment (the owner and
  managers), refunds included.
- `colivo-design/web/WebExpenses.html`: Expenses, its **Bills** tab and the
  "Correction pending" status; the Bills tab's content follows
  `colivo-design/mobile/Bazar.html` (the web design has none).
- `colivo-design/web/WebBillsToPay.html`: Bills to pay.
- `colivo-design/web/WebGiveMoney.html`: Give money, the **To pay a bill**
  half.
- `colivo-design/web/WebPayBill.html`: I paid a bill.
- `colivo-design/web/WebReturn.html`: Return or exchange.
- `colivo-design/web/WebEntryHistory.html`: the entry page, its **Return or
  exchange** and **Edit** / "Send correction" on a confirmed entry.
- `colivo-design/web/WebReject.html`: the reject dialog, now with "fix it
  and send again".
- `colivo-design/web/WebMyInbox.html`, `WebInbox.html`: what needs a member
  or a holder (a refund to confirm, a correction or a return to confirm, a
  payment to fix); shown on Home's Needs you and Your entries until the
  Inbox (Phase 8).
- `colivo-design/web/WebManagerHome.html`, `WebKeeperHome.html`,
  `WebMemberHome.html`: Home's Quick actions (Record payment, Bills to pay),
  Needs you and Your entries.

Technical rules: [tech-stack.md](../tech-stack.md); schema:
[data-model.md](../data-model.md).

**Added on 24 Dec 2026 (groups 10–12), before the merge.** Groups 2 to 8
spread the forms over seven pages, and I paid mixed two different things:
money that leaves the home and money that stays with someone in it. The user
asked for one place for each, with one form each: **Expenses** and **Funds**.
The money rules stay as built; the screens move. The agreed mockup is
[Expenses and Funds](https://claude.ai/artifact/4w5mFau9DUj2VuVoCfBdTW)
(private to the user); what it shows is written out under Features and
Screens.

## Scope

**In scope**

- **I paid:** one page with a purpose picker: rent, prepaid utilities,
  postpaid utilities, general payment, money put into the grocery fund,
  groceries I bought and a bill I paid
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Payments into the home fund:** rent, utilities and general payments name
  the home fund holder who got the money, a method (cash, bKash, Nagad,
  bank) and an optional transaction ID; that holder confirms
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Record a payment:** the owner or a manager records a payment for any
  current member, received by themselves or another holder
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Bills:** the owner or a manager adds the home's bills (not paid yet, or
  paid by a member, from the home fund, or split) on Expenses → Bills
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Bills to pay:** what the home still owes, whom to, the free-to-spend
  cash and "Short by"; Landlord rent and default estimates tagged
  **Estimated**; earlier months' unpaid bills as "From \<month>"
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Paying a bill:** a home fund holder marks a bill paid from the cash they
  hold, or gives money to a member to pay it; the member reports it paid on
  I paid a bill, from money given, their pocket or both
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Bills paid on the spot:** a member reports a bill they paid themselves
  (Household things, an internet top-up)
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Fix and resend:** the sender fixes a rejected entry and sends it again
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Groceries for another member:** a member records groceries another
  member bought; the owner or a manager confirms
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Return or exchange** on a confirmed grocery or bill-paid-on-the-spot
  entry ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Corrections** of confirmed groceries, bills paid and payments in: a
  member's correction for confirmation, and the owner's or a manager's
  direct **Edit** ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Refunds:** the owner or a manager pays a member back from the home fund
  cash they hold; the member confirms receiving it, or answers "Not
  received" ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Telling members:** Home's Your entries and Needs you show corrections,
  returns, refunds and groceries recorded for someone, as in Phase 4
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).

- **Expenses in one place** (group 10): one list and one **Add expense**
  form for groceries, bills and household things; priced items for household
  things; a bill that isn't in our bills, saved to them if wanted
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Funds in one place** (group 11): who holds the cash, one list and one
  **Move money** form for money put in, given, handed over and refunded; a
  purpose in the member's own words
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).

- **Funds asks for less** (group 19), **a refund from any fund** (group 20) and
  **new funds** (group 21), from the user's manual check of Funds
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Clearer moves between funds** (group 22) and **money from any fund**
  (group 23), from the user's manual check of new funds
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Many funds on one page** (group 24) and **an expense paid by several people**
  (group 25), from the user's manual checks
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).

**Out of scope**

- Choosing who pays into a fund and collecting a set amount from each: after the MVP
  ([roadmap.md → Later](../roadmap.md#later-out-of-v1-scope)).
- Deposits (I paid's Deposit purpose, Record a payment's Deposit category)
  and the home fund's reserved deposit cash: Phase 7. Until then free to
  spend is the home fund cash every holder holds.
- Member balances (owes, credit, "Balances now", "Credits Maruf's balance",
  FR-18's warning when a refund is above the member's balance), the
  statement, month close, carried bills as stored records, changing one
  month's estimate and the estimate adjustment after close: Phase 6. Earlier
  months' unpaid bills are worked out live until then.
- A member asking to remove a confirmed entry entered twice (FR-103's last
  sentence): later; the owner or a manager deletes it.
- Correcting money given, handovers and refunds; deleting money put in,
  money given, handovers, bills paid, returns and refunds: later (each needs
  a check that nobody's cash goes below ৳0). A wrong give is handed back; a
  wrong refund is answered "Not received".
- Changing an entry's kind by a correction (groceries that should have been
  Household): the owner or a manager deletes the groceries and enters a
  bill.
- Priced item lines on a payment of a bill the home owes (group 10 adds them
  to bills paid on the spot, such as household things).
- The Inbox, notifications and messages: Phase 8.
- The mobile app (`IPaid`, `Payments`, `PayBill`, `BillsToPay`, `GiveBill`,
  `Return`, `Rejected`, `RejectPayment`).

## Features

### I paid and payments into the home fund (group 2)

Who: every member reports their own; the owner and managers record for
anyone (Record a payment).

- **I paid** (`/i-paid`, `WebIPaid.html`): "What did you pay for?" Rent,
  Prepaid utilities, Postpaid utilities, General payment, Put into grocery
  fund, Groceries I bought, A bill I paid (group 4). Groceries and the
  grocery fund open Phase 4's forms on this page; the bill purpose opens I
  paid a bill (group 4).
- **A payment to a person** (rent, utilities, general): amount (above ৳0,
  paisa allowed), method (Cash, bKash, Nagad, Bank; required), transaction
  ID (optional, up to 40 characters), date (from the home's first month to
  today), a receipt (required, FR-74) and **Who got the money?**: the home
  fund's holders, keepers first (Phase 4's order). It is `fund_in` into the
  home fund with `paid_for` (`rent`, `prepaid`, `postpaid`, `general`).
- **Who confirms (FR-75):** the holder who got it. Phase 4's rules stand:
  saved confirmed when the recorder is the holder; when someone else records
  a member's money, that member confirms first, then the holder.
- **Credited** to the member once confirmed (BR-6); counted in the holder's
  home fund cash (BR-23). The home fund now gets cash from members, not only
  from the grocery fund.
- **My recent** on I paid: my entries this month, latest first, with their
  status, each opening its entry page.
- **Record a payment** (`/expenses/payments/new`, `WebPayments.html`; the
  owner and managers): Member, Received by (me, saved now; or another home
  fund holder, who confirms), amount, category (General, Rent, Prepaid
  utility, Postpaid utility; Refund in group 8), method, transaction ID,
  receipt. **Recent payments** lists the month's payments in.
- **Money put into the grocery fund** keeps no purpose; I paid's form may
  also take a method and transaction ID for it.
- **Home's I paid** (Phase 4 group 13) adds my confirmed payments into the
  home fund to its fund part.
- **Removing a holder** stays blocked while a payment to them waits for
  their confirmation (Phase 4's check, now for the home fund too).

### Bills and Bills to pay (group 3)

Who: the owner and managers add and change bills; home fund holders pay
them; everyone reads Expenses → Bills and Bills to pay.

- **A bill** (`bill`): a bill category, the month it is charged in, the
  amount owed (above ৳0), an optional due date and note ("October salary").
  Several bills of one category in a month are allowed.
- **Add a bill** on Expenses → Bills (the owner and managers): Bill, Month,
  Amount, Due date, Note and **Who paid**:
  - **Not paid yet:** a `bill` row; it shows on Bills to pay.
  - **A member:** a bill paid on the spot (`entry` kind `bill`, no `bill`
    row), bought by the member named, from their pocket, credited to them.
  - **The home fund:** paid on the spot by the payer named from the home
    fund cash they hold, or that cash plus their pocket (split, FR-98).
  - A paid bill needs a receipt and records **Paid to** (FR-111), the
    category's contact by default. Saved confirmed (an owner or a manager
    records it).
- **Expenses → Bills:** the month's bills owed, each with what is paid,
  waiting and left (Paid, Part paid, Not paid, Payment waiting), and the
  bills paid on the spot (with their status, like groceries), and the
  month's bills total (worked out in the backend). Filters as Groceries.
- **Bills to pay** (`/bills-to-pay`, `WebBillsToPay.html`), for a month:
  - **Whom we owe:** each bill of the month with something left: bill, its
    class tag, due date, Paid to's name and primary phone, amount left, and
    **Mark paid** and **Give to a member** for home fund holders.
  - **Worked-out lines:** the month's Landlord rent (from the home's rent)
    while the month has no Landlord rent bill or bill paid, and each bill
    category with a default estimate and no bill or bill paid that month,
    tagged **Estimated**. They are not stored until paid or entered.
  - **From \<month>:** bills of earlier months with something left, under
    their month.
  - **Total to pay**, the home fund's **free to spend** (every holder's
    home fund cash; deposits come in Phase 7) and **Short by** when the
    bills are more. Per class: Rent, Prepaid, Postpaid.
  - **Already paid:** the month's bill payments and bills paid on the spot,
    with who paid.
- **Mark paid:** a home fund holder pays a bill from the cash they hold:
  amount (up to what is left of the bill, and up to their cash), date, Paid
  to, receipt. Saved confirmed for the owner or a manager; a home fund
  keeper's waits for the owner or a manager, the cash locked meanwhile. On a
  worked-out line, the dialog first asks the actual amount, which becomes
  the month's bill.
- **Edit and remove a bill** (the owner and managers): amount, due date and
  note change in place, never below what is paid or waiting on it; a bill is
  removed only while nothing on it is paid or waiting. Both are in its
  history (`change_log`, `entity = bill`).
- Groceries are paid from either fund (Phase 4); **bills only from the home
  fund** (held cash or money given) and the payer's pocket.

### Money given for a bill and I paid a bill (group 4)

Who: home fund holders give; any member reports.

- **Give money → To pay a bill** (`WebGiveMoney.html`): Which bill (the
  bills to pay of this and earlier months), Who will pay it (current members
  but me), Amount (defaults to what is left of the bill), never more than I
  hold nor than free to spend. It is a `give` from the home fund naming the
  bill; the member confirms it (Phase 4 group 15).
- **I paid a bill** (`/i-paid/bill`, `WebPayBill.html`): Bill (a bill to
  pay, or a bill category for a bill paid on the spot), amount actually
  paid, Paid from: money given to me (home fund), given money + my pocket,
  or all from my pocket; a receipt. Given money can't be exceeded; the extra
  is the pocket part, credited to me. Waits for the owner or a manager. Once
  confirmed, the bill's left drops; the bill shows Paid when nothing is
  left.
- A **bill paid on the spot** by a member (bulbs, an internet top-up):
  category, amount, what it was (1–200 characters), Paid to, receipt; from
  my pocket or money given from the home fund. Bills never count toward
  the cost per meal.
- **Leftover** money given for a bill is handed back to a home fund holder,
  who confirms it (Phase 4's hand-back, from the home fund).
- **Money with members now** on Give money lists money given for bills
  too, with the bill.

### Fix and resend, groceries for another member (group 5)

- **Fix and send again (FR-91):** the sender of a rejected entry (groceries,
  a payment in, a bill paid) opens it and fixes it: the same fields as
  editing a waiting entry, with a **new receipt** required. It goes back to
  waiting; its history keeps the rejection. Withdraw stays for a rejected
  entry too.
- **Groceries another member bought:** any member records groceries with
  **Bought by** any current member, paid from the buyer's pocket only (no
  fund, no money given). The owner or a manager confirms (not the sender).
  The buyer sees "Maruf added groceries for you ৳450" on Your entries when
  it is added; the buyer and the sender see it when it is confirmed or
  rejected. Changes FR-75's "groceries they bought".

### Return or exchange (group 6)

Who: the person who paid (the entry's member), or the owner or a manager.

- On a **confirmed** grocery entry or bill paid on the spot, the entry
  page's **Return or exchange** (`/expenses/entries/:id/return`,
  `WebReturn.html`): value returned (above ৳0, up to what is left of the
  entry after earlier confirmed and waiting returns), **I took something
  else instead** with what was taken and its price (up to the value
  returned) and its own receipt, a reason (Not needed, Wrong item, Damaged,
  Other) and the shop's return slip or a photo (required).
- **Money back** = returned − taken instead, ৳0 allowed (all of a shop
  credit used).
- **Confirmed by** whoever confirms the original kind (FR-75): the owner or
  a manager; saved confirmed when they record it. A waiting return changes
  no balance; a rejected one follows FR-91.
- Once confirmed, the entry counts **original − money back** in the cost
  per meal or the bills total, and shows "Returned ৳450" linked to the
  return. Money back lowers the payer's **pocket part first**; any shared
  part that comes back returns to the cash it came from (the fund cash they
  hold, or money given to them, which they hand back like leftover).
- Not on payments of a bill on Bills to pay, money put in, money given,
  handovers or refunds.

### Corrections (group 7)

Who: a member for their own entries; the owner and managers for any.

- **What can be corrected:** a confirmed grocery entry, bill paid (on the
  spot or toward a bill) or payment in. The entry page's button reads
  **Send correction** for a member and **Edit** for the owner or a manager.
- **A member's correction (FR-103):** new date, amount, items or
  description, purpose (a payment's Rent, Prepaid, Postpaid, General) or
  bill category and Paid to, a reason (required, up to 200 characters), and
  a new receipt when the amount changes. Who it is for, the fund, the holder
  and the shared part stay: an amount change moves the pocket part, and the
  amount can't go below the shared part. It waits for whoever confirms that
  kind (the owner or a manager; the holder for a payment in). Until then the
  old values count and Expenses shows "Correction pending · ৳430". A
  rejected correction leaves the entry as it was; the sender sees the
  reason. One correction waits at a time.
- **The owner's or a manager's correction:** any field but who it is for and
  the kind, with a reason; the source and shared part too, the cap checked
  again (not counting the version it replaces). It counts at once. The
  member sees "Rabbi corrected your groceries ৳860 → ৳680" on Your entries.
- **Versions:** a correction is a new entry; the one it replaces becomes
  **Replaced** and counts nowhere. Expenses lists the current version; an
  old link opens the replaced version with "Corrected · see the current one
  ›". The history lists every version.
- **Payments in:** lowering a confirmed payment can't take the holder's
  cash below ৳0; the correction is refused until they hold enough.
- A member never corrects someone else's entry.

### Refunds (group 8)

Who: the owner and managers pay; the member confirms.

- **Record a payment → Refund** (`WebPayments.html`): member, amount, method,
  transaction ID, receipt (FR-74, FR-17). Paid from the home fund cash I
  hold: never more than I hold nor than free to spend (FR-18's balance
  check). It is a `refund` entry, locked in my cash while it waits.
- **The member confirms** they received it on Home's Needs you ("Did you get
  ৳2,000 back?"); it then counts. **Not received** with a reason sends it
  back: nothing counts. The payer can withdraw it while it waits. Recent
  payments shows "Waiting for Hijam".
- **Wording** (confirmed by the user, 24 Dec 2026): "Only the owner or a
  manager refunds a member.", "You can't refund yourself.", "You can't
  refund more than the cash you hold."; the Not received dialog names
  "Rejecting a refund of ৳2,000 from Rabbi"; a withdrawn refund is tagged
  "Withdrawn".

### Expenses in one place (group 10)

The rule members learn: **did the money leave the home?** Paid to a shop, the
landlord or a company, it is an expense. Still with someone in the home, it is
in Funds. Rent is both, at different times: Maruf gives Rabbi ৳5,000 (Funds),
and Rabbi pays the landlord (Expenses).

Who: everyone adds expenses and reads the list; who confirms stays as built
(FR-75).

- **Expenses** (`/expenses`) lists the month's groceries and bills paid,
  latest first, on four tabs: **All**, **Groceries**, **Bills and household**
  and **To pay**. The month picker and Phase 4's filters (who paid, paid from,
  status) stay; **Me** in who paid takes the place of I paid's My recent.
- **Cards:** Spent this month, Groceries, Bills and household (confirmed
  entries, less their confirmed returns, by the day paid), and Still to pay.
- **+ Add expense** is one form in a popup: "What was it for?" **Groceries**,
  **A bill** or **Household things**. The choice shows only its own fields.
- **Items with prices:** groceries and household things take a description and
  an amount, or priced items (1–50, each with a name and a price) whose sum
  the backend saves as the amount.
- **Which bill?** lists the bills to pay with what is left, then our other
  bills, then **+ Another bill** for one that isn't in the list:
  - Its name is typed (1–40 characters, as our bills). It is saved under
    **Household**, whose cost is shared equally like any other bill, with the
    name as its description, and it shows by that name everywhere: the
    backend sends the name to show.
  - **Save it to our bills for next time** (the owner and managers) also asks
    its type: Prepaid, Postpaid or Other. The bill and the payment are saved
    in one request: both or neither. A name already in our bills is refused.
- **Is it paid?** (the owner and managers): **Not paid yet** adds it to To
  pay, with its month, due date and note.
- **Paid from:** my pocket, the grocery fund or home fund cash I hold, or
  money given to me. There is no "with my pocket" choice: what the fund's part
  doesn't cover comes from the pocket and is credited (FR-98). The fund's part
  is all I have of it, up to the amount, unless I type less. Bills never come
  from the grocery fund _(changed in group 23: any fund pays any expense)_.
- **To pay** is Bills to pay as a tab: what is left this month, "From
  \<month>", Estimated lines, the home fund's free-to-spend cash and Short
  by. **Mark paid** opens Add expense with that bill chosen. A bill counts as
  an expense only once it is paid. An Estimated line asks the actual amount
  and is added as that month's bill, then paid, so only the owner and
  managers have Mark paid on it.
- **A bill's page** opens from its name on To pay, and from **See the bill ›**
  on the entry page of a payment of it.
- **What it was** is required for household things only (a description, or
  items); on any other bill it is an optional note.

### Funds in one place (group 11)

Who: everyone reads Funds; Move money shows each person only what they can do.

- **Funds** (`/funds`) shows each fund's cash and who holds it: its holders,
  and members with money given to them and what for. Under the total: In,
  Spent and, for the home fund, Refunded this month.
- **Money in and moved** lists the month's money put in, given, handed over,
  handed back and refunded: what, fund, from, to, amount and status, with
  "Waiting for Rabbi". Waiting ones of any month are listed, with Confirm, Not
  received or Withdraw for whoever may. It filters by fund and by person.
- **+ Move money** is one form in a popup: "What are you doing?"

  | Choice          | It asks                                                                                                         | Who sees it                                     |
  | --------------- | --------------------------------------------------------------------------------------------------------------- | ----------------------------------------------- |
  | Put money in    | Which fund; for the home fund, what it is for; who got the money; amount, method, transaction ID, date, receipt | Everyone                                        |
  | Give money      | For groceries, a bill or something else; to whom, amount, date                                                  | Holders of the fund it comes from               |
  | Hand over cash  | Which fund, to whom, amount, an optional photo; the owner and managers can also move cash into the other fund   | Fund holders; a member with money given to them |
  | Refund a member | Member, amount, method, transaction ID, date, receipt                                                           | The owner and managers                          |

- **Put money in** asks the fund first. Rent, prepaid, postpaid and general
  payments already go into the home fund, so listing "Home fund" beside them
  would name one thing twice.
- **What is it for?** (home fund) also has **Something else**, in the
  member's own words (1–200 characters). It counts as a general payment and
  shows those words instead of "General payment".
- **Whose money is it?** is asked of the owner, managers and fund keepers,
  who take other people's cash; anyone else puts in their own.
- **Give money for a bill** lists the bills to pay, or **+ Another bill**; or
  **Something else** says what it is for. These names go on the money given;
  no bill is added to To pay. **Save it to our bills for next time** works as
  on Add expense, in the same request.
- **The real price counts.** Maruf is given ৳800 for a plumber who charges
  ৳1,000. He reports ৳1,000: ৳800 from the money given and ৳200 from his
  pocket, credited to him. Leftover money is handed back as built.
- **A refund is not an expense.** It gives a member back their own money: it
  lowers the home fund and what the member has paid, and nobody's bill. As an
  expense it would be split among everyone. It shows in Funds only, and counts
  once the member confirms it.
- **Pages that go:** I paid, I paid a bill, Bills to pay, Give money, Hand
  over cash, Record a payment, and Expenses' Funds tab. Every link to them
  opens Expenses or Funds with the right form or tab.

### Each page reads only what it shows (group 12)

Asked for by the user on 27 Dec 2026, from the manual checks: opening Expenses
read every entry of the month with all its fields, though the page lists only
groceries and bills paid, and read the bills to pay before anyone opened To
pay.

- **Expenses reads one list when it opens:** the month's groceries and bills
  paid, what was spent, and how much and how many bills are still to pay. The
  Still to pay card and the number on the To pay tab come with it.
- **The bills to pay are read when To pay opens,** each time, as anyone may
  have paid one meanwhile. **+ Add expense** reads them with its other choices
  when it opens, unless they are on screen.
- **Funds reads its own list:** money put in, given, handed over, handed back
  and refunded.
- **A row carries only what a row needs.** The rest (history, receipt, who
  decided, returns) is read on the entry's page, as before.
- **After a bill is added, paid or decided,** the card and the tab say what is
  left now.
- **Amounts that don't count look so:** on Expenses, a rejected or withdrawn
  expense's amount is grey and struck through. The amounts not struck through
  are the ones counted in Spent this month, once confirmed and less returns.

### The cards follow the filters (group 13)

Asked for by the user on 27 Dec 2026: the filters changed the rows of
Expenses' table, but not the cards above it.

- **Who paid, Paid from and Status change the first three cards:** Spent this
  month, Groceries, and Bills and household show what the expenses the
  filters keep come to. The tab doesn't: the Groceries card reads the same on
  every tab.
- **Still to pay doesn't change:** nobody has paid those bills yet.
- **What counts stays the same:** confirmed expenses, less their confirmed
  returns.
- **Waiting, Rejected or Withdrawn chosen as the status:** those expenses
  count in no total, so the cards add up their amounts and say so: "Waiting,
  not counted yet", "Rejected, not counted", "Withdrawn, not counted".
- **An expense paid from two places counts in full** under the source it is
  listed by: ৳800 of the home fund and ৳200 of one's own is ৳1,000 under Home
  fund, as its row says.
- **With no filter, and on To pay,** which has no filters, the cards show the
  whole month.

### A long month comes in pages (group 14)

Asked for by the user on 28 Dec 2026: a month may have many entries, so the
list comes in pages, and the cards, which then can't be added up on the web,
come from the server. Measured: 300 entries are 188 KB and 3,000 are 1.9 MB,
all sent at once.

- **Expenses shows the latest 30 expenses,** then **Show more** for the next 30. The button goes once there are no more.
- **The tabs and filters ask the server,** which looks through the whole
  month, not only what is on screen. The last choice wins if answers come out
  of order.
- **The first three cards come from the server too,** for the filters chosen.
  What they show, and when, is group 13's.
- **Who paid lists everyone who paid something in the month,** whichever rows
  are on screen.
- **New expenses don't move the pages:** Show more goes on after the last row
  seen, so no row is shown twice or left out.
- **After a save or a decision** the row shows at its place, or leaves the
  list, with no read of the list, when the rows on screen reach its day. The
  cards take the answer's total, or are read again when a filter is on. A
  correction or a return, which changes another row, reads the list again
  from its first page.
- **To pay reads no expenses:** it reads its bills and the cards.
- **+ Add expense reads what each member can spend** when it opens _(kept for
  a minute since group 15)_.
- **Funds' list stays whole for now;** it gets pages in a group of its own
  _(group 17)_.

### Add expense reads and sends only what it needs (group 15)

Asked for by the user on 28 Dec 2026, from the manual checks: + Add expense
made five requests each time it opened, whatever was being added; saving a
bill or household things read the bills to pay again; and a kind of expense
that is neither had no clear place. Measured on the user's home: the answer to
groceries paid from a fund is 13.9 KB, 12.6 KB of it the funds, which Expenses
doesn't show.

- **The form opens with one request:** who can pay, and what each of them can
  spend. Groceries need nothing else.
- **Each choice reads its own the first time it is chosen:** A bill reads our
  bills, the contacts and the bills to pay; Household things and Something
  else read our bills only _(changed in group 18)_.
- **What was read is kept for a minute,** as every read is: opening the form
  again, or going back to a choice, asks for nothing. After that the form
  still opens at once and reads again behind it.
- **What someone can spend may be up to a minute old,** if another person
  spent meanwhile. A save or decision of our own that moves a fund's cash has
  it read again. The server checks every save, so an old amount can only lead
  to a refusal; the form then says so, keeps what was typed and reads its
  choices again.
- **A save makes one request.** Its answer has the new row, what the month
  spent and what is still to pay. The other reads that stay:
  - the list, when the form was opened from To pay, which had not read it
    _(gone in group 18: the tab stays)_;
  - the cards, with a filter on (group 14), or when the expense is of another
    month than the one on screen;
  - the bills to pay, when a bill not paid yet is added: it opens To pay.
- **An Estimated line marked paid** still makes two saves (group 10), with no
  read between them.
- **Bills to pay already on screen aren't read again** for the form, also when
  the address names this month.
- **Something else** is a fourth choice, for what is neither groceries, a bill
  nor for the house: its name in one's own words, an amount and a receipt. It
  is an expense like **+ Another bill**'s: under Household, by its own name,
  shared equally. The owner and managers can save it to our bills for next
  time. It is always paid: what isn't paid yet stays under A bill, as
  **+ Another bill**.

### Paid to on every expense, and a quicker To pay (group 16)

Asked for by the user on 28 Dec 2026, from the review of Phase 5: whom an
expense was paid to could only be chosen from Contacts, and only on a bill
already paid; To pay asked the server at every click; Show more had to be
pressed; and a bill entered had **Give money to a member** where an Estimated
one had not.

- **Paid to is on every expense,** always optional: groceries, a bill paid or
  not paid yet, household things and something else. It offers **No one
  named**, the home's current contacts and, for the owner and managers,
  **+ Someone new**.
- **Someone new** has a name and, if known, a phone. They are saved to
  Contacts as Other, from today, in the expense's own request: both or
  neither. Their other details are added on Contacts. A member chooses from
  the list, as only the owner and managers add contacts.
- **A bill not paid yet keeps whom it is owed to.** It starts as the bill
  type's usual contact, can be changed on the bill's page, and is what its
  payment starts with. A later change of the usual contact doesn't change
  bills already added.
- **Save it to our bills for next time** also keeps whom it was paid to, as
  that bill's usual contact.
- **No one named means no one.** Until now the server put the bill's usual
  contact back, and an edit or a correction kept the old one.
- **To pay is kept for a minute,** as every other list is. Our own saves have
  it read again at once. A bill someone else paid may show for up to a minute;
  the server still refuses to pay more than is left.
- **The next 30 expenses load as the end of the list comes near.** Show more
  stays under the table, for the keyboard and for when a read fails.
- **Give money to a member** is also on this month's Estimated lines. It is
  given for the bill by name, so the member reports the real price (B68). The
  line stays on To pay until the bill is paid. An earlier month's Estimated
  line doesn't have it: its payment would count in the month it is paid.

### Funds' list comes in pages (group 17)

Agreed with the user on 28 Dec 2026, after group 16.

- **Funds shows the latest 30 money movements** and loads the next as group
  16's Expenses does.
- **Its filters ask the server,** which looks through the whole month, as
  Expenses' do.

### Expenses asks for less, and stays fast (group 18)

Asked for by the user on 29 Dec 2026, from the manual checks of Expenses: the
form read every contact in full for a drop-down of names, read all our bills
for household things, and saving a bill read the list again. Looking into it
showed more that grows with the home. Measured on the user's home: four
contacts take 13 queries and 2.8 KB; a filter makes two requests and 27
queries, most of them for Still to pay, which the page then leaves out; and
every bill of earlier months is read, paid ones too, each time Expenses opens.

- **The form's choices are one small answer:** the current contacts' names and
  kinds, and our bills with whom each is usually paid to. No phone, email,
  document or photo goes to a drop-down.
- **The form opens with two requests,** the choices and who can pay. After
  that only A bill asks for something: the bills to pay, unless they were read
  within a minute. It needs them to pay a bill the home owes; without them the
  payment would be a second expense and the bill would stay on To pay.
- **Paid to says who each one is:** "Rahima (Cook)", as Bill types does.
- **Editing an expense or a bill** reads the same choices.
- **A filter makes one request.** The first page of rows also says what the
  filters' expenses come to. Still to pay and Who paid's names don't depend on
  the filters, so they aren't worked out again.
- **After a save Expenses stays on its tab** and says what was saved, with
  **See it in All** when the tab doesn't list it. The list isn't read. On To
  pay, only the bills to pay are, when the save changed them: several bills can
  be paid one after another.
- **Old bills aren't read once they are paid.** The database leaves out the
  ones with nothing left, and the number of queries no longer grows with the
  bills, the contacts or the months.

### Funds asks for less (group 19)

Asked for by the user on 30 Dec 2026, from the manual check of Funds: the
answers hold more than the page shows, and a save read the list again.
Measured on the user's home for December: `GET /funds` is 20.2 KB and 26
queries, about 14 KB of it entries that only a card on Home shows;
`GET /entries/moves` is 11.4 KB and 12 queries; a save's answer is 6.4 KB and
33 queries. The list was read after a save because a fund's tab was open:
saving went back to All.

- **The funds are the cash now:** who holds it, who was given some, and what
  waits. They have no month, so Funds, Home, Settings and the entry page share
  one kept answer.
- **The month's In, Spent and Refunded come with its moves.** Another month is
  one request.
- **Home's "Grocery fund in and out" asks for its own rows,** only for a member
  who keeps the grocery fund.
- **After a save Funds stays on its tab,** as Expenses does, with **See it in
  All** when the tab doesn't list the row. Nothing is read again.
- **Move money opens with the small list of who can pay,** which Add expense
  keeps too, and shows only their names. The bills to pay are read when money is
  given for a bill.
- **"Not spent" on a card** means nothing spent since the last money given; it
  meant nothing spent in the month.
- **Another month is one request within a minute of reading the funds.** After
  that the cash is read again too, as someone else may have moved money.

### A refund from any fund (group 20)

Asked for by the user on 30 Dec 2026. Who: the owner and managers pay; the
member confirms, as in group 8.

- **Which fund?** lists the funds I hold cash of, with how much. It changes
  FR-17 and FR-18, where a refund is the home fund's only.
- **The cap is my cash in that fund.** The refund lowers that fund only, and its
  card says what was refunded.
- **Words** (approved on 30 Dec 2026): "You can't refund more than the cash you
  hold of the grocery fund." and, with no cash of any fund, "You hold no cash to
  refund from." The hint no longer says a refund lowers "what they have paid":
  Home's I paid stays the same (T48.5), and balances come in Phase 6.
- **Home's in and out** doesn't list refunds, as it doesn't list handovers.
- Money refunded from the grocery fund changes neither the groceries spent nor
  the cost per meal, which count what was bought.

### New funds (group 21)

Asked for by the user on 30 Dec 2026. It replaces two earlier choices: custom
funds after the MVP (24 Dec 2026), and custom funds kept off the monthly bill
(19 Nov 2026).

- **+ New fund** is the last choice of "Which fund?" on Put money in and of
  "Where does it go?" on Hand over cash, for the owner and managers. It asks for
  a name (1–40 characters). The fund and the entry are saved together.
- **A new fund works as the others on Funds:** a card, a tab, holders, keepers,
  put in, handed over, moved between funds and refunded. The owner and managers
  hold it, and can choose keepers.
- **Anyone puts money into an open fund.** It asks how the money was paid, as
  the home fund does, and not what it is for: its name says that.
- **Money in it counts as money in the home fund does:** it is credited to who
  paid it, and what is bought with it is shared as any expense. So cash can move
  between the funds without anyone's balance going wrong.
- **Rename and Close** are in Home settings → Fund keepers, for the owner and
  managers. A rename shows on old entries too. A fund closes at ৳0 with nothing
  waiting; it then takes no money, and its entries stay. It isn't opened again,
  but its name is free.
- **A fund's month** also says what was moved in or out of it, so a fund filled
  by moving cash doesn't read "In ৳0" alone.
- **The first money goes to the owner or a manager:** a new fund has no keepers
  yet. If that payment is rejected, the fund stays, at ৳0, until it is closed.
- **Closing ends its keepers' roles** that day, kept in history.
- **Refusals:** "There's already a fund called New sofa.", "The grocery fund and
  the home fund can't be renamed or closed.", "New sofa still has ৳3,000. Move it
  to another fund or refund it first.", "Money in New sofa is still waiting to be
  confirmed.", "New sofa is closed. It takes no money.", "Money is given from the
  grocery fund or the home fund only." _(gone in group 23)_, "Money put into New sofa doesn't say what
  it is for.", "Only the owner or a manager makes a new fund."
- **Not yet:** spending or giving money from it _(added in group 23)_.

### Clearer moves between funds (group 22)

Asked for by the user on 30 Dec 2026: they moved ৳1,000 from the home fund to
"new tv" and thought the home fund hadn't changed. It had (৳5,000 to ৳4,000), but
the page didn't say so: the message named no fund, the row read "Rabbi → Rabbi
(keeps it)", and the card's "handing ৳1,000 to Maruf, waiting" was other money.
Only words change; the API already sends all of it.

- **A move's row names both funds:** "Home fund → new tv" under Fund.
- **The message names both funds:** "৳1,000 moved from the home fund to new tv."
  when it is saved at once. One that waits still says who it waits for.
- **A holder's line says what is free:** "৳3,000 free to use · ৳1,000 waiting for
  Maruf", while some of their cash waits. It covers money given, refunded and
  handed over, where "handing" named one of the three.
- **The move's own page** says "from the home fund to new tv · Rabbi keeps it",
  or "from Rabbi to Shusil" when someone else gets it.

### Money from any fund (group 23)

Asked for by the user on 30 Dec 2026. It replaces three earlier rules: bills are
paid from the home fund only (B21), the purpose decides which fund gives (B67),
and a new fund neither gives nor spends (B135).

- **Give money asks what it is for, then which fund:** every fund I hold cash of,
  with how much, as Refund does. It starts on the grocery fund for groceries and
  on the home fund for a bill or something else, if I hold cash of it.
- **Any fund gives for anything:** groceries, a bill or something else. The cap is
  my cash in that fund. Naming nothing means groceries, as it already does for the
  grocery fund, so the form asks for the bill or the words before it sends.
- **What it was given for is a note, not a limit.** The member spends it on any
  expense, and the owner or a manager confirms that expense, as now. Money given
  from two funds is two amounts, never one.
- **A holder pays any expense from any fund they hold:** the TV from "new tv", a
  bill from the grocery fund. The pocket pays the rest, as before.
- **The cost per meal doesn't change:** it counts groceries, whichever fund paid,
  and never a bill.
- **Paid from names the fund:** my pocket; the grocery fund and the home fund, at
  ৳0 too, as now; each new fund I hold cash of; and "New sofa money given" for
  each fund whose money was given to me.
- **Money given to you** has a row for each fund, with Spend › or Pay ›, and Hand
  back ›.
- **To pay** still compares the bills with the home fund's cash. Mark paid and
  Give to member are for whoever holds any fund.
- **A new fund's card says Spent,** and Home's Grocery fund in and out names a
  bill the grocery fund paid.
- **Closing a fund counts the money given from it** that a member still has.
- **What a closed fund paid for can't be returned, deleted or corrected,** as its
  money would go back into the closed fund. The entry's page says why, and Close's
  popup says it first. A rejected one from a closed fund can't be sent again: the
  member adds a new one.
- **Refusals:** "Only someone who holds New sofa can give its money.", "Maruf
  doesn't hold New sofa.", "Hijam still has ৳300 of New sofa. It must be spent or
  handed back first.", "New sofa is closed, so what it paid for can't change."

### Many funds on one page (group 24)

Asked for by the user on 30 Dec 2026: with several new funds, their cards fill
row after row and push the list down. Web only: no request is added or changed.

- **The home fund and the grocery fund keep their full cards.** They are used
  every day, and the design has them.
- **New funds share one card, Other funds,** with one line each, A to Z: the
  name, who holds it and its cash. The card says what they come to together. With
  no new fund there is no card.
- **A line opens** to what a full card shows: the month's money, each holder and
  each member given some of it.
- **The list's fund tabs become one drop-down,** All funds first, beside
  Everyone, as Expenses' filters are. Ten funds take the room of one.

### An expense paid by several people (group 25)

Asked for by the user on 30 Dec 2026: fish for ৳150, where ৳50 is my pocket, ৳50
the grocery fund and ৳50 another member. It was three expenses with three
receipts, or it couldn't be said. It holds for groceries, a bill, household things
and something else. It changes FR-98, which had one payer and up to two sources.

- **The form starts as it is now,** with one payer. **+ Add another part** turns
  Who paid and Paid from into rows, each with a person, where it came from and an
  amount, and ✕ to take it away. 2 to 10 parts.
- **The parts must add up to the total.** The form says "৳100 of ৳150 · ৳50 still
  to add" until they do, and can't be sent before.
- **One source for each part:** my pocket and the grocery fund are two parts. One
  person's pocket with one fund, and nobody else, is still saved as one entry.
- **Whose money a member can name:** their own pocket, fund cash or money given,
  and another member's **pocket** only. The owner and managers can name anyone's.
  As now, only the owner and managers report a bill someone else paid, so a
  member's part is among a bill's parts.
- **Fund cash is still someone's cash.** A member who holds none and was given none
  can't pay a part from the grocery fund: a holder gives it to them first, or the
  owner or a manager adds the expense.
- **One receipt, date, name, Paid to and bill** for the whole expense. Priced items
  are the whole expense's too, and add up to its total.
- **One decision for all of it.** The owner or a manager confirms or rejects every
  part together, with one line in Needs you. Withdraw takes every part, and so does
  Delete, for groceries only as now. A correction or a return waiting is decided on
  its own. Each person named is told on Home.
- **Edit, and Fix and send again, open the whole expense:** parts can be changed,
  added or taken away. A part taken away is gone from the expense, and the history
  says who it was and how much.
- **Expenses shows one row,** "Fish ৳150 · paid by 2 people", which opens to its
  parts. A filter keeps it when one of its parts fits, and the row then says "৳50
  of ৳150". The cards add up only the parts that fit.
- **An entry's page shows the whole expense** with its parts, each a link to its
  own page. Return or exchange, Edit and Send correction there are about that part.
- **A correction changes a part's amount and where it came from,** by the rules as
  built. The date, name, items, Paid to and bill are the whole expense's and stay.
  The total follows the parts; the priced items stay as they were typed. A new
  amount needs a new receipt, as now.
- **A return is capped at what is left of its part.** Something that cost more than
  one part paid is returned in two goes, each with a receipt.
- **The totals need no new rule:** each part is an entry with one payer, so fund
  cash, credits, the cost per meal and what is left of a bill already add it up.
- **Refusals:** "The parts must add up to the total.", "Rabbi's pocket is listed
  twice.", "You can add another member's pocket only. Ask them to add what they paid
  from a fund.", "Hijam holds only ৳30 of the grocery fund.", "The date, name, items
  and bill belong to the whole expense, so a part can't change them."

### History

- Every new kind, bill change, correction, return, refund, resend and
  decision is in `change_log`, shown on the entry page as in Phase 4, with
  each version of a corrected entry and each return.

## Screens

Every screen follows its design. The differences below are marked _(to
approve at Gate 1)_; the user approves them with this spec. The product is
called "Colivo", not "Mess Manager". Phase 1 to 4 differences still apply.

| Screen                         | Design file                                                                           | Differences                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| ------------------------------ | ------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| I paid                         | `colivo-design/web/WebIPaid.html`                                                     | A nav item **I paid** for every role (the design shows it in the member's nav only); Expenses stays for everyone. No **Deposit** purpose (Phase 7). The Member / Fund keeper / Manager tabs are the design's demo, not built: the page shows the viewer's own line ("saved right away" or who confirms). "Sent to Rabbi Hasan (manager) · bKash/Nagad 01XXXXXXXXX or cash" is left out: the holder is chosen in **Who got the money?**. Method and Transaction ID show only for payments to a person and the grocery fund. **A date field**, which the design lacks (as Phase 4's Add groceries). Groceries I bought and A bill I paid show their own forms below the picker. **See my bill** is left out (Phase 6). My recent has a Status column (Gate 2, T5.1). _(to approve at Gate 1)_                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| Record a payment               | `colivo-design/web/WebPayments.html`                                                  | At `/expenses/payments/new`, from Home's Quick actions (**Record payment**) and Expenses → Funds. No **Balances now** card, no "owes ৳1,240" or "credit ৳293.65" beside members and no "Credits Maruf's balance…" line (Phase 6). No **Deposit** category (Phase 7). **Refund** (group 8): "Paid from: Home fund cash you hold (৳5,000)" replaces Received by, and I'm not in Member; the design's line about when a refund counts shows only for Refund, under the button. A refund's Recent payments row also has my **Withdraw** while it waits, and is tagged "Not received" or "Withdrawn" after; any other payment that doesn't count is tagged "Rejected" or "Withdrawn". Received by lists the home fund's holders ("Me (Rabbi) · saved now", "Hijam Shusil · they confirm", no pronoun); when someone else gets it the member confirms first (Phase 4's rule), said under the button. A date field, under Member. No month selector: Recent payments shows this month, with a waiting payment's "Waiting for Hijam" (to approve: built in group 2). _(to approve at Gate 1)_                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| Expenses → Bills               | none on the web; `colivo-design/mobile/Bazar.html` (Bills tab) and `WebExpenses.html` | The **Bills** tab: the month's bills in the Groceries table's layout (Date, Bill, Paid by, Paid from, Amount, Status), owed bills with "Paid ৳1,000 of ৳2,500" and their status, bills paid on the spot with Waiting, Confirmed and Returned; the month's bills total; **Add a bill** for the owner and managers (the mobile form: Bill, Amount, Who paid: Not paid yet / A member / The home fund, with Month, Due date, Note, Paid to and a receipt, which the mobile form lacks). Rows open their bill or entry page. _(to approve at Gate 1)_                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| Bills to pay                   | `colivo-design/web/WebBillsToPay.html`                                                | At `/bills-to-pay`, in the nav for everyone after Expenses (the design reaches it from Home). The Short by line drops "Collecting Maruf's ৳1,240 due leaves ৳221 still short" (dues are Phase 6). **From September** is worked out from unpaid bills of earlier months, and its note reads "Unpaid from September." until Phase 6's month close (the design's "Members were charged for it in September…" needs close). Worked-out Landlord rent and estimate lines show **Estimated** and **Mark paid** asks the actual amount. Members see no Mark paid or Give to a member. Estimated lines have no **Give to a member**: there is no bill to name until one is entered (agreed in group 4). _(to approve at Gate 1)_                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| Give money                     | `colivo-design/web/WebGiveMoney.html`                                                 | The **To pay a bill** half arrives. The hint drops "৳1,039 stays free in the home fund" (money arithmetic on the web, Phase 4's D2) and reads "Maruf gets ৳581 to pay the service charge. When they pay, the bill is marked paid." (no pronoun); "Maruf confirms it before they can spend it." under the button (Phase 4 group 15). The footer becomes "Grocery fund holders give grocery money; home fund holders give money for bills." (FR-71: any home fund holder, not only a manager). Agreed in group 4: the hint reads "Maruf gets ৳581 for Service charge. When they pay, the bill is marked paid." (a category's name isn't lowercased); the card's figure is "You can give up to" with "you hold ৳3,120, free to spend ৳1,620" from the API; each card shows only to that fund's holders. Matched in group 4: as in the design, the figure's label carries the note, "You can give up to · you hold ৳3,120, free to spend ৳1,620". _(to approve at Gate 1)_                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| I paid a bill                  | `colivo-design/web/WebPayBill.html`                                                   | At `/i-paid/bill`, also opened from Home's money given and Bills to pay. The bill picker lists bills to pay and, for a bill paid on the spot, the bill categories with a "What was it?" field and Paid to. "From October" shows for earlier months' bills without "moved here when October closed. Members were already charged for it in October…" (Phase 6). A date field. Agreed in group 4: the line under Paid from says what each option does ("Paid with the money you were given.", "The extra above the money given is credited to you.", "All of it is credited to you."), not "Bill marked paid…", and the button is followed by "Waits for the owner or a manager." ("Saved right away" for them); Paid to is asked only for a bill paid on the spot. Matched in group 4: the design's card and its two side notes; the line under Paid from sits in a note box; "Report a bill you paid with money you were given" goes under the title, below "‹ I paid", as on Give money. Built in group 4: a category reads "Cook · Paid on the spot" in the picker, below the bills to pay; Paid to starts on the category's contact, its empty choice reading "Choose who got it". _(to approve at Gate 1)_                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| Entry page                     | `colivo-design/web/WebEntryHistory.html`                                              | **Return or exchange** for groceries and bills paid on the spot, once confirmed. **Edit** on a confirmed entry for the owner or a manager, **Send correction** for its member; a waiting correction shows "Correction pending · ৳430" with Confirm and Reject for its confirmer. A replaced version shows "Corrected · see the current one ›". Returns are listed under the entry with "Returned ৳450". A rejected entry has **Fix and send again** for its sender. Payments show their purpose, method and transaction ID; bills their bill and Paid to. The side note drops "A closed month can only be corrected…" until Phase 6. Its words since group 7, from the design's two notes: "Once an entry is confirmed, a member's change is sent for confirmation with Send correction; the owner or a manager changes it directly and the member is told. A rejected one can be fixed and sent again. Correcting or deleting asks for a reason. Nothing is really erased; it stays in the history." Corrections (group 7): "Correction pending · ৳430" takes the status tag's place and links to the correction's page, which has Confirm and Reject (agreed 24 Dec); on a replaced version "Corrected · see the current one ›" takes it. The form asks "Reason (required)" and its button reads "Send correction" or "Save correction". For a member, Paid from, the shared part and who got the money are shown but locked, with "A correction keeps this. A new amount changes only the pocket part." A payment's correction can change its Purpose; a bill's, for the owner or a manager, its category on the spot, and offers the payer's home fund cash. A return's own page, which has no design: eyebrow "Return · December", title "Return or exchange", money back as its amount, Value returned, Taken instead, Money back and Reason, "Open the entry it returns ›" and "Open receipt for what was taken" (group 6). _(to approve at Gate 1)_ |
| Return or exchange             | `colivo-design/web/WebReturn.html`                                                    | The steppers' middles can be typed (Phase 4's Hand over). Of the design's live lines only **Money back** shows (returned − taken, display only, the agreed exception like the items' running sum); "This entry will count" and "Your credit for it" are shown on the entry page after saving, worked out by the backend. "until you hand it to a manager" reads "until you hand it back to a holder of that fund" (FR-102: any holder). A date field. The hints carry no worked-out amounts: "The money back comes out of your pocket part first…" or "Your pocket part is used up, so the rest of the money back belongs to the home fund. It shows as money with you until you hand it back to a holder of that fund." (by money back against `pocket_left`), or, for fund cash the payer holds, "Your pocket part is used up, so the rest of the money back goes back to the grocery fund cash you hold." (agreed 24 Dec); blocked, "Only ৳800 is left on this entry, so you can't return more than that." or "What you took costs more than you returned. Add the extra as a new entry.", with the button reading "Can't send: check the amounts", disabled. The button reads **Send for confirmation** with the footnote for a member, **Save return** with no footnote for the owner or a manager (agreed 23 Dec, group 6). The original entry card's parts read as the entry page lists them: "Grocery money given ৳300 + My pocket ৳500". _(to approve at Gate 1)_                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| Reject                         | `colivo-design/web/WebReject.html`                                                    | Its line becomes "Nothing is counted. Maruf sees your reason and can fix it and send it again." (Phase 4 left out the second half). A refund's reject is **Not received**. _(to approve at Gate 1)_                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| Home (every role)              | `colivo-design/web/WebKeeperHome.html`, `WebManagerHome.html`, `WebMemberHome.html`   | **Needs you** also lists payments in to confirm, corrections and returns to confirm, bill payments and refunds to confirm ("Did you get ৳2,000 back?"). **Your entries** also lists corrections someone else made to my entries ("Rabbi corrected your groceries ৳860 → ৳680") and groceries I recorded for another member once decided. **Quick actions** gains **Record payment** (the owner and managers) and **Bills to pay**, as in WebManagerHome. **Money given to you** lists money given for a bill with **Pay ›** (the design's "I paid it ›") and **Hand back ›**; its line reads "From the home fund · due 5 Nov", without "by Rabbi", as the grocery row (agreed in group 4). Built in group 4: the bill row's Pay › and Hand back › stack on the right, so its line fits the side column; its Hand back › opens "Hand back home fund money", and Needs you reads "Maruf hands back ৳1,500 of home fund money". No Inbox (Phase 8). _(to approve at Gate 1)_                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| Expenses → Groceries and Funds | `colivo-design/web/WebExpenses.html`, `WebGroceryFund.html`                           | Groceries rows show "Correction pending · ৳430" and "Returned ৳450". Funds' **Money put in** table's How shows the method ("bKash · credited to Maruf") and lists payments into the home fund with their purpose, each fund under its own heading with its own total, as Who holds the funds does (to approve: built in group 2); the home fund card lists money with members for bills. _(to approve at Gate 1)_                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |

**Groups 10 and 11** (24 Dec 2026, agreed with the user on the mockup). The
rows above for I paid, Record a payment, Expenses → Bills, Bills to pay, Give
money, I paid a bill and Expenses → Groceries and Funds describe groups 2 to 8;
these replace them. Entry page, Return or exchange and Reject stay.

| Screen                                           | Design files it draws on                                                                  | Differences                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| ------------------------------------------------ | ----------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Expenses                                         | `WebExpenses.html`, `WebBillsToPay.html`                                                  | One page at `/expenses` with tabs All, Groceries, Bills and household, To pay (`?tab=`), and four cards. The Add groceries card beside the table becomes the **+ Add expense** popup, so the table takes the full width. A Type column. To pay keeps Short by and the free-to-spend line; it drops the per-class cards (each line keeps its class tag) and Already paid (those are on Bills and household). A bill's name there links to its page. On a phone the tables scroll sideways to their last columns. A bill's note shows under its name and on its page.                                                                                                                                                                                                                                                                                                                                                                                     |
| Expenses (group 12)                              | `WebExpenses.html`                                                                        | The amount of a rejected or withdrawn expense is grey and struck through, which the mockup doesn't show: the user took the amounts for a wrong total (27 Dec 2026). The status tag still says why. Nothing else on the page changes.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| Expenses (group 13)                              | `WebExpenses.html`                                                                        | The first three cards follow the filters, and their notes say when what they add up isn't counted. The cards themselves aren't in the mockup (group 10); their look doesn't change.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| Expenses (group 14)                              | `WebExpenses.html`                                                                        | **Show more** under the table, centred, in the look of our second button; it says "Loading…" and can't be pressed while it reads. The mockup has no such button: the user agreed (28 Dec 2026).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| Add expense (group 15)                           | none: the choices aren't in the mockups (group 10)                                        | A fourth choice, **Something else**, after Household things: **What was it?** (e.g. "Eid party"), then the amount, date, who paid, paid from and receipt. The owner and managers also have **Save it to our bills for next time** with its type, which starts at Other. No Which bill?, Is it paid? or Paid to. The user agreed to the choice (28 Dec 2026); the fields are to approve at Gate 2.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| Add expense (group 16)                           | none: `WebExpenses.html` and `WebPayBill.html` have no Paid to                            | **Paid to (optional)** on every choice, also with Not paid yet. **+ Someone new** is last in the drop-down, for the owner and managers, and opens **Name** and **Phone (optional)** under it. The user agreed (28 Dec 2026); the fields are to approve at Gate 2.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| Bill page, entry page (group 16)                 | `WebEntryHistory.html`                                                                    | Editing a bill not paid yet has Paid to. Groceries' entry page shows Paid to when someone is named ("bought by Maruf from Karim Store"). It is the whole name, on bills paid too, as it may be a shop's (the user agreed, 29 Dec 2026).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| To pay (group 16)                                | `WebBillsToPay.html`                                                                      | This month's Estimated lines have **Give money to a member**, as the entered ones; replaces "Estimated lines have no Give to a member" (group 4).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| Expenses, Funds (groups 16 and 17)               | `WebExpenses.html`, `WebGroceryFund.html`                                                 | The next 30 rows load near the end of the list, with "Loading…" on **Show more** meanwhile.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| Add expense, entry page, bill page (group 18)    | `WebSetBills.html`                                                                        | Paid to shows the kind after the name, "Rahima (Cook)", as the mockup's Paid to does ("Rahima Begum (cook)"), with a capital as Bill types has it. No photo: the user agreed (29 Dec 2026), as a drop-down can't show one.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| Expenses (group 18)                              | none: the message isn't in the mockups (group 10)                                         | After a paid expense is saved the tab stays, where it went to All. The message gains the link **See it in All** when the tab open doesn't list the expense. The user agreed (29 Dec 2026). A bill not paid yet still opens To pay.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| Funds (group 19)                                 | `WebGroceryFund.html`                                                                     | After a save the tab stays, where it went to All; the message gains **See it in All** when the tab doesn't list the row. Which bill? shows the loading card while the bills are read. Nothing else on the page changes.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| Home (group 19)                                  | `WebKeeperHome.html`                                                                      | Grocery fund in and out shows the loading card while its rows are read, and Try again when they can't be. The rows and words stay.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| Refund a member (group 20)                       | `WebPayments.html`                                                                        | **Which fund?** at the top, a choice per fund I hold cash of, asked for even when there is only one: "Home fund · you hold ৳2,000". It replaces "You hold ৳2,000 of the home fund.". A fund's card says **Refunded** on every fund, ৳0 included. The user agreed (30 Dec 2026).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| Put money in, Hand over cash (group 21)          | `WebIPaid.html`, `WebHandover.html`                                                       | **+ New fund** after the funds, for the owner and managers, with **Name of the new fund** (e.g. "New sofa") under it. "Where does it go?" lists every other open fund by name, instead of "To the home fund" alone. The user agreed (30 Dec 2026).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| Funds (group 21)                                 | `WebGroceryFund.html`                                                                     | A card and a tab per new fund, after the home fund and the grocery fund, A to Z. A closed fund has no card or tab; its rows stay under All. Every card says **Moved in** or **Moved out** when cash moved between funds in the month; a new fund's has no Spent. The user agreed (30 Dec 2026).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| Home settings → Fund keepers (group 21)          | `WebSetGroceryFund.html`                                                                  | New funds are listed with **Rename** and **Close fund**, each in a popup. Close New sofa? says "It leaves Funds and takes no more money. Its entries stay, and its name is free again. You can't open it again." The note says "can always hold every fund", not "both funds". The user agreed (30 Dec 2026).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| Funds, entry page (group 22)                     | `WebGroceryFund.html`, `WebEntryHistory.html`                                             | A move between funds shows both under Fund, "Home fund → new tv". The message says "৳1,000 moved from the home fund to new tv.". A holder's line says "৳3,000 free to use · ৳1,000 waiting for Maruf" instead of "handing ৳1,000 to Maruf, waiting". The move's page says "from the home fund to new tv · Rabbi keeps it". The user agreed (30 Dec 2026).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| Give money (group 23)                            | `WebGiveMoney.html`                                                                       | **What is it for?** always has its three choices, then **Which fund?**, a choice per fund I hold cash of: "Home fund · you hold ৳3,000". The mockup's two tabs tie groceries to the grocery fund and bills to the home fund. With no cash of any fund: "You hold no cash to give.". The user agreed (30 Dec 2026).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| Add expense, entry page (group 23)               | `WebExpenses.html`, `WebPayBill.html`                                                     | **Paid from** lists the funds and the money given by the fund's name: "Home fund (৳3,000)", "New sofa money given (৳600)", for groceries and bills alike. "Grocery money given" becomes "Grocery fund money given". The user agreed (30 Dec 2026).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| Expenses (group 23)                              | `WebExpenses.html`                                                                        | The Paid from filter lists Own pocket, Money given and each fund that paid one of the month's expenses. The user agreed (30 Dec 2026).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| Money given to you, on Home and Funds (group 23) | `WebMemberHome.html`                                                                      | A row per fund, "Curtains · ৳600" and "From new tv". It had one for the grocery fund and one for the home fund. The user agreed (30 Dec 2026).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| Home, Grocery fund (group 23)                    | `WebKeeperHome.html`                                                                      | "Given for groceries" names what the money was given for: "Given for Cook, groceries · spent ৳450". "Plus ৳500 given to Maruf for shopping" ends at the name when some of it is not for groceries. Asked for by the user (30 Dec 2026).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| Home settings → Fund keepers (group 23)          | `WebSetGroceryFund.html`                                                                  | Close New sofa? also says "What it paid for can't be returned or changed after that.". The user agreed (30 Dec 2026).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| Funds (group 24)                                 | `WebGroceryFund.html`                                                                     | The home fund and the grocery fund keep their cards. New funds share one card, **Other funds**, with their total and a line each: "New sofa · you hold ৳3,000 … ৳4,000 ⌄", "Trip · Maruf holds it". A line opens to its month and holders. The card sits beside the two full ones, below them on a phone. A line names everyone who has some of the cash, a member given money too, unless I hold some; an empty fund says only ৳0. The list's fund tabs become a drop-down beside Everyone, starting at **All funds**, and the message's link reads **See it in All funds**. It replaces a card and a tab per new fund (group 21). The total is added up on the web for display only, as the items' running sum is. The user agreed (30 Dec 2026).                                                                                                                                                                                                     |
| Add expense, its edit (group 25)                 | `WebExpenses.html`, `WebPayBill.html`                                                     | **+ Add another part** under Paid from. With two parts or more, Who paid and Paid from become rows of person, source and amount with ✕, and under them "৳100 of ৳150 · ৳50 still to add", then "৳150 of ৳150 ✓". What is still to add is worked out on the web for display only, as the items' running sum is. With one part nothing changes. The user agreed (30 Dec 2026).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| Expenses (group 25)                              | `WebExpenses.html`                                                                        | One row for an expense in parts: "Fish · paid by 2 people", its total, and ⌄ that opens a line per part (who, from where, amount, and Correction pending or Returned). With a filter that keeps only some of it, the amount reads "৳50 of ৳150". The user agreed to the row (30 Dec 2026); "৳50 of ৳150" on 31 Dec 2026.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| Entry page (group 25)                            | `WebEntryHistory.html`                                                                    | **Paid by** lists the parts with the total, each a link to its page. Confirm, Reject, Withdraw, Delete and a waiting one's Edit say they are for the whole expense; Return or exchange, and a confirmed one's Edit or Send correction, are for the part on the page. The user agreed (31 Dec 2026).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| Home (group 25)                                  | `WebManagerHome.html`, `WebMemberHome.html`                                               | Needs you has one line for the whole expense: "Fish ৳150 · paid by 2 people". Your entries tells each person named: "Rabbi added ৳50 you paid for Fish". The user agreed (31 Dec 2026).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| Add expense                                      | `WebExpenses.html`, `WebPayBill.html`, `WebIPaid.html`, `colivo-design/mobile/Bazar.html` | One popup (`?add=`) for groceries, bills and household things, instead of four forms. **+ Another bill** and **Save it to our bills for next time** are new. "Given money + my pocket" goes: "Anything above it comes from your pocket." stands under the fund's part. The mockup's worked-out "From my pocket: ৳190" is left out: the web never subtracts money. The fund's part starts empty, with "Up to ৳1,500. Leave empty to use all you can.". A bill has **Paid to**, which the mockup lacks (FR-111); household things don't. Ends with "Gave rent or money to someone at home? Use Funds ›". The bills, their type, who paid and paid from are drop-downs, not the mockup's pills; the total of priced items shows in the Amount box, and the first item row starts empty; Cancel is below the Funds line. Opened from money I hold or was given (Home's "I spent from the fund", **Spend ›** and **Pay ›**), Paid from starts at that money. |
| Funds                                            | `WebGroceryFund.html`                                                                     | One page at `/funds`, in the nav for everyone. A card per fund with its holders replaces the stat cards, Who holds the funds and With shoppers; one list replaces Money put in and Waiting to be confirmed. Spent from the fund goes: Expenses filtered by Paid from shows it. My turn to confirm shows at the top with Home's words and buttons (Confirm, Not received), not the mockup's "Yes, I got it". Money given to me shows with Home's card (Spend ›, Pay ›, Hand back ›), for the owner and managers too, not the mockup's "Hand it back". The list can also be narrowed to one person, and says "added by" when someone else recorded it. After a save the list goes back to All.                                                                                                                                                                                                                                                            |
| Move money                                       | `WebIPaid.html`, `WebGiveMoney.html`, `WebHandover.html`, `WebPayments.html`              | One popup (`?move=`) instead of five forms. **Something else** and **+ Another bill** are new. People, bills, the bill's type and the method are drop-downs, not the mockup's pills; a bill reads "Cook · ৳1,500 to pay", as in Add expense. The mockup leaves out moving cash into the other fund; it stays, for the owner and managers (FR-105), as **Where does it go?** (Same fund, or the other one). The −/+ ৳50 buttons and the explanation boxes of the old pages go; the API refuses more than is held. `fund` and `bill` in the address open it on the right one. A refund says "Not an expense: it gives a member back money they paid in. It lowers the grocery fund once they confirm they got it.", naming the fund chosen _(changed on 30 Dec 2026, group 20)_ Ends with "Paid a shop, the landlord or a company? Use Expenses ›".                                                                                                       |
| Home (every role)                                | `WebManagerHome.html`, `WebKeeperHome.html`, `WebMemberHome.html`                         | Quick actions: **Add expense**, **Move money** and **To pay**, for every role (instead of Add groceries, Record payment and Bills to pay). Money given to you: **Pay ›** opens Add expense with that bill or name, **Hand back ›** opens Move money.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| Sidebar                                          | every `colivo-design/web/` screen                                                         | Home, Meals, **Expenses**, **Funds**; no I paid and no Bills to pay. Under Home settings, "Bills" becomes **Bill types** and "Funds" becomes **Fund keepers**, with their page titles, so no two items share a name.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |

## API

All under `/api/v1/`, in the `StandardResponse` envelope
([tech-stack.md → API response format](../tech-stack.md#api-response-format)).
Every endpoint names its home in `X-Colivo-Home`. Saves, decisions and
corrections of entries answer `SavedEntryOut` (Phase 4 group 14).

`EntryOut` gains: `paid_for`, `method`, `transaction_ref` (group 2);
`bill_category` (id, name, class), `bill` (id, month, note), `paid_to`
(contact id and name) (group 3); `original_id`, `returned`, `taken`,
`return_reason`, `taken_receipt_id`, and `returns` (the entry's returns,
with `money_back` confirmed and `left_to_return`) and `can_return` in the
answers about one entry (group 6); `replaced_by` (the current version's id),
`pending_correction` (id and amount, in lists too) and `can_correct`
(group 7). `BillOut` is `id`, `bill_category` (id, name, class), `month`,
`amount`, `due_on`, `note`, `paid_to` (name, primary phone), `paid`,
`waiting`, `left`, `status` (`not_paid`, `part_paid`, `paid`), `created_by`,
`removed_at`, `can_edit`.

| Method | Path                                                           | Role                               | Request                                                                                                                                                                                                                                                    | Response                                                                                                                                                                                                                                                                                                                                                                      |
| ------ | -------------------------------------------------------------- | ---------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| POST   | `/entries/fund-in` _(changed)_                                 | everyone                           | as Phase 4, plus `paid_for?` (`rent`, `prepaid`, `postpaid`, `general`; required for the home fund, none for the grocery fund), `method?` (`cash`, `bkash`, `nagad`, `bank`; required for the home fund), `transaction_ref?` (1–40, only with a method)    | 201 `SavedEntryOut`. 400 the home fund without `paid_for` or `method`, the grocery fund with `paid_for`, the holder doesn't hold that fund; 404; 409; 422 a transaction ID over 40 or without a method (group 2)                                                                                                                                                              |
| GET    | `/home/summary` _(changed)_                                    | everyone                           | —                                                                                                                                                                                                                                                          | `i_paid.fund` adds my confirmed payments into the home fund (group 2); `i_paid.pocket` adds bills from my pocket less their returns (groups 3, 6)                                                                                                                                                                                                                             |
| POST   | `/bills`                                                       | owner, manager                     | `id`, `bill_category_id`, `month` (its 1st), `amount`, `due_on?`, `note?`                                                                                                                                                                                  | 201 `BillOut`; the same `id` again 200. 400 an archived category, a month before the home's first month or after next month; 403; 404 another home's category; 409 the `id` used for something else; 422 amount, month not a 1st, note (group 3)                                                                                                                              |
| GET    | `/bills`                                                       | everyone                           | `month`                                                                                                                                                                                                                                                    | 200 `list[BillOut]`: the month's bills, not removed, with what is paid, waiting and left (group 3). Bills paid on the spot come from `GET /entries` (kind `bill`)                                                                                                                                                                                                             |
| GET    | `/bills/to-pay`                                                | everyone                           | `month`                                                                                                                                                                                                                                                    | 200: `lines` (bills with something left, and worked-out Landlord rent and estimate lines with `estimated`, `bill_category`, `amount`), `earlier` (by month), `by_class`, `total`, `free_to_spend`, `short_by`, `already_paid` (the month's payments) (group 3)                                                                                                                |
| PUT    | `/bills/{bill_id}`                                             | owner, manager                     | `amount`, `due_on?`, `note?`, `reason?`                                                                                                                                                                                                                    | 200 `BillOut`. 400 below what is paid or waiting; 403; 404; 409 removed; 422 (group 3)                                                                                                                                                                                                                                                                                        |
| POST   | `/bills/{bill_id}/remove`                                      | owner, manager                     | `reason?`                                                                                                                                                                                                                                                  | 200 `BillOut`. 400 something paid or waiting on it; 403; 404; 409 already removed (group 3)                                                                                                                                                                                                                                                                                   |
| POST   | `/entries/bills`                                               | everyone                           | `id`, `member_id?` (the payer; none = me), `occurred_on`, `bill_category_id`, `bill_id?`, `amount`, `note?` (required without `bill_id`), `paid_to_contact_id?`, `receipt_id`, `paid_from` (`pocket`, `home_fund`, `given`), `with_pocket`, `shared_part?` | 201 `SavedEntryOut` (confirmed for the owner or a manager, waiting otherwise). 400 more than left of the bill, more than the payer holds or was given, the grocery fund, a removed bill, date, receipt; 403 a member naming another; 404; 409; 422 (group 3; group 4: `given` and members)                                                                                    |
| POST   | `/entries/give` _(changed)_                                    | fund holders                       | as Phase 4, plus `bill_id` (required from the home fund, none from the grocery fund)                                                                                                                                                                       | 201, waiting for the member. 400 more than I hold or than free to spend, a bill with nothing left; 403 not a home fund holder; 404 (group 4)                                                                                                                                                                                                                                  |
| POST   | `/entries/handover` _(changed)_                                | holders; members for a hand-back   | as Phase 4; a hand-back of money given from the home fund                                                                                                                                                                                                  | as Phase 4 (group 4)                                                                                                                                                                                                                                                                                                                                                          |
| POST   | `/entries/groceries` _(changed)_                               | everyone                           | as Phase 4; a member may name another member, paid from `pocket` only                                                                                                                                                                                      | as Phase 4. 400 a fund or money given for another member (group 5; the 403 goes)                                                                                                                                                                                                                                                                                              |
| PUT    | `/entries/{entry_id}` _(changed)_                              | the sender, owner, manager         | the body of the entry's kind (`groceries`, `fund-in`, `bills`) without `id` and `member_id`, `reason?`                                                                                                                                                     | 200 `SavedEntryOut`. A **rejected** entry, by its sender, with a new `receipt_id`, goes back to waiting (group 5). 400 the same receipt on a resend; 403; 404; 409 confirmed, withdrawn, deleted or replaced (group 2: payments in; group 3: bills; group 5)                                                                                                                  |
| POST   | `/entries/{entry_id}/returns`                                  | the entry's member, owner, manager | `id`, `occurred_on`, `returned`, `taken` (0 when none), `note?` (what was taken), `taken_receipt_id?`, `reason` (`not_needed`, `wrong_item`, `damaged`, `other`), `receipt_id`                                                                             | 201 `SavedEntryOut` (the return; confirmed for the owner or a manager). 400 more than left to return, not confirmed, not groceries or a bill paid on the spot, `taken` above `returned`; 403; 404; 409; 422 no taken receipt with `taken` above 0 (group 6)                                                                                                                   |
| POST   | `/entries/{entry_id}/corrections`                              | the entry's member, owner, manager | `id`, the body of the entry's kind without `member_id`, `reason` (1–200)                                                                                                                                                                                   | 201 `SavedEntryOut` (the new version: waiting for a member's, confirmed for the owner's or a manager's). 400 a member changing the fund, holder or shared part, an amount below the shared part, no new receipt for a new amount, cash below ৳0; 403 another member's entry; 404; 409 not confirmed, a correction already waiting, a kind that isn't corrected; 422 (group 7) |
| POST   | `/entries/refund`                                              | owner, manager                     | `id`, `member_id`, `occurred_on`, `amount`, `method`, `transaction_ref?`, `receipt_id`                                                                                                                                                                     | 201 `SavedEntryOut`, waiting for the member. 400 more than I hold or than free to spend, to myself, a member who has left; 403; 404; 409; 422 (group 8)                                                                                                                                                                                                                       |
| POST   | `/entries/{entry_id}/confirm`, `/reject` _(changed)_           | whose turn it is                   | as Phase 4                                                                                                                                                                                                                                                 | Payments in and corrections of them: the holder; bills, returns and corrections of groceries and bills: the owner or a manager; refunds: the member ("Not received" is a reject) (groups 2–8)                                                                                                                                                                                 |
| GET    | `/entries`, `/entries/waiting`, `/entries/updates` _(changed)_ | everyone                           | as Phase 4                                                                                                                                                                                                                                                 | New kinds included; `GET /entries` lists current versions only; `waiting` adds payments, bills, returns, corrections and refunds waiting for me; `updates` adds corrections by someone else and groceries I recorded for another member, decided (groups 2–8)                                                                                                                 |
| GET    | `/funds` _(changed)_                                           | everyone                           | `month`                                                                                                                                                                                                                                                    | `with_shoppers` names the bill of money given for a bill; money put in carries purpose and method (groups 2, 4)                                                                                                                                                                                                                                                               |

**Groups 10 and 11.** `new_bill` is `name` (1–40) and `bill_class` (`prepaid`,
`postpaid`, `other`): a bill saved to our bills with the entry, in one
transaction. A one-off bill sends none; it names the Household category.
`GET /bills` goes: no page reads it any more. An entry, a bill, a To pay line
and money given for a bill say the name they show by: a Household one's note,
or its items' names.
Everything not listed is unchanged.

| Method    | Path                                                                 | Role           | Request                                                                                                                                                                                             | Response                                                                                                                                                                                                                                                                  |
| --------- | -------------------------------------------------------------------- | -------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| POST      | `/entries/bills` _(changed)_                                         | everyone       | One of `bill_id`, `bill_category_id` or `new_bill`. Paid on the spot, `lines` (1–50 of `name`, `price`) may stand in for `amount` and `note`. `note` is required only for Household without `lines` | 201 `SavedEntryOut`. 400 household things that don't say what they were; 403 `new_bill` from anyone but the owner or a manager; 409 a name already in our bills; 422 none or two of the three, `lines` with `bill_id` or with `amount` or `note`, class `rent` (group 10) |
| POST      | `/bills` _(changed)_                                                 | owner, manager | One of `bill_category_id` or `new_bill`                                                                                                                                                             | 201 `BillOut`. 409 a name already in our bills; 422 neither or both (group 10)                                                                                                                                                                                            |
| GET       | `/bill-categories` _(changed)_                                       | everyone       | —                                                                                                                                                                                                   | Each gains `starting` (`household`, `landlord_rent` or null), so the web knows Household, which can be renamed (group 10)                                                                                                                                                 |
| GET       | `/entries` _(changed)_                                               | everyone       | as before                                                                                                                                                                                           | `spent` (`total`, `groceries`, `bills`: confirmed, less returns) replaces `total`; a save that changes it answers with it too, in place of `month_total`. `spendable_by` gains `given_for_bills` (group 10)                                                               |
| GET       | `/bills/to-pay` _(changed)_                                          | everyone       | as before                                                                                                                                                                                           | Loses `by_class` and `already_paid`: no page reads them (group 10)                                                                                                                                                                                                        |
| PUT, POST | `/entries/{entry_id}`, `/entries/{entry_id}/corrections` _(changed)_ | as before      | A bill paid on the spot takes `lines` (group 10); a payment in takes `note` (group 11)                                                                                                              | as before                                                                                                                                                                                                                                                                 |
| POST      | `/entries/fund-in` _(changed)_                                       | everyone       | `note?` (1–200), only with `paid_for: general`                                                                                                                                                      | 201. 422 a `note` with another purpose or none (group 11)                                                                                                                                                                                                                 |
| POST      | `/entries/give` _(changed)_                                          | fund holders   | From the home fund, one of `bill_id`, `note` (1–200) or `new_bill`; from the grocery fund, none                                                                                                     | 201, waiting for the member. 400 none of them from the home fund, or any from the grocery fund; 403 `new_bill` from a fund keeper; 409 a name already in our bills; 422 two of them (group 11)                                                                            |
| GET       | `/funds` _(changed)_                                                 | everyone       | as before                                                                                                                                                                                           | Each fund gains `refunded_total`; `with_shoppers` gains `given_for`, the words of money given for something that isn't a bill to pay (group 11)                                                                                                                           |
| GET       | `/entries` _(changed)_                                               | everyone       | as before                                                                                                                                                                                           | Only groceries and bills paid, each an `EntryRowOut`. Gains `to_pay` (`total`, `count`: the total and number of lines `GET /bills/to-pay` answers for that month, earlier months and Estimated lines included). Loses `months`: no page reads it (group 12)               |
| GET       | `/entries/moves` _(new)_                                             | everyone       | `month` (its 1st; none = this month)                                                                                                                                                                | 200 `month` and `entries`: the month's money put in, given, handed over, handed back and refunded, latest first, each an `EntryRowOut`. 400 a month not offered (group 12)                                                                                                |

**Group 12.** `EntryRowOut` is an entry in a month's list: `id`, `kind`,
`occurred_on`, `amount`, `pocket_part`, `shared_from`, `fund`, `to_fund`,
`member`, `holder`, `note`, `lines`, `status`, `created_by`, `updated_at`,
`reject_reason`, `reject_note`, `paid_for`, `bill_category`, `bill_name`,
`bill`, `original_id`, `money_back`, `waiting_for`, `can_confirm`,
`can_withdraw` and `pending_correction`. `EntryOut` is those and the rest,
unchanged: an entry's page, `/entries/waiting`, `/entries/updates` and every
save still answer it.

**Group 13.** `EntryRowOut`, and so `EntryOut`, gains `counted`: how much of
groceries or a bill paid is in what the month spent _(gone in group 14)_. That is its amount less
its confirmed returns once it is confirmed, else 0; null for other kinds. No
endpoint is added, and the filters make no request.

**Group 14.** Everyone in the home may read all three:

| Method | Path                         | Request                                                                                                                                                                                 | Response                                                                                                                                                                                                                                                                                                         |
| ------ | ---------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GET    | `/entries` _(changed)_       | `month?`, `kind?` (`grocery`, `bill`), `member_id?`, `source?` (`pocket`, `grocery_fund`, `given`, `home_fund`), `status?` (`waiting`, `confirmed`, `rejected`, `withdrawn`), `cursor?` | 200 `month`, `entries` (at most 30 `EntryRowOut`, latest first) and `next_cursor` (null on the last page). Loses `spent`, `to_pay` and `spendable_by`. 400 a month not offered, or a cursor that isn't one of ours; 422 another value of `kind`, `source` or `status`                                            |
| GET    | `/entries/summary` _(new)_   | `month?`, `member_id?`, `source?`, `status?`                                                                                                                                            | 200 `month`; `spent` (`total`, `groceries`, `bills`) of the expenses the filters keep: what counts of them, or their amounts when `status` is one that doesn't count; `to_pay` and `payers` (`id`, `name`; everyone who paid an expense in the list, A to Z), both whatever the filters. 400 a month not offered |
| GET    | `/entries/spendable` _(new)_ | —                                                                                                                                                                                       | 200 what each member can spend now, as `spendable_by` was                                                                                                                                                                                                                                                        |

`next_cursor` holds the last row's day, time made and id, encoded: the web
sends it back as it is and never reads it. A `member_id` of another home keeps
nothing. `EntryRowOut` and `EntryOut` lose `counted`, and `SavedEntryOut` loses
`spendable_by`: nothing reads them any more.

**Group 15.** No endpoint is added:

| Method    | Path                                               | Request   | Response                                                                                                                 |
| --------- | -------------------------------------------------- | --------- | ------------------------------------------------------------------------------------------------------------------------ |
| GET       | `/entries/spendable` _(changed)_                   | —         | 200 every current member, A to Z, those with nothing to spend included. Each has `id` (was `member_id`) and gains `name` |
| POST      | `/entries/groceries`, `/entries/bills` _(changed)_ | as before | 201, or 200 for a retry, `SavedEntryOut` whose `funds` is always null                                                    |
| POST, PUT | every save and decision of an entry _(changed)_    | as before | `SavedEntryOut` gains `to_pay`                                                                                           |

`to_pay` is the `total` and `count` that `GET /entries/summary` answers for the
entry's month; null when the entry isn't a bill paid. Request bodies don't
change: they carry only what was typed. **Something else** is sent as
**+ Another bill** is: Household with its name as `note`, or `new_bill`.

**Group 16.** No endpoint is added:

| Method    | Path                                                                 | Request                                                                      | Response                                                                                                                                                |
| --------- | -------------------------------------------------------------------- | ---------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| POST      | `/entries/groceries`, `/entries/bills` _(changed)_                   | Gain `new_paid_to?` (`name`, `phone?`); groceries gain `paid_to_contact_id?` | 201 as before. 403 `new_paid_to` from a member or fund keeper; 404 another home's contact; 400 one who left; 422 both fields, or a phone that isn't one |
| PUT, POST | `/entries/{entry_id}`, `/entries/{entry_id}/corrections` _(changed)_ | The same two, for groceries and bills                                        | As above                                                                                                                                                |
| POST, PUT | `/bills`, `/bills/{bill_id}` _(changed)_                             | The same two                                                                 | As above                                                                                                                                                |

On a new bill or payment, `paid_to_contact_id` left out means the usual
contact (for a payment of a bill the home owes, that bill's); `null` means no
one. In an edit or a correction, left out means unchanged. `EntryOut.paid_to`
is also filled for groceries, and `BillOut.paid_to` is the bill's own.

**Group 17.** `GET /entries/moves` gains the list's filters (`fund?`,
`member_id?`) and `cursor?`, and answers at most 30 with `next_cursor`, by
group 14's rules. It also answers `people`: everyone who paid or got money
that month, whatever the filters, for the Person list.

**Group 18.** Everyone in the home may read all three:

| Method | Path                           | Request       | Response                                                                                                                                                                                                                                                                                             |
| ------ | ------------------------------ | ------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GET    | `/entries/choices` _(new)_     | —             | 200 `payees` (`id`, `name`, `kind`): the current contacts, A to Z, without the landlord for a member or fund keeper, as on Contacts; `bills` (`id`, `name`, `starting`, `paid_to`): our bills, A to Z, `paid_to` being the usual contact's `id`, `name` and `kind`, or null for none or one who left |
| GET    | `/entries` _(changed)_         | as before     | Gains `spent` (`total`, `groceries`, `bills`): what the filters' expenses come to, whatever the `kind`, by group 14's rules. Only on the first page with `member_id`, `source` or `status`; else null                                                                                                |
| GET    | `/entries/summary` _(changed)_ | `month?` only | 200 as before, for the whole month. Loses `member_id`, `source` and `status`                                                                                                                                                                                                                         |

`GET /contacts`, `GET /bill-categories` and `GET /bills/to-pay` answer as
before, with fewer queries.

**Group 19.** Everyone in the home may read all three:

| Method | Path                              | Request       | Response                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| ------ | --------------------------------- | ------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GET    | `/funds` _(changed)_              | Loses `month` | 200 a row per fund: `id`, `kind`, `keepers`, `total`, `with_shoppers_total`, `running_low`, `holders`, `with_shoppers` (those with some left: who, what for, whether none is spent since the last money given, what is left, handed back and free to spend) and `waiting`, as list rows (`EntryRowOut`) with the amount a correction replaces. Loses `put_in`, `spent`, their totals, `refunded_total`, and the month's part of `with_shoppers` |
| GET    | `/entries/moves` _(changed)_      | as before     | Gains `totals`, a row per fund: `put_in`, `spent` and `refunded` in the month, whatever the filters. Only on the first page; else null                                                                                                                                                                                                                                                                                                          |
| GET    | `/funds/{fund_id}/in-out` _(new)_ | —             | 200 this month's rows of Home's card: day, whether put in, spent or given, what was bought, who, the amount, and what is left of money given. 404 another home's fund                                                                                                                                                                                                                                                                           |

`SavedEntryOut` has `funds` in the new shape, and `totals` for the entry's month
and the funds it changed; both null for a new expense, as before.
`PUT /funds/{fund_id}/keepers` answers the new shape.

`keepers` stays though Funds doesn't show it: Settings then needs no request of
its own, and it is a few names. `with_shoppers_total` stays for Home's "Plus
৳500 given to Maruf", as the web adds up no money.

**Group 20.** `POST /entries/refund` gains `fund_id` (required). 400 more than I
hold of that fund; 404 another home's fund; the rest as before.

**Group 21:**

| Method | Path                             | Role                                      | Request                                                  | Response                                                                                                                                                         |
| ------ | -------------------------------- | ----------------------------------------- | -------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| POST   | `/entries/fund-in` _(changed)_   | Everyone; `new_fund` the owner, managers  | `fund_id` or `new_fund` (`name`), one of them            | 201 as before, `funds` with the new one. 403 `new_fund` from anyone else; 409 a name in use; 400 a closed fund, or a purpose for a new fund; 422 both or neither |
| POST   | `/entries/handover` _(changed)_  | as before; `new_fund` the owner, managers | `to_fund_id` or `new_fund`, or neither for the same fund | As above                                                                                                                                                         |
| PUT    | `/funds/{fund_id}` _(new)_       | Owner, manager                            | `name`                                                   | 200 the fund. 400 the grocery or home fund, or a closed one; 404; 409 a name in use                                                                              |
| POST   | `/funds/{fund_id}/close` _(new)_ | Owner, manager                            | —                                                        | 200. 400 the grocery or home fund, money left in it, or something waiting; 404                                                                                   |

Every answer that names a fund gives its `id`, `kind` and `name` ("Home fund",
"Grocery fund" or the new fund's), so the web and the Flutter app work out no
names. The `fund` filter of `GET /entries/moves` takes the fund's id instead of
its kind. `GET /funds` lists the open funds.

**Group 22** changes nothing: `can_spend`, `locked`, `handing_to` and `to_fund`
are already sent.

**Group 23:**

| Method    | Path                                                                                    | Role                   | Request                                                                                     | Response                                                                                                                                           |
| --------- | --------------------------------------------------------------------------------------- | ---------------------- | ------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| POST      | `/entries/give` _(changed)_                                                             | Whoever holds the fund | `fund_id` any open fund; at most one of `bill_id`, `note`, `new_bill`; none means groceries | 201 as before. 400 more than I hold; 403 not a holder; 404 another home's fund                                                                     |
| POST, PUT | `/entries/groceries`, `/entries/bills`, `/entries/{id}` and its corrections _(changed)_ | as before              | `paid_from` is `pocket`, `held` or `given`; `fund_id` with the last two                     | as before. 400 more than the payer has, or not a holder; 404 another home's fund; 422 a missing `fund_id`, or one with `pocket`                    |
| GET       | `/entries/spendable` _(changed)_                                                        | Everyone               | —                                                                                           | 200 `funds` (the open ones: `id`, `kind`, `name`) and `members`, each with `cash`: a row per fund they have some of, `fund_id`, `held` and `given` |
| GET       | `/entries` _(changed)_                                                                  | Everyone               | `source` is `pocket` or `given`; new `fund`, for cash held of it                            | as before. 422 both                                                                                                                                |
| GET       | `/entries/summary` _(changed)_                                                          | Everyone               | as before                                                                                   | Gains `funds`: those that paid one of the month's expenses, closed ones too                                                                        |

`GET /entries/{id}` says what its payer can spend in the same `cash` rows, with
the same `funds` beside them, as its form needs their names. It also has
`cant_change`: why nothing about it can change once the fund that paid it is
closed, or none. The values `grocery_fund` and `home_fund` and the fields `given_for_bills` and
`given` go. Every current member is listed, as Move money shows their names; one
who has nothing has an empty `cash`, so the answer grows with the money that is
out, not with members times funds. `can_pay` in
`GET /bills/to-pay` is true for whoever holds any fund.

**Group 24** changes nothing: `GET /funds` and `GET /entries/moves` already say all
of it.

**Group 25.** No endpoint is added:

| Method | Path                                                                         | Request                                                                                                                                                                             | Response                                                                                                                                                                                                                                                                                                                                                                                                                       |
| ------ | ---------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| POST   | `/entries/groceries`, `/entries/bills` _(changed)_                           | `parts` (2–10 of `member_id?`, `paid_from`, `fund_id?`, `amount`) in place of `member_id`, `paid_from`, `fund_id`, `with_pocket` and `shared_part`; the rest is the whole expense's | 201 `SavedEntryOut` of the first part, whose id is the `id` sent; 200 for a retry. 400 a member naming another's fund cash or money given, more than a payer has, more than is left of the bill, a member who left; 403 a member's bill with no part of their own; 404 another home's member or fund; 409; 422 parts that don't add up, the same person and source twice, both ways at once, or `parts` on a bill not paid yet |
| PUT    | `/entries/{entry_id}` _(changed)_                                            | `parts` as above, but 1 to 10 of them, so one left says who paid; or one payer as before                                                                                            | 200, the whole expense, whichever part's id is sent. As above, and 409 once it is decided                                                                                                                                                                                                                                                                                                                                      |
| POST   | `/entries/{entry_id}/confirm`, `/reject`, `/withdraw`, `/delete` _(changed)_ | as before                                                                                                                                                                           | 200, every part together, whichever part's id is sent. `updated_at` is the expense's latest, so nobody confirms what they didn't see                                                                                                                                                                                                                                                                                           |
| POST   | `/entries/{entry_id}/corrections`, `/returns` _(changed)_                    | as before, no `parts`. A part's correction is `kind: "part"` with `id`, `amount`, `paid_from`, `fund_id?`, `receipt_id` and `reason`                                                | 201, for that part alone. 400 a grocery or bill correction sent for a part, as it could change the date, name, items, Paid to or bill, and `part` for an expense not in parts                                                                                                                                                                                                                                                  |
| GET    | `/entries`, `/entries/waiting`, `/entries/updates` _(changed)_               | as before                                                                                                                                                                           | One row for an expense in parts, and 30 rows a page count it once                                                                                                                                                                                                                                                                                                                                                              |

`EntryRowOut`, and so `EntryOut`, gains `split`, null for an expense not in parts:
`amount` (the total), `kept` (what the filters keep of it) and `parts` (`id`,
`member`, `amount`, `pocket_part`, `shared_from`, `fund`, `money_back`,
`pending_correction`), so opening a row asks for nothing. Any part's page has the
expense's items and receipt.

## Data model changes

Agreed with the user at Gate 0 on 22 Dec 2026. The full schema and the ER
diagram are in [data-model.md](../data-model.md); the decision is under
[Bills, payments, returns and corrections](../data-model.md#bills-payments-returns-and-corrections-agreed-22-dec-2026).

- **New table `bill`** (group 3): a bill the home owes before it is paid
  (category, month, amount, due date, note, who added it, removed). Bills
  paid on the spot have no `bill` row (2A).
- **`entry` kinds** gain `bill` (group 3), `return` (group 6) and `refund`
  (group 8); **`entry.status`** gains `replaced` (group 7).
- **New `entry` columns:** `paid_for`, `method`, `transaction_ref`
  (group 2); `bill_category_id`, `bill_id`, `paid_to_contact_id` (group 3;
  `bill_id` on `give` in group 4); `original_id`, `returned`, `taken`,
  `taken_receipt_id`, `return_reason` (group 6). All on `entry` with
  per-kind CHECKs (4A). Rejected: detail tables `entry_bill_payment` and
  `entry_return` (a join in every list, and rules the database can't check).
- **Payments in are `fund_in`** with `paid_for` (3A). Rejected: a new kind
  `payment` (the same flow twice).
- **Corrections are versions** (1A): a new entry with `original_id`; the
  version it replaces becomes `replaced`. One version counts and one
  correction waits at a time (two partial unique indexes); `receipt_id` is
  unique only on first versions and returns. Rejected: applying a correction
  in place (overturns "a confirmed entry is never overwritten") and delta
  entries (can't express a changed date or items).
- **A return's `amount` is the money back** (`returned − taken`, ৳0
  allowed); its `pocket_part` is the pocket back.
- **`change_log.entity`** gains `bill` (group 3).
- **Migrations:** group 2 `<rev>_payments.py`; group 3 `<rev>_bills.py`;
  group 4 `<rev>_bill_money.py`; group 6 `<rev>_returns.py`; group 7
  `<rev>_corrections.py`; group 8 `<rev>_refunds.py`. Groups 5 and 9 change
  no table. Phase 4 data is untouched: new columns are null and earlier
  money put in keeps `paid_for` null.
- **Groups 10 and 11 change no table and need no migration** (24 Dec 2026).
  Existing columns carry more: `entry_item` rows on bills paid on the spot,
  `entry.note` on a general payment and on money given from the home fund. A
  one-off bill is an entry (or, not paid yet, a `bill` row) of the Household
  category with its name in `note`.
- **Groups 12 and 13 change no table and need no migration** (27 Dec 2026).
- **Group 14 adds one index,** `entry(home_id, occurred_on, created_at, id)`,
  and changes no column (agreed with the user on 28 Dec 2026).
- **Group 15 changes no table and needs no migration** (28 Dec 2026).
- **Group 16** (agreed with the user on 28 Dec 2026): new
  `bill.paid_to_contact_id` (FK `contact`, null = no one), filled in the
  migration from each bill's category, so To pay reads as before;
  `entry.paid_to_contact_id` is allowed on groceries too. Rejected: the payee
  as plain text (no phone, and one person under two spellings).
- **Groups 19 and 20 change no table and need no migration** (30 Dec 2026).
- **Group 21** (agreed with the user on 30 Dec 2026): `fund` gains `name`
  (1–40 characters, for custom funds only) and `closed_at` (custom funds only),
  and a unique index on `(home_id, lower(name))` of the open ones;
  `change_log.entity` gains `fund`. Migration `<rev>_new_funds.py`; existing
  funds and entries don't change. Rejected: names stored for the two starting
  funds (a second copy of fixed words); a table for custom funds (every money
  rule already works on `fund`); deleting a fund (its entries name it).
- **Groups 22 and 23 change no table and need no migration** (agreed with the user
  on 30 Dec 2026). `entry` already names the fund and whether held or given cash
  paid. Money given is no longer limited to one purpose, and a bill may be paid
  from any fund. Rejected: a balance of money given per purpose.
- **Group 24 changes no table and needs no migration** (30 Dec 2026).
- **Group 25** (agreed with the user on 31 Dec 2026): new `entry.split_id` (FK
  `entry`, null = not in parts), the first part's id on every part, the first
  included, for groceries and bills only; `uq_entry_receipt_id` also lets the other
  parts share the first one's receipt; new partial index `ix_entry_split_id`.
  Migration `<rev>_split_payments.py`; no row changes. Its downgrade deletes the
  expenses in parts, as the refunds' does its own. Priced items are kept once, on
  the first part, and add up to the expense's total: the one exception to "an
  entry's amount is their sum". Rejected: a table `expense_split` (a join in every
  read, and the receipt in two places); a table of payers inside an entry (it
  rewrites every money rule and moves every entry).
- **Group 17 changes no table and needs no migration:** group 14's index
  serves Funds' list.

## Decisions

| Decision                               | Choice                                                                                                                                                                                          | Why                                                                                                                                   |
| -------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| Scope                                  | I paid and payments in; bills and Bills to pay; returns and corrections; refunds                                                                                                                | User's choice (22 Dec 2026): all four                                                                                                 |
| Groups                                 | Groundwork → payments in + I paid → bills + Bills to pay + Mark paid → money given for a bill + I paid a bill → fix & resend + groceries for another → returns → corrections → refunds → verify | User's choice: one group per feature, one branch and pull request                                                                     |
| Merge bar                              | Phase 4's checks, CI green and a `/security-review` of the branch                                                                                                                               | User's choice: money code                                                                                                             |
| Telling members                        | Home's Your entries and Needs you, worked out from entries                                                                                                                                      | User's choice; the `notification` table waits for Phase 8's Inbox                                                                     |
| Corrections                            | Versions: a new entry with `original_id`; the old one `replaced`                                                                                                                                | Gate 0 (1A): keeps "a confirmed entry is never overwritten"; totals already read only confirmed and waiting rows                      |
| Bills                                  | `bill` rows only for bills owed; bills paid on the spot are `bill` entries                                                                                                                      | Gate 0 (2A): matches the design's Who paid (Not paid yet, a member, the home fund); a member's rejected payment leaves no bill behind |
| Payments in                            | `fund_in` with `paid_for`                                                                                                                                                                       | Gate 0 (3A): the pay-a-holder flow already built                                                                                      |
| Kind-specific columns                  | On `entry`, with per-kind CHECKs                                                                                                                                                                | Gate 0 (4A): revisits the 19 Nov sketch's detail tables; every rule in the database, every sum over one table                         |
| Worked-out bill lines                  | Landlord rent and default estimates show on Bills to pay without a row until paid or entered                                                                                                    | Gate 0: no monthly job to create rows; Phase 6's one-month estimates change the amount, not the shape                                 |
| Earlier unpaid bills                   | "From \<month>", worked out live                                                                                                                                                                | Gate 0: no month close yet; the carried-bills question stays open for Phase 6                                                         |
| Editing a bill                         | In place, logged, never below what is paid or waiting; removed only with nothing paid or waiting                                                                                                | Gate 0: a bill is what the home owes, not a money movement (as rent rows)                                                             |
| Bill payment cap                       | Up to what is left of the bill, under a lock on the bill row                                                                                                                                    | Gate 0: two payments at once can't overpay a bill                                                                                     |
| Which fund pays bills                  | The home fund only, from held cash or money given, plus the pocket _(changed in group 23: any fund)_                                                                                            | Gate 0, FR-71                                                                                                                         |
| Money given for a bill                 | Names its bill; not locked to that bill                                                                                                                                                         | Gate 0: the payer may pay a second bill with it; the cash per holder rules already hold                                               |
| Returns                                | On groceries and bills paid on the spot; money back to the pocket first, the shared part back to the cash it came from                                                                          | Gate 0, FR-102; a bill owed to a provider isn't returned to a shop                                                                    |
| A member's correction                  | Can't change who, the fund, the holder or the shared part                                                                                                                                       | Gate 0: a waiting correction then moves no cash, so the old values alone count until it is confirmed                                  |
| Changing the kind                      | Not by a correction: delete the groceries and enter a bill                                                                                                                                      | Gate 0: a version keeps its kind, so returns and totals stay simple                                                                   |
| Fix and resend                         | The sender edits the rejected entry, with a new receipt; it waits again                                                                                                                         | Gate 0, FR-91 and the design's "+ New receipt (required)"; a rejected entry never counted                                             |
| Refund                                 | `holder_id` the payer, `member_id` the member; waits for the member, locked in the payer's cash                                                                                                 | Gate 0, FR-17; like money given                                                                                                       |
| Lowering a payment in                  | Refused if the holder's cash would go below ৳0                                                                                                                                                  | Gate 0, BR-23                                                                                                                         |
| Remove request                         | A member asking to remove a confirmed entry: later                                                                                                                                              | Gate 0: the owner or a manager deletes it meanwhile                                                                                   |
| Method                                 | Required for new payments in and refunds; optional on money put into the grocery fund from Phase 4's form                                                                                       | FR-16; Phase 4's rows have none                                                                                                       |
| Who confirms a fund keeper's Mark paid | The owner or a manager                                                                                                                                                                          | FR-75: anything a fund keeper adds                                                                                                    |
| Groceries for another member           | From the buyer's pocket only                                                                                                                                                                    | Phase 4: whose cash a grocery spends is the buyer's own; the sender can't spend the buyer's held cash                                 |
| Module                                 | `bill` in `bills/models.py` beside `BillCategory`; bills to pay, bill payments, returns, corrections and refunds in `ledger/service.py`                                                         | `ledger` owns every money rule and already reads bill categories; no service imports the other both ways                              |
| Nav                                    | **I paid** and **Bills to pay** for every role; Expenses stays                                                                                                                                  | The design's member nav has I paid; Phase 4 gave Expenses to everyone                                                                 |
| Money on the web                       | The web never adds or subtracts money, except the agreed displays: items' running sum and a return's Money back                                                                                 | Phase 4's rule; the backend answers the rest                                                                                          |
| October 2026                           | Rabbi's ৳3,690 groceries from his pocket, ৳1,050 internet bill and ৳6,670 rent give Home's **I paid** ৳11,410                                                                                   | `colivo-design/mobile/MyBill.html`, BR-6; the first credits check to the paisa                                                        |

**Groups 10 and 11** (24 Dec 2026):

| Decision                          | Choice                                                                                         | Why                                                                                                                                                                |
| --------------------------------- | ---------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Two places                        | Expenses for money that left the home, Funds for money still in someone's hands; one form each | User's choice: easy for everyone to use                                                                                                                            |
| "One form" in code                | One popup whose first choice picks a small form; no single component with every field          | KISS: a shared form would need a condition on almost every field                                                                                                   |
| Unpaid bills                      | In Expenses, on To pay; an expense only once paid                                              | User's choice                                                                                                                                                      |
| Fund first, then purpose          | "Which fund?", then "What is it for?" for the home fund                                        | User's choice: rent, prepaid, postpaid and general already are the home fund                                                                                       |
| One-off bills                     | The Household category, with the name in `note`                                                | It is the design's Ad-hoc category (FR-05), shared equally. Rejected: a bill with no category (a new CHECK, and no class for the statement to split by)            |
| Who saves a new bill to our bills | The owner and managers; anyone pays a one-off                                                  | User's choice: as adding a bill in Settings                                                                                                                        |
| New bill with the entry           | `new_bill` in the entry's own request                                                          | User's choice: one request; one transaction, so never a bill without its payment. A retry finds the saved entry first                                              |
| Money given for a one-off bill    | The words on the give, no `bill` row                                                           | The real price then counts with no new rule: the member reports a bill paid on the spot. Rejected: a `bill` row with a guessed amount, which would cap the payment |
| A bill's shown name               | Worked out by the backend                                                                      | One rule for the web and the Flutter app                                                                                                                           |
| Paying an Estimated line          | Two requests: the bill for its month, then its payment                                         | December's bill stays December's when it is paid in January. Rejected: paying it on the spot, which counts it in the month of the payment                          |
| Costs more than was given         | The extra is the member's pocket part, credited                                                | User's choice, FR-98                                                                                                                                               |
| Refunds                           | Funds, never Expenses                                                                          | User agreed: a refund is the member's own money; as an expense everyone would share it                                                                             |
| A purpose in one's own words      | `general` with `note`                                                                          | No new purpose for the statement to handle                                                                                                                         |
| Old addresses                     | Removed, with no redirects                                                                     | The app isn't released, so there are no saved links to keep                                                                                                        |
| Custom funds                      | Listed if the home has any; made after the MVP                                                 | User's choice; they need members, collecting and month-close rules                                                                                                 |

**Group 12** (27 Dec 2026):

| Decision                   | Choice                                                                                | Why                                                                                                                                                                                                                                     |
| -------------------------- | ------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Still to pay on first view | `to_pay` (total and count) in `GET /entries`                                          | User's choice: the card and the tab's number stay as designed with one request. Rejected: no number until To pay is opened                                                                                                              |
| Funds' list                | Its own endpoint, `GET /entries/moves`                                                | The two pages need different data: Funds has no use for `spent`, `to_pay` or `spendable_by`. Rejected: a `type` option on `/entries`, whose answer would change shape with it. Cost: going from Expenses to Funds makes its own request |
| Fewer fields               | One row shape for both lists, `EntryRowOut`, which `EntryOut` extends                 | One field list to keep. In the user's December, 24 entries of 56 fields (31 KB) become 13 of 27 (about 8.5 KB)                                                                                                                          |
| `spendable_by`             | Stays in `GET /entries`                                                               | Add expense reads it there; a request of its own would cost more than its few rows                                                                                                                                                      |
| How fresh Still to pay is  | As fresh as the month's list, which the web keeps for a minute; To pay is always read | The cards beside it are as old. Our own saves update it at once                                                                                                                                                                         |
| Uncounted amounts          | Struck through on Expenses                                                            | The user agreed: ৳4,514 of rows beside ৳2,754 spent looked like a mistake; ৳1,760 of it was rejected or withdrawn                                                                                                                       |

**Group 13** (27 Dec 2026):

| Decision                       | Choice                                                                                  | Why                                                                                                                                                                                                                      |
| ------------------------------ | --------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Which cards follow the filters | The first three of the four                                                             | User's choice. Rejected: one card for the open tab, a total row under the table                                                                                                                                          |
| Who works out a filtered total | The server says how much of each row counts (`counted`); the web adds up the rows shown | At once, with no request. What counts stays a rule of the server's alone. Rejected: a request at every filter; the web working out what counts. This relaxes Phase 4's "no money arithmetic on the web" for this one sum |
| With no filter                 | The server's `spent`, as before                                                         | Its total is already in the answer, and the tests of it stay                                                                                                                                                             |

**Group 14** (28 Dec 2026):

| Decision                             | Choice                                                | Why                                                                                                                                                                                                          |
| ------------------------------------ | ----------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Pages                                | A cursor on day, time made and id; 30 rows            | User's choice. Page numbers repeat or skip rows when an expense is added meanwhile, and get slower further down                                                                                              |
| Who works out the cards              | The server, for the filters chosen                    | User's choice; it replaces group 13's adding up on the web, which needed the whole month loaded                                                                                                              |
| How many requests                    | Rows, cards and spendable money apart                 | Each is read only when it changes: Show more and a tab need no totals, and only the form needs spendable money. Rejected: one answer with everything, which works out the bills to pay again at every filter |
| Loading more _(changed in group 16)_ | A Show more button                                    | User's choice. Works with a keyboard, and the page's end stays reachable. Rejected: loading while scrolling                                                                                                  |
| Cost                                 | A filter or tab makes a request, where it was at once | Kept for a minute, as every read is                                                                                                                                                                          |
| The index                            | Not partial, no kind in it                            | Every home's month is read in this order, Funds' too                                                                                                                                                         |

**Group 15** (28 Dec 2026):

| Decision                                    | Choice                                         | Why                                                                                                                                                                                                                                                                                                         |
| ------------------------------------------- | ---------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| When the form reads _(changed in group 18)_ | Each choice its own, when first chosen         | User's choice. Rejected: one answer with every choice's data, which groceries don't need and which would repeat our bills and contacts, already kept for their own pages                                                                                                                                    |
| How fresh spendable money is                | Kept for a minute                              | User's choice; it replaces B85's read at every opening. The server's checks don't change, so nothing can be overspent                                                                                                                                                                                       |
| Who can pay                                 | Names come with the spendable money            | One request instead of two, and the form no longer reads everyone's phone, room and photo link for a list of names                                                                                                                                                                                          |
| What a saved expense answers                | As before, with `to_pay` and without the funds | The funds are 12.6 of its 13.9 KB, and Expenses doesn't show them; Funds reads its cash again when next opened. Decisions keep `funds`: Home shows them. Rejected: an answer with the row's fields only, which saves about 0.6 KB more and needs a second answer to keep, and 29 tests changed instead of 2 |
| How Still to pay is updated                 | `to_pay` in the answer                         | The same way as `spent`; replaces reading all the bills to pay for two numbers                                                                                                                                                                                                                              |
| To pay _(kept for a minute since group 16)_ | Still read each time it opens (B74)            | It is where bills are chosen to be paid                                                                                                                                                                                                                                                                     |
| A new kind of expense                       | A fourth choice, **Something else**            | User's choice. Rejected: a button for each kind saved, which grows without end and needs one more request to open                                                                                                                                                                                           |

**Groups 16 and 17** (28 Dec 2026):

| Decision                       | Choice                                        | Why                                                                                                                                                    |
| ------------------------------ | --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Someone not in Contacts        | A new contact, saved with the expense         | User agreed. Rejected: plain text on the expense, with no phone and no reuse                                                                           |
| Who adds someone new           | The owner and managers                        | User agreed: as on Contacts. Rejected: anyone, as a rejected expense would leave its contact behind                                                    |
| Whom an unpaid bill is owed to | Copied to the bill when it is added           | The same rule as payments (FR-111), and "no one" can be said. Rejected: null meaning the usual contact, where "no one" can't be told apart             |
| How fresh To pay is            | Kept for a minute                             | User's choice; replaces B74's read at every opening. The server's checks don't change                                                                  |
| Loading more                   | On scrolling, with Show more kept             | User's choice; replaces group 14's button alone. The button keeps the keyboard way and the retry                                                       |
| Money for an Estimated line    | Given for the bill's name, with no `bill` row | The real price counts (B68). Rejected: adding the bill at its estimate, which would cap the payment. Cost: the line doesn't say money was given for it |
| Funds' pages                   | A group of their own                          | The user agreed: they need backend work of their own                                                                                                   |

**Group 18** (29 Dec 2026):

| Decision                        | Choice                                          | Why                                                                                                                                                                                                                              |
| ------------------------------- | ----------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| The form's choices              | One answer of their own, `GET /entries/choices` | User agreed; it changes group 15's "each choice its own". Every choice needs the contacts since group 16, and our bills as names add little. Rejected: a `fields` option on `/contacts`, whose answer would change shape with it |
| Choices and who can pay         | Two requests                                    | What can be spent changes with every save, the choices rarely, and the edit forms need only the choices. Rejected: one answer, which reads the names again after every save                                                      |
| The bills to pay                | Still read by A bill                            | Paying what the home owes needs them. The form and To pay share one read                                                                                                                                                         |
| A photo in Paid to              | None                                            | User agreed. A drop-down can't show one; a list of our own would need its own keyboard and phone handling, and links that end after 5 minutes                                                                                    |
| What a filter comes to          | In the first page of rows                       | One request. Group 14 kept rows and cards apart so that a filter doesn't work out the bills to pay again; it still doesn't                                                                                                       |
| After a save                    | Stay on the tab                                 | User agreed; it changes group 10's return to All. Rejected: adding the row to the kept list of All, which is read again anyway once it is over a minute old                                                                      |
| Earlier bills with nothing left | Left out by the database                        | Reading them all to drop most gets slower every month. Rejected: a stored "paid" mark, as balances are never stored                                                                                                              |
| How long the choices are kept   | A minute, as every read                         | KISS: our own changes have them read again at once                                                                                                                                                                               |
| Settings → Bill types           | Still reads the contacts in full                | Not on Expenses. It can take the choices later                                                                                                                                                                                   |

**Groups 19 to 21** (30 Dec 2026):

| Decision                      | Choice                        | Why                                                                                                                                                          |
| ----------------------------- | ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Funds and moves               | Two requests                  | They are read side by side, and a filter then reads the moves alone. Rejected: one answer, which works out the cash again at every filter                    |
| The month's totals            | With the moves                | They change with the month, the cash now doesn't. Another month is one request, and one kept answer serves four pages                                        |
| Rows of the moves             | Keep `EntryRowOut`            | A shape of their own would save 1.7 of 11.4 KB and be a second field list to keep                                                                            |
| `payers` in Expenses' summary | Stays                         | The user asked why it is there: it fills Who paid, in 0.2 KB                                                                                                 |
| After a save                  | Stay on the tab               | User agreed, as on Expenses (group 18)                                                                                                                       |
| Names in Move money           | From `GET /entries/spendable` | User agreed. Add expense and Move money share one kept answer. Rejected: an endpoint of names alone, which saves very little                                 |
| Home's in and out             | No `month`                    | KISS: Home only asks for this month                                                                                                                          |
| A save's funds                | Written into the kept answer  | Home and Settings then read nothing after a save. Rejected: having the funds read again                                                                      |
| Money in a new fund           | Counts as the home fund's     | User's choice; replaces 19 Nov 2026's "kept off the monthly bill". Rejected: apart from the bills, where moving cash between funds would make balances wrong |
| When new funds are built      | In this phase                 | User's choice; replaces 24 Dec 2026's "after the MVP". Rejected: a phase of its own after this one is merged                                                 |
| Who makes a fund              | The owner and managers        | User agreed: as new bills and contacts                                                                                                                       |
| The new fund with its entry   | One request, `new_fund`       | As `new_bill`: never a fund without its money. A retry finds the saved entry first                                                                           |
| A closed fund                 | Not opened again              | KISS: a new one takes the name                                                                                                                               |
| Closing while money goes in   | Both lock the fund's row      | One waits for the other, so a closed fund never gets money                                                                                                   |

**Groups 22 and 23** (30 Dec 2026):

| Decision                          | Choice                                          | Why                                                                                                                                                                               |
| --------------------------------- | ----------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Words of a move                   | Both funds on the row, the message and its page | User agreed: naming one fund read as if nothing had moved                                                                                                                         |
| Spending from any fund            | Giving and paying, together                     | User agreed: whoever is given the money has to be able to spend it, so Paid from changes anyway. Rejected: giving only, where the owner gives money away to buy the TV themselves |
| The grocery fund pays bills       | Yes                                             | User's choice: any fund for anything. Cost: a bill can leave the grocery fund low                                                                                                 |
| Money given and its purpose       | A note, not a limit                             | User agreed; the owner or a manager still confirms what is bought. Rejected: a balance per purpose, for every fund and member                                                     |
| Two groups                        | The words first, then the rule                  | The words are small and web only, and can be used at once                                                                                                                         |
| Paid from in the API              | `held` or `given`, with `fund_id`               | One rule for every fund. Rejected: a value per fund, which new funds don't have                                                                                                   |
| Which funds Paid from lists at ৳0 | The grocery fund and the home fund              | Phase 4's choice stays (B59). New funds at ৳0 would only make the list longer                                                                                                     |
| What a closed fund paid for       | Can't change                                    | A closed fund takes no money (B134). Rejected: money back to another fund, which would make both funds' months wrong; opening a fund again                                        |

**Groups 24 and 25** (30 and 31 Dec 2026):

| Decision                 | Choice                                                           | Why                                                                                                                                                                                                       |
| ------------------------ | ---------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Many funds on Funds      | The two starting funds in full, new ones a line each in one card | User agreed. Rejected: a smaller card for every fund, which still fills rows                                                                                                                              |
| The list's fund filter   | A drop-down                                                      | User agreed: tabs run off the screen after a few funds                                                                                                                                                    |
| Several payers           | One entry for each part, joined by `split_id`                    | User agreed. Every total already adds up entries with one payer. Rejected: several payers inside one entry                                                                                                |
| Sources in a part        | One                                                              | User agreed. One rule for every row. Rejected: a fund and a pocket in one row, which needs two amounts                                                                                                    |
| One pocket with one fund | Still one entry                                                  | User agreed: it is how such an expense is saved today, and it keeps one shape for one case                                                                                                                |
| Priced items             | The whole expense's                                              | User agreed. Rejected: a payer for each item, which is more to fill in                                                                                                                                    |
| What a member can name   | Another's pocket only                                            | User agreed; B32's rule. Nobody spends a fund's cash that someone else holds without the owner or a manager                                                                                               |
| A decision               | All parts together                                               | User agreed: one receipt proves one expense                                                                                                                                                               |
| A correction of a part   | Its amount and source only                                       | One date, name and bill for all parts keeps one row in one month. Cost: a confirmed bill in parts with a wrong date can't be fixed until bills paid can be deleted; groceries are deleted and added again |
| A return                 | On one part                                                      | User agreed. It says whose money came back. Cost: something dearer than one part takes two returns                                                                                                        |
| The row under a filter   | "৳50 of ৳150"                                                    | The cards count only the parts that fit, so the row says why it shows more                                                                                                                                |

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
  transaction. Every spend, give, refund, bill payment and correction checks
  its cap under a lock (`SELECT … FOR UPDATE`): the spender's `membership`
  row, and the bill row for a bill payment, the original entry for a return.
- Balances are computed from entries, never stored.
- Every query is scoped to the current home, and roles are checked in the
  router; who confirms an entry is checked in the service.
- Nothing is erased: entries are append-only (a correction is a new
  version), bills are removed with `removed_at`, and every change is in
  `change_log`.
- `api/openapi.json` is exported and the web types regenerated
  (`make api-types`) after any endpoint change.
- Config comes from env vars, with `.env.example` updated and no secrets
  committed (this phase adds none).
- Alembic migrations apply cleanly to a Phase 4 database.
