# Phase 5 — Bills and Payments: Validation

Setup from a clean checkout: `cp .env.example .env`, `docker compose up -d`,
`cd backend && uv sync && uv run alembic upgrade head`,
`cd web && pnpm install --frozen-lockfile`. `alembic upgrade head` must
apply this phase's migrations cleanly to a Phase 4 database that has two
homes, groceries (waiting, confirmed, rejected, deleted, with priced items),
money put in, money given, handovers between holders and between funds, and
fund keepers; every Phase 4 entry is unchanged and its money put in has no
purpose.

## Behaviours

**Gate 1** of [testing-workflow.md](../testing-workflow.md#spec-time-feature-spec).
Money results match the October 2026 spreadsheet to the paisa (B22). Phase 1
to 4 behaviours still hold, except that B31 lets a member record groceries
another member bought (Phase 4 refused it with 403).

### Payments into the home fund and I paid (group 2)

- B1 — A member reports rent, prepaid utilities, postpaid utilities or a
  general payment on I paid: date, amount, method (cash, bKash, Nagad,
  bank), an optional transaction ID, a receipt and who got the money, from
  the home fund's holders. It waits for that holder. [backend] [web]
- B2 — The holder who got it confirms it, or rejects it with a reason. Once
  confirmed it counts in their home fund cash and in the member's **I paid**
  on Home; a waiting or rejected payment counts in neither. [backend] [web]
- B3 — Money paid into the home fund needs a purpose and a method, and
  money put into the grocery fund has no purpose (400). A transaction ID is
  at most 40 characters and only with a method (422). [backend]
- B4 — _(replaced by B54 and B64 in groups 10 and 11)_ I paid is one page for every purpose: rent, prepaid utilities,
  postpaid utilities, general payment, money put into the grocery fund and
  groceries I bought, the last two with Phase 4's rules. It says who
  confirms, or "Saved right away" for the owner and managers. [web]
- B5 — _(replaced by B52 and B63 in groups 10 and 11)_ I paid's **My recent** lists my entries this month, latest first,
  with their status, each opening its entry page. [web]
- B6 — The owner or a manager records a payment for any current member on
  Record a payment. Received by themselves, it is saved confirmed. Received
  by another holder, the member confirms first and then that holder.
  [backend] [web]
- B7 — Record a payment's Recent payments, and the Funds page's Money put
  in, show each payment's purpose and method. [backend] [web]
- B8 — The sender, the owner or a manager edits a payment in while it
  waits; the history shows the old and new values. [backend] [web]
- B9 — Removing a holder (the Manager or fund keeper role, or deactivating)
  is refused while a payment into the home fund waits for their
  confirmation. [backend]

### Bills and Bills to pay (group 3)

- B10 — The owner or a manager adds a bill not paid yet on Expenses → Bills
  (bill, month, amount, optional due date and note). It shows on Bills to
  pay. [backend] [web]
- B11 — The owner or a manager adds a bill paid on the spot: by a member
  from their pocket (credited to them), or by a home fund holder from the
  cash they hold, alone or with their pocket. It has a receipt and records
  Paid to (the bill's contact by default), and it is saved confirmed.
  [backend] [web]
- B12 — _(on the web, replaced by B52, B53 and B60 in group 10)_ Expenses → Bills lists the month's bills: owed bills with what is
  paid, waiting and left and their status (Not paid, Part paid, Paid), and
  bills paid on the spot with their status, plus the month's bills total.
  [backend] [web]
- B13 — _(the totals per class and Already paid go in group 10, B60)_ Bills
  to pay lists the month's bills with something left, each with its class,
  due date, Paid to's name and primary phone and the amount left; earlier
  months' unpaid bills under "From \<month>"; the total per class and in all;
  and what was already paid this month and by whom.
  [backend] [web]
- B14 — While a month has no Landlord rent bill or bill paid, Bills to pay
  shows Landlord rent from the home's rent. The same goes for each bill
  with a default estimate: it shows at its estimate, tagged **Estimated**.
  Once a bill of that kind is entered or paid that month, the line goes.
  [backend] [web]
- B15 — Bills to pay shows the home fund's free-to-spend cash (every
  holder's home fund cash until Phase 7) and, when the bills to pay are
  more, how much the home is short by. [backend] [web]
- B16 — A home fund holder pays a bill with **Mark paid** from the cash
  they hold. It can't be more than they hold nor more than is left of the
  bill, and it names whom it was paid to. The owner's or a manager's
  payment is saved confirmed; a fund keeper's waits for the owner or a
  manager, its cash locked meanwhile. A bill with nothing left shows Paid.
  [backend] [web]
- B17 — **Mark paid** on a worked-out Landlord rent or estimate line first
  asks the actual amount, which becomes the month's bill. [backend] [web]
- B18 — The owner or a manager changes a bill's amount, due date or note,
  never below what is paid or waiting on it. They remove a bill only while
  nothing on it is paid or waiting. Both are kept in its history.
  [backend] [web]
- B19 — A bill's amount is above ৳0 and its month is a month's 1st; a bill
  paid always names its bill and has a receipt; only bills have Paid to.
  Anything else is refused (422, and by the database). Since group 10, what
  it was is required only for household things (B55). [backend]
- B20 — Two payments of one bill sent at once can't together pay more than
  is left of it. [backend]
- B21 — _(the fund rule: replaced by B145 in group 23)_ Bills are paid only from the home fund and the payer's pocket: a
  bill paid from the grocery fund is refused (400). Members read Expenses →
  Bills and Bills to pay without the buttons; a member adding, changing or
  removing a bill is refused (403). [backend] [web]
- B22 — October 2026: Rabbi's ৳3,690 of groceries from his pocket, the
  ৳1,050 internet bill he paid and his ৳6,670 rent payment give his **I
  paid** ৳11,410.00, matching the spreadsheet to the paisa. [backend]

### Money given for a bill and I paid a bill (group 4)

- B23 — A home fund holder gives money to a member to pay a bill (Give
  money → To pay a bill): which bill, who will pay it and how much. It can't
  be more than they hold nor more than free to spend. The member confirms
  it before spending it. [backend] [web]
- B24 — The member reports the bill paid on I paid a bill, from the money
  given, their pocket or both, in one entry with one receipt. The given part
  can't be more than is left of the money given; only the pocket part is
  credited. It waits for the owner or a manager. Once confirmed, the bill's
  amount left drops, and it shows Paid when nothing is left. [backend] [web]
- B25 — A member reports a bill they paid on the spot (bill, what it was,
  amount, Paid to, receipt), from their pocket or money given from the home
  fund. It waits for the owner or a manager and never counts toward the
  cost per meal. [backend] [web]
- B26 — Money given for a bill that is left over is handed back to a home
  fund holder, who confirms it. [backend] [web]
- B27 — Give money's Money with members now, the Funds page and Home's
  Money given to you list money given for a bill with its bill; Home's has
  **Pay ›**. [backend] [web]

### Fix and resend, groceries for another member (group 5)

- B28 — The sender of rejected groceries, a rejected payment in or a
  rejected bill paid fixes it and sends it again with a new receipt. It
  waits again, and its history keeps the rejection with its reason.
  [backend] [web]
- B29 — Sending a rejected entry again with its old receipt is refused
  (400); only its sender can (403). [backend]
- B30 — The reject dialog says the sender can fix it and send it again.
  [web]
- B31 — A member records groceries another current member bought, from the
  buyer's pocket. The owner or a manager confirms them, never the sender.
  [backend] [web]
- B32 — Groceries recorded for another member can't be paid from a fund or
  money given (400). [backend]
- B33 — The buyer sees groceries someone recorded for them on Your entries
  when they are added, and the buyer and the sender see them once
  confirmed or rejected. [backend] [web]

### Return or exchange (group 6)

- B34 — The person who paid, or the owner or a manager, records a return
  or exchange on confirmed groceries or a confirmed bill paid on the spot.
  It has: value returned, optionally what was taken instead with its price
  and its own receipt, a reason and the shop's slip or a photo. It waits
  for the owner or a manager, or is saved confirmed when they record it.
  [backend] [web]
- B35 — A return can't be more than is left of the entry after its earlier
  returns, waiting ones included, even with two sent at once. Taking
  something instead can't be more than the value returned, and needs its
  own receipt. [backend] [web]
- B36 — Once a return is confirmed, the entry counts its amount less the
  money back (returned − taken instead) in the cost per meal or the bills
  total, and shows "Returned ৳450" linked to the return. A waiting or
  rejected return changes nothing. Example (FR-102): ৳800 of wire from
  Rahim's pocket, returned for a ৳350 plug with ৳450 back, counts ৳350 and
  credits Rahim ৳350. [backend] [web]
- B37 — Money back lowers the payer's pocket part first. Any shared part
  that comes back returns to the cash it came from (the fund cash they hold,
  or money given to them), and money given goes back to a holder as a
  hand-back. [backend] [web]
- B38 — Returns aren't offered, and are refused (400), on unconfirmed
  entries, payments of a bill on Bills to pay, money put in, money given,
  handovers and refunds. [backend] [web]

### Corrections (group 7)

- B39 — A member sends a correction of their own confirmed groceries, bill
  paid or payment in: new date, amount, items or description, purpose, a
  reason, and a new receipt when the amount changes. It waits for whoever
  confirms that kind (the holder for a payment in). Until it is confirmed
  the old values count, and Expenses shows "Correction pending · ৳430".
  [backend] [web]
- B40 — Once a correction is confirmed the new values count everywhere and
  the history shows both. A rejected or withdrawn correction leaves the
  entry as it was, and the sender sees the reason. [backend] [web]
- B41 — A member's correction keeps who it is for, the fund, the holder and
  the shared part. A new amount changes the pocket part and can't go below
  the shared part (400). [backend] [web]
- B42 — The owner or a manager changes any confirmed groceries, bill paid
  or payment in directly with a reason (**Edit**), the source and shared
  part included, with the spending cap checked again. It counts at once,
  and the member sees "Rabbi corrected your groceries ৳860 → ৳680" on Your
  entries. [backend] [web]
- B43 — Only one version of an entry ever counts, and only one correction
  of it waits at a time (409, and by the database). [backend]
- B44 — Lowering a confirmed payment in is refused when it would take the
  holder's cash below ৳0. [backend]
- B45 — A member can't correct someone else's entry (403), nor money given,
  a handover, a return or a refund (409). [backend]
- B46 — Expenses lists the current version of a corrected entry. The old
  version's page says "Corrected · see the current one ›", and the history
  lists every version. [backend] [web]

### Refunds (group 8)

- B47 — The owner or a manager records a refund to a member on Record a
  payment (amount, method, receipt) from the home fund cash they hold. It
  can't be more than they hold nor more than free to spend. It waits for
  the member, shown as "Waiting for Hijam", and stays locked in the payer's
  cash. [backend] [web]
- B48 — The member confirms on Home's Needs you that they got the refund,
  and only then does it count. "Not received" with a reason sends it back,
  and nothing counts. The payer can withdraw it while it waits.
  [backend] [web]
- B49 — A refund to yourself or to a member who has left is refused (400);
  a member or fund keeper recording one is refused (403). [backend]

### Expenses in one place (group 10)

Added on 24 Dec 2026. The rules of B1 to B49 still hold; where one names a
page that goes, it holds on the page that replaces it.

- B52 — **Expenses** lists the money that left the home in a month: groceries
  and bills paid, latest first, on the tabs All, Groceries, Bills and
  household, and To pay. It filters by who paid (me included), paid from and
  status. Money put in, given, handed over or refunded is never in it. [web]
- B53 — Expenses shows what was spent this month in all, on groceries, and on
  bills and household: confirmed entries only, less their confirmed returns.
  It also shows what is still to pay, which isn't in what was spent.
  [backend] [web]
- B54 — **+ Add expense** is the one form for groceries, a bill or household
  things, from Expenses and from Home, and shows only the fields of the
  choice made. It says who confirms, or that it is saved right away. [web]
- B55 — Household things, like groceries, are entered as a description and an
  amount, or as priced items whose sum is the amount. The entry page shows the
  items, and an edit or a correction can change them. One that says neither
  is refused (400); any other bill needs no description. [backend] [web]
- B56 — A payment of a bill the home owes can't have priced items, and
  nothing can have both items and an amount (422; 400 when an edit or a
  correction gives them to such a payment). [backend]
- B57 — Anyone pays a bill that isn't in our bills with **+ Another bill** and
  its name. It is shared like household things and shows by its own name
  everywhere. The owner or a manager can also add one as not paid yet.
  [backend] [web]
- B58 — The owner or a manager can save that bill to our bills with its type
  (Prepaid, Postpaid, Other) in the same save: the bill and the payment are
  both saved, or neither is, and sending it twice saves them once.
  [backend] [web]
- B59 — Saving a bill whose name is already in our bills is refused (409), in
  any letter case, and nothing is saved. A member or fund keeper isn't offered
  it, and is refused (403). [backend] [web]
- B60 — **To pay** shows what Bills to pay showed: what is left this month,
  earlier months under "From \<month>", Estimated lines, free to spend and
  Short by. **Mark paid** opens Add expense with that bill and what is left of
  it filled in. On an Estimated line only the owner and managers have it. A
  bill's page opens from its name here, and from its payment's page. [web]
- B61 — Paid from a fund or money given, what that doesn't cover comes from
  the payer's pocket and is credited to them, without another choice. The
  fund's part can be lowered. The form says so, and what the payer has of
  each, money given for bills included. [backend] [web]

### Funds in one place (group 11)

- B62 — **Funds** shows each fund's cash and everyone who has some of it:
  holders, and members given money with what it is for. It shows what went in,
  was spent and was refunded this month. [backend] [web]
- B63 — Funds lists the month's money put in, given, handed over, handed back
  and refunded, with who it went from and to and who it waits for. Waiting
  ones of any month are listed, with Confirm, Not received or Withdraw for
  whoever may. It filters by fund and person. [web]
- B64 — **+ Move money** is the one form to put money in, give money, hand
  over cash or refund a member, from Funds and from Home. Each person sees
  only what they can do: a member puts money in, and hands back money given to
  them when they have some. [web]
- B65 — Put money in asks which of the home's funds first and, for the home
  fund, what it is for. The owner, managers and fund keepers also choose whose
  money it is. [web]
- B66 — A payment into the home fund can say what it is for in the member's
  own words (1–200 characters). It counts as a general payment and shows those
  words wherever its purpose shows. Words with any other purpose, or for the
  grocery fund, are refused (422). [backend] [web]
- B67 — _(which fund gives, and naming nothing: replaced by B143 in group 23)_ A home fund holder gives money for a bill to pay, a bill that isn't
  in our bills, or something else in their own words. Naming nothing is
  refused (400), as is naming anything for grocery money. No bill is added to
  To pay. [backend] [web]
- B68 — When it costs more than was given, the member reports the real price:
  given ৳800 for a plumber who charges ৳1,000, ৳800 comes from the money given
  and ৳200 from their pocket, credited to them. Home's **Pay ›** opens Add
  expense with the name filled in. [backend] [web]
- B69 — The owner or a manager can save the bill to our bills while giving
  money for it, in the same save, with B58's and B59's rules. [backend] [web]
- B70 — Hand over cash moves cash to another holder of the fund, or hands
  back money given; the owner or a manager can also move it into the other
  fund. Phase 4's rules hold. [web]
- B71 — A refund shows in Funds and never in Expenses: it isn't in what was
  spent, in the cost per meal or in the bills. The form says it isn't an
  expense. [backend] [web]
- B72 — I paid, I paid a bill, Bills to pay, Give money, Hand over cash and
  Record a payment are gone; the sidebar has Expenses and Funds, Home's
  buttons open them, and no link leads to an old page. [web]
- B73 — Add expense and Move money each link to the other, for someone who
  opened the wrong one. [web]

### Each page reads only what it shows (group 12)

Added on 27 Dec 2026, from the manual checks.

- B74 — Opening Expenses makes one request for its data: the month's groceries
  and bills paid, what was spent, and the total and number of bills still to
  pay. The bills to pay are read when To pay opens, each time it does; the
  other tabs read nothing. [backend] [web]
- B75 — A month's list sends only the fields its rows show or act on; an
  entry's history, receipt, returns and who decided it come with its page.
  [backend]
- B76 — Funds reads its own list of the money that moved. Money put in, given,
  handed over or refunded, and returns, are never sent to Expenses, nor
  groceries and bills to Funds. A month that isn't offered is refused (400).
  [backend] [web]
- B77 — After a bill is added, paid, confirmed, rejected or withdrawn, the
  Still to pay card and the number on the To pay tab say what is left now,
  whether or not To pay was opened. [web]
- B78 — On Expenses, the amount of a rejected or withdrawn expense is struck
  through: it isn't in what was spent. Waiting and confirmed ones aren't.
  [web]

### The cards follow the filters (group 13)

Added on 27 Dec 2026, from the manual checks.

- B79 — Each expense in the month's list says how much of it counts: its
  amount less its confirmed returns once confirmed, else nothing. Together
  they come to what the month spent. [backend]
- B80 — On Expenses, who paid, paid from and status change Spent this month,
  Groceries, and Bills and household to what the expenses they keep come to,
  with no request. Still to pay never changes; with no filter, and on To pay,
  the cards show the whole month. [web]
- B81 — With Waiting, Rejected or Withdrawn chosen, those cards add up the
  expenses' amounts and say they aren't counted. [web]

### A long month comes in pages (group 14)

Added on 28 Dec 2026, asked for by the user. B83 replaces B79, and B80's "with
no request".

- B82 — A month's expenses come 30 at a time, latest first, with a cursor for
  the next ones. An expense added meanwhile neither repeats a row nor leaves
  one out. A cursor that isn't ours is refused (400). [backend]
- B83 — The type, who paid, paid from and status are looked for in the whole
  month by the server, together with the cursor. [backend] [web]
- B84 — _(the cards of a filter: replaced by B113 in group 18)_ The cards come from their own answer, for the filters chosen; Still to
  pay and who paid something don't depend on them. [backend] [web]
- B85 — _(replaced by B89 and B91 in group 15)_ What each member can spend is read when + Add expense opens, and only
  then. [backend] [web]
- B86 — Show more adds the next 30 under the rows on screen and goes when
  there are none left. If it can't read them, it says so and can be pressed
  again. [web]
- B87 — A tab or a filter shows its first page; the last choice wins. To pay
  reads no expenses. [web]
- B88 — A saved or decided expense shows at its place, or leaves the list,
  without reading the list; the cards are right after it, whatever the filter.
  [web]

### Add expense reads and sends only what it needs (group 15)

Added on 28 Dec 2026, from the manual checks. B89 and B91 replace B85.

- B89 — + Add expense opens with one request: every current member's name and
  what they can spend. Groceries need no other. [backend] [web]
- B90 — _(replaced by B109 in group 18)_ A bill reads our bills, the contacts and the bills to pay when it is
  first chosen; Household things and Something else read our bills only.
  [web]
- B91 — Opened or chosen again within a minute, they are asked for nothing.
  After our own save or decision that moves a fund's cash, what each member can
  spend is read again when the form next opens; after a bill is added or paid,
  the bills to pay are, when A bill is next chosen. [web]
- B92 — Bills to pay that To pay read for this month within a minute aren't
  read again by the form, whether or not the address names the month. [web]
- B93 — Saving groceries, a bill paid or household things makes one request.
  Its answer has the entry, what its month spent and, for a bill paid, what is
  still to pay, and no funds; the cards and To pay's number are right after it.
  So they are after a bill paid is confirmed, rejected or withdrawn, without
  reading the bills to pay. The list is read only when it wasn't on screen
  _(not since group 18: B115, B116)_, and the cards only with a filter on or for another month. [backend] [web]
- B94 — A save refused because someone else paid the bill or spent the money
  meanwhile says so and keeps what was typed, and the form's choices are read
  again. [web]
- B95 — **Something else** records an expense by the name typed: under
  Household, shared equally and shown by that name everywhere. A name is
  required. The owner and managers can save it to our bills in the same save;
  a member isn't offered it. [web]

### Paid to on every expense, and a quicker To pay (group 16)

Added on 28 Dec 2026, from the user's review. B97 replaces B74's read of the
bills to pay at every opening; B98 adds to B86; B96 replaces group 4's "no Give
to a member on Estimated lines".

- B96 — Whoever holds home fund cash can give a member money for an Estimated
  line of this month: Give money opens on the bill's name. When the member pays
  it, the form opens on that bill and the real price counts. An earlier month's
  Estimated line doesn't offer it. [web]
- B97 — To pay opened again within a minute asks for nothing. After our own bill
  added, changed, removed or paid, or a payment decided, it is right without
  waiting. [web]
- B98 — The next 30 expenses load when the end of the list comes near, once for
  each page, and stop when there are none left. If they can't be read, it says
  so and nothing more is asked for until Show more is pressed. [web]
- B99 — Groceries, a bill paid, household things and something else can each
  name whom they were paid to, or no one; it shows on the entry's page and in
  its history, and can be changed in an edit or a correction. A contact who
  left is refused (400), another home's isn't found (404). [backend] [web]
- B100 — No one named is kept: on a bill with a usual contact, and when an edit
  or a correction takes the contact off. A payment that says nothing about it
  gets the usual contact. [backend] [web]
- B101 — The owner or a manager names someone new, with a phone or without, in
  the expense's or the bill's own save: they are in Contacts from then on, as
  Other. A refused save adds no contact, and a retry adds one only once. Anyone
  else is refused (403) and isn't offered it. [backend] [web]
- B102 — A bill not paid yet keeps whom it is owed to: the usual contact unless
  another or no one is chosen. To pay shows them, its payment starts with them,
  and it can be changed on the bill's page. Changing the usual contact later
  leaves it as it is. A payment that starts with someone who left starts with no
  one. [backend] [web]
- B103 — A bill saved to our bills with an expense or a bill not paid yet has
  whom it was paid to as its usual contact. [backend] [web]

### Funds' list comes in pages (group 17)

Added on 28 Dec 2026.

- B104 — A month's money movements come 30 at a time, latest first, by B82's
  rules. [backend]
- B105 — Funds' filters are looked for in the whole month by the server; the
  last choice wins. [backend] [web]
- B106 — Funds loads the next 30 as B98 says, and a saved or decided movement
  shows at its place without reading the list. [web]

### Expenses asks for less, and stays fast (group 18)

Added on 29 Dec 2026, from the manual checks. B109 replaces B90, B113 replaces
B84's cards for the filters chosen, and B115 and B116 replace B93's read of the
list and group 10's return to All.

- B107 — Add expense's choices come in one answer: the current contacts' names
  and kinds, and our bills with whom each is usually paid to, unless they left.
  It has no phone, email, note, document or photo. [backend]
- B108 — A member or fund keeper doesn't get the landlord among the contacts,
  as on Contacts. Another home's contacts and bills are never in it. [backend]
- B109 — + Add expense opens with two requests, the choices and who can pay.
  Groceries, Household things and Something else ask for nothing more; A bill
  asks only for the bills to pay, or nothing if they were read within a minute.
  [web]
- B110 — Paid to shows each contact's kind after the name: "Rahima (Cook)".
  [web]
- B111 — After our own change to a contact, the landlord or one of our bills,
  or a save that adds either, the choices are right when next shown. [web]
- B112 — Editing or correcting an expense, and editing a bill not paid yet, read
  the same choices, and neither the contacts nor our bills in full. [web]
- B113 — A filter makes one request, whose answer has the rows and what the
  filters' expenses come to. Still to pay and Who paid's names stay as they are.
  [backend] [web]
- B114 — With a filter on, a saved or decided expense has what the filter comes
  to read again, in one request; the rows on screen stay. [web]
- B115 — A paid expense saved leaves Expenses on its tab and says so, without
  reading the list. When the tab doesn't list the expense and All does, the
  message links to All. [web]
- B116 — Saved with To pay open, a paid bill leaves the list, or shows what is
  left, after one read of the bills to pay. A save that doesn't change them
  reads nothing. [web]
- B117 — The number of queries doesn't grow with the bills of earlier months,
  the contacts or our bills: for Expenses' cards, To pay, Contacts and Bill
  types. An earlier bill with something left is still listed. [backend]

### Funds asks for less (group 19)

Added on 30 Dec 2026, from the manual check of Funds. B118 and B120 replace
B62's one answer for the cash and the month; B122 replaces group 11's return to
All.

- B118 — The funds' answer has only the cash now: who holds it, who was given
  some and what for, and what waits. It has no month, and no list of the
  month's money put in or spent. [backend] [web]
- B119 — The number of queries doesn't grow with the entries, the members, the
  funds or the money given: for the funds, the moves and a save's answer.
  [backend]
- B120 — What went in, was spent and was refunded in a month comes with that
  month's moves, whatever the filters. Choosing another month makes one
  request. [backend] [web]
- B121 — Home's "Grocery fund in and out" asks for its own rows, and only for a
  member who keeps the grocery fund. Another home's fund is not found (404).
  [backend] [web]
- B122 — Money saved leaves Funds on its tab and says so, without reading
  anything. When the tab doesn't list the row and All does, the message links to
  All. [web]
- B123 — Move money opens with the small list of who can pay, which Add expense
  keeps too, and shows only their names. The bills to pay are asked for only
  when money is given for a bill, or not at all if they were read within a
  minute. [web]

### A refund from any fund (group 20)

Added on 30 Dec 2026. It changes B47, where a refund is the home fund's only;
B48, B49 and B71 still hold.

- B124 — Refund a member asks which fund, and lists the funds I hold cash of
  with how much. [web]
- B125 — A refund can't be more than the cash I hold of that fund (400), however
  much I hold of the others. Another home's fund is not found (404). [backend]
  [web]
- B126 — A refund is locked in my cash of that fund until the member confirms
  it, and lowers that fund only. Its card says what was refunded in the month.
  The cost per meal doesn't change. [backend] [web]

### New funds (group 21)

Added on 30 Dec 2026.

- B127 — The owner or a manager makes a new fund while putting money in or
  handing over cash, in the same save: both are saved, or neither is.
  [backend] [web]
- B128 — Sending the same save again makes no second fund and no second entry.
  [backend]
- B129 — A member or fund keeper making, renaming or closing a fund is refused
  (403) and isn't offered it; they can put money into an open one.
  [backend] [web]
- B130 — Two open funds of a home can't share a name, in any letter case, and
  none is called "Home fund" or "Grocery fund" (409). A name has 1–40
  characters (422). Another home can use the same name. [backend] [web]
- B131 — A new fund works as the others on Funds: its card, tab, holders,
  keepers, handovers, moves between funds and refunds. A keeper who still holds
  its cash can't be removed. [backend] [web]
- B132 — Money put in a new fund counts in what its member paid, as the home
  fund's does. It says how it was paid; a purpose is refused (400).
  [backend] [web]
- B133 — The owner or a manager renames a new fund, and its old entries show the
  new name. The grocery fund and the home fund can't be renamed or closed (400).
  [backend] [web]
- B134 — A new fund closes only at ৳0 with nothing waiting (400). Closed, it is
  offered nowhere and takes no money, a correction or a rejected payment sent
  again included (400); its entries stay, and its name is free. [backend] [web]
- B135 — _(replaced by B143 and B145 in group 23)_ Money can't be given or spent from a new fund yet: giving is refused
  (400), and neither form offers it. [backend] [web]
- B136 — Making, renaming and closing a fund are kept in history: who, when, and
  the old and new name. [backend]
- B137 — _(no Spent on a new fund: replaced by B150 in group 23)_ A fund's card says what was moved in or out between funds in the month,
  when anything was: "Moved in ৳3,000". A new fund's card has no Spent, as
  nothing is spent from it yet. [backend] [web]

### Clearer moves between funds (group 22)

Added on 30 Dec 2026, from the manual check of new funds. Words only: no money
rule and no request changes.

- B138 — A move between two funds shows both in its row, the one it left first:
  "Home fund → new tv". Any other row shows its one fund. [web]
- B139 — Saved at once, a move between funds says "৳1,000 moved from the home
  fund to new tv.", for a new fund too. One that waits says who it waits for, and
  other money says what it did. [web]
- B140 — On a fund's card, a holder with cash that waits has "৳3,000 free to use
  · ৳1,000 waiting for Maruf", whether it is given, refunded or handed over. With
  none waiting, only their role shows. [web]
- B141 — A move's page says the funds it went between, and "Rabbi keeps it" or
  who had it and who has it now. [web]

### Money from any fund (group 23)

Added on 30 Dec 2026. It replaces B135, the fund rule of B21 and B67, and a new
fund's missing Spent in B137. B24, B61 and B68 hold for every fund.

- B142 — Give money asks what it is for, then which fund: every fund I hold cash
  of, with how much. It starts on the grocery fund for groceries and on the home
  fund otherwise, if I hold cash of it, else on the first I do. With none it says
  so. [web]
- B143 — Money is given from any open fund for groceries, a bill or something
  else. More than the giver holds of that fund is refused (400), whatever they
  hold of others; someone who doesn't hold it is refused (403); another home's
  fund is not found (404). Naming nothing means groceries: the form asks for the
  bill or the words first. [backend] [web]
- B144 — Money given pays for any expense, whatever it was given for. What was
  given from each fund is counted apart: the part it pays can't be more than is
  left of that fund's (400). [backend] [web]
- B145 — A holder pays groceries, a bill or household things from any fund they
  hold, new, edited or corrected. More than they hold, or a payer who doesn't
  hold it, is refused (400). A member's own correction can't change the fund.
  [backend] [web]
- B146 — The cost per meal counts groceries whichever fund paid, and never a bill,
  the grocery fund's included. [backend]
- B147 — Paid from lists the pocket, the grocery fund and the home fund, at ৳0
  too but not to be chosen, each new fund the payer has cash of, and the money
  given to them from each fund. One answer has it for every payer, with a row only
  where there is money. [backend] [web]
- B148 — Expenses is filtered by any fund that paid one of the month's expenses,
  or by money given, in the whole month. [backend] [web]
- B149 — Money given to you has a row per fund: what for, how much is left and
  which fund, with Spend › or Pay ›, and Hand back › to that fund's holders. [web]
- B150 — A new fund's card says what was spent in the month. Home's Grocery fund
  in and out names a bill the grocery fund paid, and what money given was for:
  "Given for Cook, groceries". The card says "for shopping" only when what is
  given out is all for groceries. [backend] [web]
- B151 — A fund can't be closed while a member still has money given from it
  (400). What a closed fund paid a part of can't be returned, deleted or corrected
  (400), and its page doesn't offer it. [backend] [web]
- B152 — An entry's history names the fund it was paid from, before and after a
  change. Changes kept before this group read as they did. [backend] [web]
- B153 — To pay offers Mark paid and Give to member to whoever holds any fund. The
  home fund's cash and Short by stay as they are. [backend] [web]

### Many funds on one page (group 24)

Added on 31 Dec 2026, from the manual check of new funds. It replaces a card and a
tab per new fund in B137's page.

- B154 — Funds shows the home fund and the grocery fund as full cards, and every new
  fund as one line of a single Other funds card, A to Z, with what they come to
  together. With no new fund there is no such card. [web]
- B155 — A line says the fund's name, who holds it and its cash. It opens, by mouse or
  keyboard, to the month's money and everyone who has some of it. [web]
- B156 — One drop-down chooses the list's fund: All funds, the home fund, the grocery
  fund, then the new ones. Choosing makes the same one request as a tab did, and a
  save keeps the choice. [web]

### An expense paid by several people (group 25)

Added on 31 Dec 2026. B1 to B153 hold for each part, except where this says the whole
expense.

- B157 — Add expense starts with one payer, as before. **+ Add another part** adds
  rows of person, source and amount, on every choice that is paid; ✕ takes one away,
  and with one left the form is as before. [web]
- B158 — The parts must add up to the total. The form says how much is still to add,
  or is too much, and can't be sent until they do. The API refuses it too (422), as it
  does the same person and source twice. [backend] [web]
- B159 — The parts are saved together or not at all, with one receipt, date, name,
  Paid to and bill. The same save sent again saves nothing more. One person's pocket
  with one fund, and nobody else, is saved as one entry. [backend]
- B160 — A member names their own pocket, fund cash and money given, and another
  member's pocket only (400); a member's bill has a part of their own (403). The owner
  and managers name anyone's. Paid from offers only what may be chosen. [backend]
  [web]
- B161 — No part spends more than its payer holds of the fund or was given of it
  (400), and the refusal names them. Two saves at the same moment never spend the same
  cash, and neither waits forever. [backend]
- B162 — Parts pay one bill together, never more than is left of it (400); with nothing
  left it leaves To pay. [backend]
- B163 — Priced items are the whole expense's and add up to its total. Every part's page
  shows them, and the receipt. That receipt can't be used on another expense.
  [backend] [web]
- B164 — One decision covers every part, from any part's page: confirm, reject,
  withdraw, and delete for groceries, which is refused while any part has a return or a
  correction waiting (409). Needs you has one line for it. An edit since it was seen, of
  any part, refuses the confirmation (409). A correction or a return waiting is decided
  on its own. [backend] [web]
- B165 — A waiting expense is edited, and a rejected one fixed and sent again, as a
  whole: parts changed, added and taken away, from one payer to several and back. A
  part taken away counts nowhere and stays in the history. [backend] [web]
- B166 — Each person named by someone else is told on Home what they are said to have
  paid, when it is added and when it is decided. Whoever added it is told once.
  [backend] [web]
- B167 — Expenses shows one row for the expense, with its total and how many people
  paid; it opens to the parts with no request. A page of 30 counts it once, and no part
  is repeated or left out on the next page. [backend] [web]
- B168 — A filter keeps the expense when any part fits. The cards add up only the parts
  that fit, and the row says "৳50 of ৳150". [backend] [web]
- B169 — A return and a correction are made on one part, by the rules as built. A
  return can't be more than is left of its part. A correction can't change the date,
  name, items, Paid to or bill (400). The expense's total follows, and a part paid by a
  closed fund can't change. [backend] [web]
- B170 — Each part is credited to its payer and leaves its own fund; the cost per meal
  and the month's totals count the whole expense once. [backend]
- B171 — Saving makes one request, and with no filter reads no list; with one on, the
  list is read again once. The number of queries doesn't grow with the parts on a page.
  [backend] [web]

### Across the phase

- B50 — Every endpoint answers another home's bills, entries, funds,
  contacts and members with 404 and never shows them. A cap, a bill
  payment, a return, a correction and a refund never reach across homes.
  [backend]
- B51 — Every new kind, bill change, resend, return, correction and refund
  is kept in history (`change_log`) and shown on its page; nothing is
  erased. [backend] [web]

## Automated checks

| Check                     | Command                                                                                               | Pass criteria                                                                                                                                                          |
| ------------------------- | ----------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Fast tests                | `make test-fast`                                                                                      | All pass; backend under 60 s, web under 90 s                                                                                                                           |
| All tests with end-to-end | `docker compose up -d && make test`                                                                   | All pass, every earlier journey and `web/e2e/bills-and-payments.spec.ts`; none skipped                                                                                 |
| Lint                      | `make lint`                                                                                           | Ruff, pyright, ESLint, ember-template-lint, Stylelint, Glint clean                                                                                                     |
| Format                    | `make format-check`                                                                                   | Ruff format and Prettier report no changes                                                                                                                             |
| No missing migration      | `make backend-migrations-check` (back up the dev database first)                                      | "No new upgrade operations detected"                                                                                                                                   |
| Migrations up and down    | `cd backend && uv run alembic downgrade base && uv run alembic upgrade head` on the test database     | Both succeed                                                                                                                                                           |
| Phase 4 data migrates     | `alembic downgrade 5b1e8d3f6a72` (Phase 4's head), seed the homes above, `alembic upgrade head`       | Succeeds; every Phase 4 entry, item, fund and keeper unchanged; money put in has no purpose                                                                            |
| Value sets match enums    | `test_every_check_matches_its_enum`                                                                   | Passes, with `EntryKind` (`bill`, `return`, `refund`), `EntryStatus.REPLACED`, `PaidFor`, `PaymentMethod`, `ReturnReason`, `ChangeEntity.BILL` and `ChangeEntity.FUND` |
| October 2026 replay       | `backend/tests/ledger/test_service.py` (B22) and `backend/tests/meals/test_service.py` (Phase 4's B5) | Rabbi's I paid is ৳11,410.00; the cost per meal and each member's meal cost still match                                                                                |
| Contract and web types    | `make api-export api-types && git diff --exit-code api/ web/app/data/types/`                          | No diff                                                                                                                                                                |
| Web build                 | `cd web && pnpm build`                                                                                | Succeeds                                                                                                                                                               |
| Security review           | `/security-review` on the branch                                                                      | No open high or medium finding; each fixed or explained in the pull request                                                                                            |
| CI                        | `CI OK` on the pull request                                                                           | Green                                                                                                                                                                  |

## TDD record

Every group's section in `tests.md` (groups 2–8, 10 and 11) is complete: each selected
test is ✅, each unticked test has its reason, and no `xfail` or
`test.todo` mark is left. Every earlier test this phase changes (Phase 4's
403 for a member naming another buyer, the exact fields of `EntryOut`,
`FundOut` and `/home/summary`, and `GET /entries` listing every row) is
named in `tests.md` with what changed and why, and was approved at Gate 2.
Groups 1, 9 and 26 have no behaviours of their own. The web tests of the
pages groups 10 and 11 replace are each listed with where their behaviour is
tested now; none is dropped without that.

Group 12 (B74 to B78) was approved at Gate 2 on 27 Dec 2026, and groups 13 (B79
to B81), 14 (B82 to B88) and 15 (B89 to B95) on 28 Dec 2026; the automated
checks above run again once group 15 is built.

## Manual checks

Run these after group 17, on the new pages. Where a step of groups 2 to 8
names a page that has gone:

| The step says                                   | Use                                    |
| ----------------------------------------------- | -------------------------------------- |
| I paid → rent, utilities, general, grocery fund | Funds → + Move money → Put money in    |
| Record a payment                                | The same, with Whose money is it?      |
| Record a payment → Refund                       | Funds → + Move money → Refund a member |
| Give money                                      | Funds → + Move money → Give money      |
| I paid a bill; Expenses → Bills, Add a bill     | Expenses → + Add expense → A bill      |
| Bills to pay, Mark paid                         | Expenses → To pay                      |

1. **End-to-end walkthrough against the design.** As Rabbi (owner, Room A),
   with Hijam (manager, home fund keeper), Maruf (member) and Shusil
   (member):
   - Group 2: as Maruf, I paid (`WebIPaid.html`) → Rent ৳3,887.50 by bKash
     with a transaction ID to Hijam. As Hijam, confirm it on Needs you; the
     Funds page (`WebGroceryFund.html`) shows Hijam holding it in the home
     fund, "bKash · credited to Maruf"; Maruf's I paid grows. As Rabbi,
     Record a payment (`WebPayments.html`) for Shusil, received by me:
     saved at once.
   - Group 3: as Rabbi, Expenses → Bills: add Cook ৳2,500 not paid yet, due
     31 Oct; add Internet ৳1,050 paid on the spot by me. Bills to pay
     (`WebBillsToPay.html`) shows Cook with the cook's name and phone, an
     Estimated line for a bill with a default estimate, Landlord rent, the
     free-to-spend cash and Short by. As Hijam, Mark paid ৳1,000 of Cook:
     Part paid. Mark paid on the Landlord rent line asks the actual amount.
     Try to lower Cook below ৳1,000: refused. As Maruf, there is no Mark
     paid.
   - Group 4: as Rabbi, Give money → To pay a bill (`WebGiveMoney.html`)
     ৳1,500 to Maruf for the Cook. As Maruf, confirm it on Home, then I
     paid a bill (`WebPayBill.html`) ৳1,600: ৳1,500 given + ৳100 pocket. As
     Rabbi, confirm it: Cook shows Paid. As Maruf, report bulbs ৳300 paid on
     the spot (Household); the cost per meal doesn't change.
   - Group 5: as Hijam, reject Maruf's next payment ("Receipt not clear",
     `WebReject.html`). As Maruf, open it, Fix and send again with a new
     receipt; it waits again and the history shows the rejection. As
     Shusil, add groceries bought by Maruf; Maruf's Your entries shows it.
   - Group 6: as Hijam, on wire ৳800 (৳300 money given + ৳500 pocket), Return
     or exchange (`WebReturn.html`): returned ৳800, took a plug ৳350 with
     its receipt. As Rabbi, confirm: the entry shows "Returned ৳450", counts
     ৳350; Hijam's pocket part is ৳50 and nothing comes back to the fund.
     Try to return more than is left: refused.
   - Group 7: as Maruf, on his confirmed groceries ৳340 (`WebEntryHistory.html`),
     Send correction ৳430 with a new receipt: Expenses shows "Correction
     pending · ৳430" and ৳340 still counts. As Rabbi, confirm it: ৳430
     counts; the old link says "Corrected". As Rabbi, Edit Maruf's ৳860 to
     ৳680: Maruf's Your entries says so.
   - Group 8: as Rabbi, Record a payment → Refund ৳2,000 to Hijam: "Waiting
     for Hijam", locked in my cash. As Hijam, answer Not received; then a
     second refund, confirmed: my cash drops by ৳2,000.
   - Group 10: as Rabbi, Add expense → Household things with two priced items
     (bulbs ৳240, tape ৳60): saved as ৳300, and the cost per meal doesn't
     change. Add expense → A bill → + Another bill "Water" ৳700, saved to our
     bills as Postpaid: it is in the list and under Bill types. Try "water"
     again: refused, and nothing is saved. As Maruf, + Another bill
     "Locksmith" ৳400: no Save it to our bills, and it waits for Rabbi.
   - Group 11: as Rabbi, Move money → Give money → A bill → + Another bill
     "Plumber" ৳800 to Maruf. As Maruf, confirm it, then Pay › and report
     ৳1,000: ৳800 given + ৳200 pocket. As Maruf, Put money in → Home fund →
     Something else "New sofa" ৳500: Funds shows "New sofa". Refund Karim
     ৳500: it is in Funds, and Expenses' Spent this month doesn't change.
   - Group 12: as Rabbi, open Expenses with the browser's Network tab open:
     `entries` is asked for and `to-pay` isn't, yet Still to pay and To pay's
     number show. Open To pay: `to-pay` is asked for. Add a bill not paid yet:
     both numbers change. Open Funds: `entries/moves` lists only money that
     moved. On Expenses, a rejected amount is struck through, and the
     confirmed ones, less returns, add up to Spent this month.
   - Group 13: on Expenses, choose Maruf: the first three cards show only
     Maruf's expenses, and Still to pay doesn't change. Choose Waiting: the
     cards add up what waits and say it isn't counted yet. Clear both: the
     month's own totals are back.
   - Group 14: in a month with more than 30 expenses, Expenses shows 30 and
     Show more; press it until it goes: no row is there twice. Choose a member
     whose expenses are all old: they show at once. In the Network tab, Show
     more asks only for `entries`, and To pay doesn't ask for it at all.
   - Group 15: with the Network tab open, press + Add expense: only `spendable`
     is asked for. Choose A bill: `bill-categories`, `contacts` and `to-pay`.
     Close it and open it again within a minute: nothing. Save household things
     from the All tab: one request, and the cards are right. As Rabbi, add
     Something else "Eid party" ৳500 and save it to our bills: it is in the
     list, and under Bill types.
   - Group 16: as Rabbi, add groceries paid to **+ Someone new** "Karim Store":
     Karim Store is on Contacts. Add a bill "Water", not paid yet, owed to
     Karim Store: To pay says so, and Mark paid starts with them. On a bill with
     a usual contact choose No one named: its page names no one. As Maruf,
     - Someone new isn't there. Open To pay twice within a minute: the Network
       tab shows one `to-pay`. Give Maruf money for an Estimated line; as Maruf,
       Pay › opens on that bill. Scroll down a month with more than 30 expenses:
       the rest load by themselves.
   - Group 17: the same scroll on Funds, then a filter whose rows are all old.
   - Group 18: with the Network tab open, press + Add expense: only `choices` and
     `spendable`, and no phone or photo link in `choices`. Household things asks
     for nothing; A bill for `to-pay`. Paid to reads "Rahima (Cook)". From the
     Groceries tab, save an internet bill: one request, the tab stays, and See it
     in All shows it. From To pay, pay two bills one after the other: each leaves
     the list, and `entries` is never asked for. Choose a member: one request,
     and the cards follow. As Maruf, Paid to doesn't list the landlord.
   - Group 19: with the Network tab open, open Funds: `funds` and `moves`, and no
     `put_in` or `spent` list in `funds`. Choose November: only `moves`. On the
     Grocery fund tab put money in the home fund: one request, the tab stays,
     and See it in All shows it. Open Move money: names only, and `to-pay` when
     giving money for a bill.
   - Group 20: as Rabbi, refund Hijam ৳200 from the grocery fund. Only its cash
     is locked; once Hijam confirms, its card says Refunded ৳200 and the cost
     per meal is as before. Try more than you hold of it.
   - Group 21: as Rabbi, put ৳1,000 in **+ New fund** "New sofa": it has a card
     and a tab. Hand ৳300 of it to the home fund, then make "Eid" from Hand over
     cash. Rename "New sofa"; its old rows follow. Close it with money in it:
     refused. Move the rest out and close it: it is gone, its rows stay under
     All. As Maruf, + New fund isn't there. Make a second "home fund": refused.
   - Group 22: as Rabbi, hand ৳1,000 of the home fund to **+ New fund** "new tv",
     keeping it. The message and the row name both funds, the home fund's card is
     ৳1,000 lower, and the move's page says "Rabbi keeps it". Give Maruf ৳600: your
     line says what is free and what waits for him.
   - Group 23: as Rabbi, give Maruf ৳500 of "new tv" for groceries and ৳300 of the
     grocery fund for a bill. As Maruf, confirm both: Money given to you has two
     rows. Pay a ৳700 bill from the "new tv" money: ৳500 of it, ৳200 from the
     pocket. As Rabbi, buy something from "new tv" yourself, and pay a bill from the
     grocery fund: the cost per meal doesn't move. Filter Expenses by "new tv". Try
     to close it while Maruf has some of it: refused. Then empty and close it: what
     it paid for has no Return or Edit.
   - Group 24: with several new funds, Funds has two full cards and one Other funds
     card. Open a line with the keyboard: its month and holders show. Choose a fund in
     the drop-down: one request, only its rows. Close them all: the card goes.
   - Group 25: as Rabbi, give Maruf ৳50 of the grocery fund. As Maruf, confirm it, then
     Add expense → Groceries "Fish" ৳150: ৳50 my pocket, ৳50 grocery fund money given
     and ৳50 Hijam's pocket, with one receipt. With ৳100 in parts the form says ৳50 is
     still to add. Try Hijam's fund cash: it isn't offered. As Rabbi, Needs you has one
     line; confirm it: Expenses has one row of ৳150 that opens to three parts, the cost
     per meal counts ৳150, and Hijam is told of ৳50. Filter by Hijam: "৳50 of ৳150".
     Return ৳20 on Maruf's pocket part: the others stay. Do the same with a bill to pay
     and with household things. Reject one: Maruf fixes all of it in one form.
   - Ask someone who hasn't used Colivo to add groceries, pay their rent and
     hand over cash without help. Note where they stop.
   - Enter Rabbi's October 2026 groceries, internet bill and rent: Home's I
     paid reads ৳11,410.00.
2. **Responsive:** Expenses (each tab), Add expense (each choice, with items
   and a new bill), Funds, Move money (each choice), Return or exchange, the entry page (correction, returns, replaced) and
   Home's new rows, at **320 px / 768 px / 1280 px**, in light and dark:
   nothing overflows, tables scroll or stack on a phone, money stays
   right-aligned.
3. **Keyboard only:** report a payment with a receipt, add and mark paid a
   bill, give money for a bill, pay it, record a return, send and confirm a
   correction, record and confirm a refund; Escape closes each dialog and
   focus returns to its button.
4. **Polish:** Lighthouse accessibility 100 on Expenses, Add expense, Funds,
   Move money and Return or exchange; a screen reader reads
   each amount with its taka sign, status and tag (Estimated, From
   September, Correction pending); empty states (no bills this month,
   nothing to pay, no payments yet) read well.

## Done means

- Every automated check above passes and every manual check is done.
- `specs/data-model.md` (`bill` and the `entry` and `fund` changes marked _built_ and
  matching the migrations), `specs/tech-stack.md` (**Decided in Phase 5**,
  known limitations), `README.md` if setup changed, `specs/roadmap.md`
  (Phase 5 complete), `colivo-design/requirements.md` (change lines where
  the build differs) and `CHANGELOG.md` are updated.
- `api/openapi.json` is current.
- No secrets, `.env` or database files are committed.
