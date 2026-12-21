# Phase 4 — Groceries and Funds: Requirements

## Context

Phase 4 follows Phase 3c in the [roadmap](../roadmap.md). Phases 1 to 3c
delivered sign-up and log-in, members and roles, a person in several homes,
the home's setup (rooms, rent, home rules, contacts, bills, ID documents and
photos), meals (sessions, the meal grid, confirmation, defaults, Plan days,
change requests), corrected stays and away days. Billable meals are counted,
but the cost per meal still shows "—" because no grocery has been recorded
([tech-stack.md → Known limitations](../tech-stack.md#known-limitations)).

This phase writes the home's **first money**: the first rows of the ledger
agreed in [data-model.md → Money storage](../data-model.md#money-storage-a-ledger-agreed-17-nov-2026).
Groceries are recorded with a receipt and count toward the cost per meal
once confirmed. The grocery fund and the home fund become rows with fund
keepers. Money put into a fund, money given to a shopper, leftover handed
back and cash handed between holders all move **cash per holder** (BR-23),
and nobody can spend more than they hold.

It serves the [mission](../mission.md)'s promise that "who paid what" is
never argued about: every taka is an entry with a receipt, a status and a
name, and the cost per meal is worked out from confirmed groceries, never
typed in. It also prepares Phase 5 (I paid, bills, returns, corrections)
and Phase 6 (the statement and month close), which read the same entries.

Design references:

- `colivo-design/web/WebExpenses.html`: Expenses, the Groceries tab and
  the Add groceries form.
- `colivo-design/web/WebGroceryFund.html`: Expenses → Grocery fund, the
  funds, who holds them, money put in, spent and with shoppers.
- `colivo-design/web/WebGiveMoney.html`: Give money, the For groceries
  half.
- `colivo-design/web/WebHandover.html`: Hand over cash.
- `colivo-design/web/WebSetGroceryFund.html`: Settings → Funds and fund
  keepers.
- `colivo-design/web/WebKeeperHome.html`, `WebManagerHome.html`,
  `WebMemberHome.html`: Home, with the "you hold" cards and Needs you.
- `colivo-design/web/WebReject.html`: the reject dialog.
- `colivo-design/web/WebConfirm.html`: the "Deactivate Maruf?" dialog of a
  holder.
- `colivo-design/web/WebMeals.html`: the Cost per meal card and By member's
  Cost column.

Technical rules: [tech-stack.md](../tech-stack.md); schema:
[data-model.md](../data-model.md).

## Scope

**In scope**

- **Groceries from your own pocket:** any member records groceries they
  bought, with items and a receipt; the owner and managers record them for
  anyone ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Confirming:** the owner or a manager confirms or rejects (with a reason)
  waiting entries on Home's **Needs you** and on Expenses' Waiting rows; the
  sender withdraws their own waiting entry
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **The live cost per meal:** confirmed groceries ÷ billable meals, on Meals
  and in By member's Cost column
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Funds and fund keepers:** every home has a grocery fund and a home fund;
  the owner or a manager chooses each fund's keepers, any number (moved
  from Phase 1; managers since group 12)
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Money put in:** a member puts money into the grocery fund, naming the
  holder who got it; that holder confirms; the member is credited
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Spending from a fund:** a holder records groceries paid from the fund
  cash they hold, never more than they hold
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Give money for groceries:** a grocery fund holder gives cash to a
  shopper; the shopper spends up to what was given and hands the leftover
  back ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Split funding:** one entry, one receipt, paid from one shared source
  plus the buyer's pocket; only the pocket part is credited
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Handovers:** cash passed between holders of a fund, and moved between
  the grocery fund and the home fund by the owner or a manager; the receiver
  confirms ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **The home fund as a source** for groceries
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Removing a holder is blocked** while they hold cash or given money, or
  have money put in or a handover waiting for them (FR-104)
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **The Funds page** and the holders' cards on Home
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).

Added after the manual check of group 2 (16 Dec 2026), before Phase 4 is
merged (groups 7–10):

- **Saving reads nothing twice:** saving or confirming groceries answers the
  month's new total, so Expenses needs no second read.
- **Items with prices:** groceries can be a list of items, each with a name
  and a price; the amount is their sum.
- **The entry page:** a row opens the entry, with its items, receipt and
  history; a waiting entry can be edited; a grocery entry can be deleted
  with a reason (FR-96, FR-103's "while it waits").
- **Home:** a quick Add groceries, and "Your entries" telling a member
  that their entry was rejected or deleted, until the Inbox (Phase 8).

Added after the manual check of groups 7–10 (20 Dec 2026), before Phase 4
is merged (group 11):

- **Fixes:** item lines keep the cursor while typing; a delete goes back to
  Expenses.
- **The entry page:** the whole Expenses row opens it; it shows the
  receipt as a picture and has a back link to Expenses.
- **Told before the Inbox:** Your entries also tells a member when someone
  else recorded groceries or money put in for them.
- **I put in:** Home shows how much I put into the grocery fund this month.

Added after the user's questions on funds (20 Dec 2026), before Phase 4 is
merged (group 12):

- **Keepers:** managers choose fund keepers too; a fund's keepers come
  first wherever its holders are listed.
- **Whose money:** anyone records money put in for any current member; it
  waits for the holder who got it.
- **Funds, by name:** the Expenses tab and the settings page are called
  "Funds", and the Funds tab shows the home fund as a card.

Added after the user's check of the funds and fund keepers (21 Dec 2026),
before Phase 4 is merged (groups 13–15):

- **Who paid what:** the entry page shows how much each source paid; Home's
  **I paid** adds my money put in and my own pocket; Paid from always names
  both funds.
- **Fewer, faster requests:** Expenses reads the funds only where they show;
  a save's answer brings the changed funds; Home opens at once and its cards
  load by themselves.
- **Confirmations:** the shopper confirms money given to them; money put in
  that someone else recorded is confirmed by the member whose money it is,
  then by the holder who got it.

Added after the user's manual check of group 15 (21 Dec 2026), before
Phase 4 is merged (group 16):

- **Who added it:** money put in and groceries say who recorded them.
- **Requests only where needed:** each page of Expenses asks only for what
  it shows, and logging out doesn't ask who is logged in.
- **Back from Give money:** a "‹ Funds" link.

**Out of scope**

- The I paid screen and its other purposes (rent, utilities, general
  payment, deposit), bills, bills to pay and money given for a bill: Phase 5.
- Fixing and resending a rejected entry, corrections of a confirmed entry
  (a member's request and the owner's or a manager's direct correction,
  FR-103), returns, refunds: Phase 5. Deleting money put in, money given or
  a handover: later (each needs a check that nobody's cash goes below ৳0).
- Asked for at the manual check of groups 7–10 (20 Dec 2026) and moved to
  Phase 5, with its corrections and confirmation flows: an **Edit** for a
  confirmed entry (the owner or a manager changes it directly and the
  member is told; a member sends a correction, FR-103), and a member
  recording groceries another member bought (the owner or a manager
  confirms; the buyer is told when it is added, and both when it is
  confirmed or rejected).
- Payment methods (bKash, cash) on money put in: Phase 5's I paid.
- Spending fund cash on anything but groceries (bills, the cook, household
  things): Phase 5's bills and I paid. A handover only moves cash from one
  holder to another, with no purpose (asked 20 Dec 2026).
- Members' credit and due shown as a balance, the statement, month close,
  opening balances and "carried at close": Phase 6.
- Deposits, and the home fund's reserved deposit cash (free to spend):
  Phase 7.
- The Inbox and notifying anyone: Phase 8. Needs you, the Waiting rows and
  Home's "Your entries" are read when a page opens, as in Phase 3.
- Custom funds (the `custom` kind is reserved, never made).
- The mobile app (`MemberBazar`, `Bazar`, `BazarBox`, `GiveBazar`,
  `SetBazarBox`).

## Features

### Groceries from your own pocket

Who: every member, for themselves; the owner and managers, for anyone.

- **Add groceries:** date (from the home's first month to today), amount
  (above ৳0, paisa allowed) and items (1–200 characters), **or** a list of
  1–50 items each with a name and a price (group 8), a receipt
  (screenshot or photo, required, FR-74) and, for the owner and managers,
  **Bought by** (any current member). Paid from **their pocket**: the whole
  amount is the pocket part, credited to the buyer (BR-6).
- **Who confirms (FR-75):** a member's or a fund keeper's entry waits for the
  owner or a manager. The owner's and a manager's entries, for themselves or
  anyone, are saved confirmed ("As the owner your entry is saved right
  away").
- **A retried save never counts twice (NFR-08):** the client sends the
  entry's id; sending it again answers the saved entry.
- A waiting entry can be edited and a grocery entry deleted (group 9);
  a confirmed entry is never edited in this phase (Phase 5's corrections).

### Items with prices (group 8)

Who: whoever records groceries.

- **Two ways to fill the form:** one amount with the items written out (as
  before), or **+ Add item** lines, each a name (1–100 characters) and a
  price (above ৳0, paisa allowed); 1–50 lines, every line priced.
- With lines, the backend sets the entry's amount to the sum of the prices;
  the form shows the running sum while you type (display only: the saved
  amount is the backend's). Paid from, the split and the cap work on that
  sum as on a typed amount.
- Expenses and Needs you name the items ("Rice, Oil, Chicken"); the entry
  page lists each with its price.

### The entry page, editing and deleting (group 9)

Who: everyone opens an entry; editing and deleting as below.

- **Open:** a row on Expenses, or **Details ›** on Needs you, opens
  `/expenses/entries/:id` (`WebEntryHistory.html`): amount, date, bought
  by, paid from, the items (with prices) or the description, the receipt,
  the status (with the reject reason and note) and its **History** (When,
  Who, Change, Reason) from `change_log`. Confirm, Reject and Withdraw are
  here too, for whoever may use them.
- **Edit (FR-103, while it waits):** the sender, the owner or a manager
  edits a **waiting** grocery entry: date, amount or items, receipt, paid
  from and the split. Bought by can't change (delete and enter it again).
  It still waits; the cap is checked again under the buyer's lock, not
  counting the entry itself; the history shows the old and new values. A
  confirmed, rejected, withdrawn or deleted entry can't be edited (Phase 5
  corrects confirmed entries).
- **Delete (FR-96, soft):** with a reason (entered twice, wrong amount,
  wrong date, other) and an optional note up to 200 characters. The sender
  deletes their own **waiting** grocery entry; the owner or a manager
  deletes **any** grocery entry that isn't deleted, waiting or confirmed.
  A deleted entry leaves Expenses' list and every total: the cost per meal,
  and any fund cash it spent goes back to the buyer. Its page and history
  keep it ("Deleted by Rabbi · Entered twice"). Nothing deleted is ever
  confirmed, edited or deleted again. There are no closed months yet
  (Phase 6 stops deleting in a closed month).
- **Withdraw stays as it is:** the sender takes back a waiting entry,
  which stays in the list as Withdrawn; Delete is the way to remove one.

### Home: quick add and "Your entries" (group 10)

Who: everyone.

- **Quick actions → Add groceries** on Home opens the Add groceries form in
  a dialog, the same form as Expenses'. Saved, the dialog closes and Home's
  figures show the entry.
- **Your entries:** my entries that someone else rejected or deleted in the
  last 30 days (`ENTRY_UPDATES_DAYS`), latest first: "Rabbi rejected your
  groceries ৳450 · Amount doesn't match", with the note, each opening its
  entry page. Read when Home opens; no card when there are none. The Inbox
  replaces it in Phase 8.

### Fixes, the entry page and I put in (group 11)

Who: everyone. From the manual check of groups 7–10 (20 Dec 2026).

- **Item lines keep the cursor:** typing a name or price in an item line
  keeps the cursor in that field (it lost it after every character).
- **A row opens its entry:** a click anywhere on an Expenses row opens its
  entry page, except on its own Confirm, Reject and Withdraw, which do only
  their own action. The items are a link to the page (for the keyboard);
  the **Open** column is gone.
- **The receipt as a picture:** the entry page shows the receipt itself, as
  the design does: a photo as a picture, a PDF as a "PDF" tile. Clicking
  it, or **Open receipt**, opens it in a new tab as before.
- **Back to Expenses:** "‹ Expenses" above the entry's title goes to
  Expenses at the entry's month, wherever the page was opened from.
- **After a delete:** a successful delete goes to Expenses at the entry's
  month, where the entry is no longer listed.
- **Recorded for me:** Your entries also lists, for 30 days, groceries
  someone else recorded as bought by me ("Rabbi added groceries for you
  ৳450") and money put in someone else recorded as mine ("Shusil recorded
  ৳1,000 you put in the grocery fund"). If it was later rejected or
  deleted by someone else, the row says that instead, as in group 10.
- **I put in:** Home's stat cards gain **I put in**: what I put into the
  grocery fund this month, confirmed only; while some is waiting, its note
  says how much ("৳200 waiting"). Every role sees it.

### Keepers, whose money and the Funds name (group 12)

Who: as each rule says. From the user's questions on funds (20 Dec 2026).

- **Managers choose keepers:** the owner and every manager add and remove
  each fund's keepers on Settings → Funds (FR-64 and the role table; FR-62's
  "the owner can add … Fund keeper" was the line followed until now).
  Removing a keeper who still holds stays blocked. Members only read it.
- **Keepers first:** a fund's holders are listed with its keepers first,
  then the owner and managers, each A to Z: Who got it on Put money in, Give
  it to on Hand over cash, and Who holds the funds. Nothing is chosen for
  you.
- **Whose money:** Put money in asks **Whose money** of everyone: any
  current member, me first and chosen at the start. The money is credited
  to the member named (BR-6). It waits for the holder who got it, unless I
  am that holder (saved confirmed, as before). The member named sees it on
  Your entries ("Hijam recorded ৳1,000 you put in the grocery fund", group
  11). The sender withdraws it while it waits. A member who left is
  refused.
- **Funds, by name:** Expenses' second tab reads **Funds**; Settings →
  Funds reads **Funds** in the sidebar and its title, and its card
  **Fund keepers**.
- **The home fund on the Funds tab:** a **Home fund** stat card after the
  grocery fund's, and the grocery fund's **In the fund** card reads
  **Grocery fund**: the home fund's total, and who holds it in its note ("Rabbi
  ৳200 · Maruf ৳100", or "No payments yet"), worded as Home's Home fund
  card.
- **Handovers stay between holders:** **Give it to** names the holder who
  takes the cash and holds it from then on; it has no purpose. Cash that
  leaves the home is spending, on its own screen (groceries now, bills in
  Phase 5), so the app's cash keeps matching the cash in hand (G4, BR-23).

### Who paid what (group 13)

Who: everyone. From the user's check of 21 Dec 2026.

- **Each source's amount:** the entry page lists what each source paid:
  "Grocery fund ৳800" and "Rabbi's pocket ৳440" ("My pocket" when I bought
  them). A source that paid nothing isn't listed.
- **I paid:** Home's stat card **I put in** becomes **I paid**: my
  confirmed money put in the grocery fund plus the pocket part of my
  confirmed groceries this month (BR-6), "৳3,000", with the note "Fund
  ৳2,000 · Pocket ৳1,000", and "৳200 waiting" while some waits. Groceries
  paid with fund cash or money given are not in it: that money was counted
  when it was put in. Every role sees their own.
- **Paid from names both funds** (agreed 21 Dec 2026): Add groceries always lists the grocery fund and the home fund.
  One the buyer can spend nothing of can't be chosen and says why: "Home fund
  (৳0 to spend)". The buyer still spends
  only cash they hold (FR-68), and one entry still has one shared source
  plus the pocket (FR-98). Other expenses paid from a fund are Phase 5.

### Fewer, faster requests (group 14)

Who: everyone. From the user's check of 21 Dec 2026, measured the same day:
Home sent a manager's browser 7 requests after `/me` and showed nothing
until all had answered; reading the funds took 34 queries and about 100 ms
with 20 entries.

- **Expenses** opens with the month's entries and the members only. The
  entries' answer says what each member can spend, for Paid from. The funds
  are read when the Funds tab, Give money or Hand over cash first opens.
- **After a save, no second read:** whatever moves fund cash (money put in,
  money given, a handover, groceries paid from a fund, and confirming,
  rejecting, withdrawing, editing or deleting any of them) answers with the
  changed funds as they are now, so the page shows the new cash without
  asking again. The web never works the cash out. One exception: with
  another month on screen than the entry's, the funds on screen are read
  again.
- **Home opens at once:** the page and its headings show right after `/me`;
  each card reads its own numbers and shows a grey placeholder meanwhile.
  A card that can't load says so with **Try again**; the others still work.
- **Home asks for less:** the stat cards read one small summary instead of
  the month's meal grid (and, for the owner and managers, the funds). The
  members are read only when a form that lists them opens. After a save on
  Home only the small summary is read again.
- **Reading the funds or the entries** takes the same number of queries
  however many holders, shoppers and entries there are.

### Money given and others' money, confirmed (group 15)

Who: as each rule says. From the user's check of 21 Dec 2026.

- **The shopper confirms money given:** a give now waits for the shopper.
  Until they confirm it, it stays in the giver's cash, **locked**, and the
  shopper can't spend it or hand it back. On Home's Needs you the shopper
  chooses **Confirm** or **Not received**; Not received releases it to the
  giver. The giver can withdraw it while it waits. Replaces Gate 0's "needs
  no confirmation"; gives recorded before stay confirmed.
- **Another member's money put in is confirmed twice:** when someone
  records money that isn't theirs, the member whose money it is confirms
  first ("Hijam recorded ৳1,000 you put in the grocery fund"), then the
  holder who got it. The holder can't confirm before the member has. Either
  can reject it with a reason, and the sender can withdraw it until the
  holder confirms.
- **Only who is needed is asked:** my own money goes straight to the holder,
  as before. Money the holder records themselves is saved confirmed, as
  before: they have the cash, and the member sees it on Your entries
  (agreed 21 Dec 2026). When the member named is
  also the holder, one confirmation is enough.
- **The second confirmation** is the named holder's alone, not any owner's
  or manager's: only they know whether the cash arrived (FR-104)
  (agreed 21 Dec 2026).
- **Whose turn:** a waiting row says who it waits for: "Waiting for Maruf".
- **Leaving:** a member can't be deactivated while a give or money put in
  waits for them to confirm (FR-104), as a holder can't today.

### Who added it, and requests only where needed (group 16)

Who: everyone. From the user's manual check of 21 Dec 2026, after group 15.

- **Each page of Expenses asks only for what it shows** (changes group 14's
  "entries and members"), also when it is reloaded:

  | Page           | Asks for                                                                |
  | -------------- | ----------------------------------------------------------------------- |
  | Groceries      | the month's entries; the members for the owner and managers (Bought by) |
  | Funds          | the month's funds; the members once Put money in opens                  |
  | Give money     | the funds and the members                                               |
  | Hand over cash | the funds                                                               |
  | An entry       | that entry                                                              |

- **The month picker** offers the same months as before, from the home's
  first month (`GET /me`) to this month, so it needs no entries.
- **Back from Give money:** "‹ Funds" above the title, as on Hand over cash.
  It always goes to Funds, at the month chosen.
- **Who added money put in:** Money put in has an **Added by** column: the
  first name and role of whoever recorded it, "Hijam · Manager", with the
  day and time under it, "21 Dec, 9:02 pm". The role is the one they have
  now; a fund keeper who is a member reads "Member".
- **Who added groceries:** the Groceries table has an **Added by** column
  with the first name. The time is in the entry page's history. The column
  **By** becomes **Bought by**, so the two are not confused.
- **After logging out, no `/me`:** Log out, or a session that ended, opens
  log-in without asking who is logged in; a page opened later asks as before. Opening the
  site logged out still asks once: the log-in cookie can't be read by the
  page.

### Confirming, rejecting and withdrawing

Who: the confirmer named by FR-75 (below); the sender withdraws.

| Entry                                      | Confirmed by                                                                                                          |
| ------------------------------------------ | --------------------------------------------------------------------------------------------------------------------- |
| Groceries by a member or a fund keeper     | The owner or a manager (not the sender)                                                                               |
| Groceries by the owner or a manager        | Nobody: saved confirmed                                                                                               |
| Money put into a fund                      | The holder named as receiving it (FR-75, FR-104); someone else's money: first the member whose money it is (group 15) |
| Money given to a shopper                   | The shopper (group 15; nobody before 21 Dec 2026)                                                                     |
| A handover (cash, leftover, between funds) | The receiving holder (FR-105); to yourself: saved confirmed                                                           |

- **Confirm** makes the entry count.
- **Reject** needs a reason (amount doesn't match, receipt not clear, money
  not received, wrong purpose, other) and an optional note up to 200
  characters (FR-91). A rejected entry never changes any balance; the sender
  sees the reason on the entry. A handover's reject is **Not received**.
- **Withdraw:** the sender takes back their own waiting entry; it leaves
  every total.
- Only `waiting` entries can be confirmed, rejected or withdrawn.
- Where: Home's **Needs you** card lists the entries waiting for me (beside
  meal change and away requests); Expenses and Funds show Waiting rows with
  Confirm and Reject for whoever confirms them.

### The live cost per meal

Who: everyone sees it.

- **Cost per meal** = the month's confirmed grocery entries (their whole
  amount, every source) ÷ the home's billable meals (BR-2, FR-14), in full
  precision, shown to 2 decimals (BR-10); 0 with no billable meals.
- An entry counts in the month of its date.
- **Meal cost** per member = their billable meals × the cost per meal, in
  By member's Cost column.
- October 2026: ৳10,430 ÷ 107 = ৳97.4766…, shown ৳97.48; Rabbi 28 meals
  ৳2,729.35, Hijam 33 ৳3,216.73, Maruf 46 ৳4,483.93.
- Money put in, money given and handovers never count toward the cost per
  meal (FR-14).

### Funds and fund keepers

Who: the owner or a manager chooses keepers (managers since group 12);
everyone sees who holds the funds.

- Every home has one **grocery fund** and one **home fund**, made at sign-up;
  existing homes get both when migrated.
- **Holders:** the owner and every manager hold both funds; a fund keeper
  holds the funds they keep (FR-65, FR-67). A fund can have any number of
  keepers, and a member can keep both.
- **Settings → Funds:** the owner or a manager adds and removes each fund's
  keepers from the home's current members. Removing a keeper ends the link
  (kept, with its dates and history). Removing is blocked while they still
  hold (group 6).

### Money put in

Who: any member puts money in, their own or another member's (group 12);
the named holder confirms.

- **Put money in:** fund (grocery fund in this phase), whose money (group
  12), amount, the holder who got it (that fund's holders), a receipt
  (FR-74), an optional note.
- Until the holder confirms it, it is in nobody's cash (FR-75). Once
  confirmed it is in that holder's cash and the whole amount is credited to
  the member who put it in (BR-6).
- A holder recording money they got from a member (Funds or Home → **+
  Money put in**) names the member; it is saved confirmed.

### Spending from a fund and split funding

Who: a holder, from the cash they hold of that fund.

- **Paid from** on Add groceries offers the buyer's own sources only: their
  pocket; the grocery fund cash they hold; the home fund cash they hold
  (group 6); money given to them (group 5); or one of these **+ their
  pocket** (FR-98).
- **The cap (FR-70, BR-23):** the shared part can never be more than the
  buyer holds of that source, even if the fund as a whole has enough; "Can't
  save: not enough money". From the home fund, free to spend (FR-32) is the
  cash held, since there are no deposits until Phase 7.
- **Split:** the buyer enters the total; the shared part defaults to all
  that is available, up to the total, and can be lowered; the rest is the
  pocket part, credited to the buyer. The cost per meal uses the total. A
  split whose pocket part comes to ৳0 is saved as the shared source alone;
  one with nothing available is all pocket.
- **Spending locks at once:** a waiting entry already lowers the buyer's
  cash; a rejected or withdrawn one gives it back.
- Two spends at the same moment can't both pass the cap.

### Give money for groceries

Who: a grocery fund holder gives; any current member can be the shopper.

- **Give for groceries:** shopper and amount, never more than the giver's
  grocery fund cash ("You can't give more than the cash you hold, even if
  another holder has more").
- It moves from the giver's cash to **money with that shopper** once the
  shopper confirms it (group 15; at once before). The fund's total doesn't
  change.
- **The shopper** records groceries paid from the money given to them, up
  to what is left; anything above it is their pocket part in the same entry
  (FR-69). These entries are confirmed by the owner or a manager.
- **Leftover** is handed back to a grocery fund holder, who confirms it
  (FR-69, FR-105).
- You can't give money to yourself.

### Handovers

Who: a holder hands over; the receiving holder confirms.

- **Hand over cash:** fund, the holder it goes to (that fund's other
  holders), amount (never more than you hold: "Can't send: more than you
  hold"), an optional photo.
- Until the receiver confirms, the amount stays in the giver's cash,
  **locked**; **Not received** releases it. The fund's total never changes
  (FR-105).
- **Between funds:** only the owner or a manager moves cash from one fund
  to the other, to any holder of the other fund, themselves included (saved
  confirmed when it is to themselves). Both totals change by the same
  amount. This is how the home fund gets cash in this phase.

### Removing a holder

Who: the owner (fund keepers, the Manager role) and the owner or a manager
(deactivating).

- Taking a fund keeper or the Manager role away, or deactivating a member,
  is **blocked** while they hold any cash or given money, or money put in or
  a handover is waiting for them (FR-104, FR-80). The message says how much
  and asks them to hand it over first ("He still holds ৳500 of grocery
  money…").
- What they did while holding keeps their name (FR-27).

### The Funds page and Home

Who: everyone sees it.

- **Expenses → Grocery fund** (`WebGroceryFund.html`): each fund's total;
  who holds the funds, each holder's cash, and handovers waiting; the
  grocery fund's money put in, spent and with shoppers this month (Shopper,
  Given, Spent, Left or Settled); **Running low** when the grocery fund's
  cash is under ৳500.
- **Home** (`WebKeeperHome.html`): a holder sees a "Grocery fund · you hold"
  card (with money given out to shoppers), with **Give for groceries**, **I
  spent from the fund** and **+ Money put in**, and a "Home fund · you hold"
  card with **Hand over cash** and any handover waiting; the grocery fund's
  in and out this month. Needs you lists the entries waiting for me.

### History

Entries are append-only (FR-27): every confirm, reject and withdraw is a
`change_log` row (`entity = entry`, with the reason). From group 9 every edit
of a waiting entry (old and new values, items included) and every delete
(with its reason) is one too; the entry page reads them. Every keeper added or
removed is a `change_log` row (`entity = fund_keeper`).

## Screens

Every screen follows its design. The differences below were agreed with the
user at Gate 0 (14 Dec 2026) or are marked _(to approve at Gate 1)_. The
product is called "Colivo", not "Mess Manager". Phase 1 to 3c differences
still apply.

| Screen                       | Design file                                                                         | Differences                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| ---------------------------- | ----------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Expenses → Groceries         | `colivo-design/web/WebExpenses.html`                                                | No **Bills** tab (Phase 5). No "Correction pending" status (Phase 5). Paid from offers only the buyer's own sources; a member's form has no Bought by. Rows waiting for me have Confirm and Reject; my own waiting rows have Withdraw. A row's **Open** opens its receipt (the entry page `WebEntryHistory.html` is not in this phase). A member's form says "The owner or a manager confirms it before it counts." The Grocery fund tab and **Give money** arrive with groups 4 and 5 (agreed 14 Dec 2026, group 2 sketch). Add groceries has a **Date** field, which the design lacks: an entry may be dated from the home's first month to today (found while matching the design, 14 Dec 2026). Group 5: Paid from reads "Grocery money given (৳500)", with its amount like the grocery fund option, and "Grocery money given + my pocket" asks "From the money given (৳)"; the Source filter adds **Grocery money given** (the design shows only "Any source"); rows read "Grocery money given" or "Grocery money given + pocket" (agreed at Gate 2, 15 Dec 2026). Groups 7–10 (16 Dec 2026): a row opens the entry page instead of its receipt; Add groceries gains **+ Add item** lines (name and price, a × to remove) under the single Items field, and the Amount shows their running sum, read-only, once a line is added (the design has one Items field) _(to approve at Gate 1)_; deleted entries are not listed. Group 11 (20 Dec 2026, from the manual check of groups 7–10): a click anywhere on a row opens its entry page, except on the row's Confirm, Reject and Withdraw; the items are the row's link; the **Open** column is gone (the design has Open). Group 13 (21 Dec 2026): Paid from always lists both funds; one the buyer can spend nothing of can't be chosen and reads "Home fund (৳0 to spend)" (the design lists only what can be used) (agreed 21 Dec 2026). Group 16 (21 Dec 2026): an **Added by** column after Bought by, and **By** reads "Bought by" (the design has no Added by and says "By") (agreed 21 Dec 2026).                                                                |
| Expenses → Grocery fund      | `colivo-design/web/WebGroceryFund.html`                                             | No "From September · carried at close" card (Phase 6). No "member deposits … free to spend" line on the home fund (Phase 7). The Money put in table's How shows "credited to Maruf" without a payment method (Phase 5). **Put money in** opens a form here, not the I paid screen (Phase 5). Running low under ৳500 _(to approve at Gate 1)_. Agreed at the group 4 sketch (14 Dec 2026): it is the **Grocery fund** tab of Expenses, under Expenses' header and month picker, so its subtitle "Who holds the home's cash · grocery fund ৳140 · home fund ৳0" sits beside the tabs with **Put money in**; spends and money put in still waiting show a **Waiting** tag; roles read Owner, Manager, Fund keeper. Group 5 (agreed at the group 5 sketch, 15 Dec 2026): **In the fund** is the cash the holders hold; the subtitle's grocery fund total adds the money with shoppers. My own **With shoppers** row has **Hand back ›** (D4). While a hand-back waits, the row reads "৳80 handing back · waiting", which the design doesn't show (D6). Group 12 (20 Dec 2026, the user's choices): the tab reads **Funds** (the design: Grocery fund); a **Home fund** stat card after the grocery fund's, which the design lacks, worded as Home's, and **In the fund** reads **Grocery fund** beside it; Put money in's **Who gave it**, shown only to a holder who got the money, becomes **Whose money** for everyone, me chosen at the start (both words agreed 20 Dec 2026); holders are listed keepers first, as the design's table already shows. Group 15 (21 Dec 2026): a give waiting for its shopper shows locked under its giver, and waiting money put in reads "Waiting for Maruf" ("Waiting for you" when it is my turn), with Confirm, Reject and Withdraw for whoever may; a **Waiting to be confirmed** card lists the gives and handovers still waiting with the same buttons, shown only while there are some; the design shows none of these (agreed 21 Dec 2026). Group 16: Money put in has an **Added by** column, "Hijam · Manager" over "21 Dec, 9:02 pm", which the design lacks (agreed 21 Dec 2026). |
| Give money                   | `colivo-design/web/WebGiveMoney.html`                                               | Only **For groceries · from the grocery fund**; "To pay a bill · from the home fund" waits for Phase 5. Who is shopping leaves out the giver, as a give to yourself is refused (D1). The hint drops "You keep ৳140" (that would be money arithmetic on the web) and starts "Maruf can spend up to ৳500 on groceries." only once a shopper and amount are chosen (D2). The subtitle and footer drop the bill halves: "Hand cash to a member who will shop. They can spend only what you give." and "Only the fund keeper or a manager gives grocery money." (D3). Who is shopping starts at "Choose who is shopping", so nobody is chosen by mistake _(found while matching the design, 15 Dec 2026; to confirm)_. Group 15 (21 Dec 2026): under the button, "Maruf confirms it before they can spend it." (agreed 21 Dec 2026). Group 16: "‹ Funds" above the title and the subtitle under it, as Hand over cash has; the design has none (agreed 21 Dec 2026).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| Hand over cash               | `colivo-design/web/WebHandover.html`                                                | Agreed at the group 6 sketch (16 Dec 2026): the hint drops "After Rabbi confirms: you ৳1,000 → ৳0" (money arithmetic on the web, as D2) and keeps "You hold only ৳140 of the grocery fund, so you can't hand over more."; the owner and managers get a **Where it goes** row (Same fund · To the home fund), which the design lacks, and Give it to then lists the other fund's holders with themselves; to themselves the button reads "Move ৳300 to the home fund". The amount stepper's middle can be typed. No note field (the design has only the photo). It opens at `/expenses/handover?fund=home` from the home fund card.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| Settings → Funds             | `colivo-design/web/WebSetGroceryFund.html`                                          | No "Use a grocery fund · On" switch: both funds always exist, and a home that doesn't use one never puts money in. Agreed at the group 3 sketch (14 Dec 2026): the page keeps the design's words (**Grocery fund** in the sidebar, title and card) at `/settings/funds`, after Bills, with no Sections card (as every settings page since Phase 2); everyone sees it, and managers and members see each fund's keepers as plain chips ("No fund keepers yet." when none) with no Save; the chips offer current members whose role is member, and anyone keeping the fund now; the note leaves out "a home fund keeper can also pay bills" until Phase 5; "· holds ৳140" on a chip and the chip that can't be pressed while its keeper holds cash come with group 6. Group 6: "· holds ৳140" shows the keeper's cash of that fund; a keeper who still holds money of any fund can't be pressed (the note's rule is per person). Group 12 (20 Dec 2026, the user's choices): the sidebar and title read **Funds** and the card **Fund keepers** (the design: Grocery fund for all three; the card heading agreed 21 Dec 2026); managers press the chips and Save as the owner does; members still read plain chips.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| Home (every role)            | `colivo-design/web/WebKeeperHome.html`, `WebManagerHome.html`, `WebMemberHome.html` | Entries to confirm are on **Needs you** (beside meal change and away requests), not the Inbox (Phase 8). No **My balance** card (Phase 6). The "you hold" card and "Grocery fund in and out" show only for members who hold the grocery fund; the owner's and managers' Home designs have none, so their Home doesn't read the funds (found while building group 4, 15 Dec 2026). Needs you names the full name ("Hijam Shusil put ৳1,000 in the grocery fund"), as it does for groceries. The empty home's "Cost per meal" and "Groceries" stat cards keep "—" and ৳0 in group 2; filling them is decided with group 6 (agreed 14 Dec 2026). Group 5 (agreed at the group 5 sketch, 15 Dec 2026): "Money given to you" reads "From the grocery fund" without the giver's name, which the funds list doesn't carry; beside **Spend ›** it has **Hand back ›**, which opens a hand-back dialog that has no design (D4); "৳80 handing back · waiting" shows while a hand-back waits (D6). The keeper's "Grocery fund in and out" lists the month's gives, "Given for groceries · spent ৳1,450                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    | Rabbi | Settled", or "৳50 left" while unsettled (D5). Group 6 (agreed at the group 6 sketch, 16 Dec 2026): the "Home fund · you hold" card shows for members who hold the home fund; its line "Maruf's rent cash, which you confirmed" (rent is Phase 5) becomes "It stays with you, locked, until Rabbi confirms it."; a handover's reject button reads **Not received**, a hand-back's too. The stat cards are filled (B36): Home fund with its total, Cost per meal with the month's meals, Groceries with the month's confirmed groceries. Chosen while building (16 Dec 2026): the Home fund card's note lists who holds it, "Rabbi ৳200 · Maruf ৳100" (the line under WebManagerHome's home fund), and keeps "No payments yet" while nobody holds any; Cost per meal's note is the month's billable meals, "107 meals"; the owner's and managers' Home now reads the funds for this card but still shows no fund cards. Groups 9–10 (16 Dec 2026): Needs you's grocery rows gain **Details ›** (money put in and handovers have no page; chosen while building group 9); a **Quick actions** card with only **Add groceries** (WebManagerHome has six: Log meals, Record payment, Add member, Give money and Bills to pay are left out, being elsewhere or later), shown to every role though only the manager's design has it, opening the form in a dialog; a **Your entries** card with no design (the Inbox, `WebMyInbox.html`, is Phase 8). Agreed at the group 10 sketch (17 Dec 2026): Your entries looks like Needs you, each row "Hijam rejected your groceries ৳450 · Receipt not clear" with the note under it and **Details ›** beside it on grocery rows only; the right column is Needs you, Your entries, then Quick actions; Quick actions keeps the design's two-column grid, so its one tile is half the card's width; the dialog's Bought by is for the owner and managers, whose members are read when it opens. Group 11 (20 Dec 2026): a stat card **I put in** after Groceries, for every role (no design; the member's design has My deposit, Phase 7): my confirmed money put in the grocery fund this month, "৳1,000", with the note "Grocery fund · December", or "Grocery fund · December · ৳200 waiting" while some waits, and ৳0 when none. Your entries gains rows for what someone else recorded for me: "Rabbi added groceries for you ৳450" (with **Details ›**) and "Shusil recorded ৳1,000 you put in the grocery fund". Groups 13–15 (21 Dec 2026): **I put in** becomes **I paid** with "Fund ৳2,000 · Pocket ৳1,000"; cards show a grey placeholder while they load and **Try again** when they can't; Needs you shows to every member with something to confirm: money given ("Hijam gave you ৳500 for groceries") and their money put in by someone else. The design has none of these (agreed 21 Dec 2026). Group 15: money I am asked to confirm shows only on Needs you, not on Your entries too; Needs you leaves out a member's own meal requests (agreed 21 Dec 2026). |
| Reject                       | `colivo-design/web/WebReject.html`                                                  | A dialog opened from Needs you or a Waiting row, not from the Inbox; for groceries, money put in and handovers (a handover's reject is **Not received**). Its line reads "Nothing is counted. Maruf sees your reason on the entry." instead of "He gets your reason and can fix it and send again": fixing and resending is Phase 5, there is no Inbox yet, and it names no pronoun (agreed 14 Dec 2026). Group 15: it names whoever recorded the entry (agreed 21 Dec 2026).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| Deactivate, change role      | `colivo-design/web/WebConfirm.html`                                                 | "Deactivate Maruf?" with what they hold and a disabled "Deactivate after the handover". Agreed at the group 6 sketch (16 Dec 2026): "He still holds ৳500 of grocery money" reads "Maruf still holds ৳500." (every fund together, no pronoun) and "They hand it over first; you can deactivate them once it is confirmed."; "Maruf still owes ৳1,240" waits for Phase 6. Remove manager has no dialog: the refusal shows next to the button.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| Entry page (group 9)         | `colivo-design/web/WebEntryHistory.html`                                            | At `/expenses/entries/:id`, under Expenses' header. No **Return or exchange** (Phase 5). **Edit** shows only while the entry waits, for the sender, the owner or a manager, and opens the Add groceries form filled in; **Delete** shows for whoever may delete it. The entry card lists the items with their prices when it has lines, and the status with the reject or delete reason. Confirm, Reject and Withdraw sit beside Edit for whoever may use them. History rows: Created, Edited (each field "old → new"), Confirmed, Rejected, Withdrawn, Deleted, with the reason _(to approve at Gate 1)_. Agreed at the group 9 sketch (16 Dec 2026): the design's own header ("Grocery entry · October", the items as the title), without Expenses' tabs and month picker; the receipt is a box with **Open receipt** (a new tab, as rows), not the photo inline; Edit has an optional "Why" (the Reason of its history row); the side note reads "Only a waiting entry can be edited. Deleting asks for a reason. Nothing is really erased; it stays in the history." (closed months, corrections and returns are Phases 5–6); the fact line says "paid from my pocket" or "their pocket", no pronoun. Chosen while matching the design (16 Dec 2026): Edit and Delete are the design's plain buttons; the side note uses the Give money note's colours (the design's grey has no token); the edit popup's receipt reads "Current receipt" until another is chosen. Group 11 (20 Dec 2026): the receipt is shown as the design has it, a photo as a picture in the box and a PDF as a "PDF" tile, with **Open receipt** under it; clicking either opens it in a new tab (this replaces the group 9 box with only a button). A **‹ Expenses** link above the eyebrow goes to Expenses at the entry's month (not in the design). A successful delete goes there too. Group 13 (21 Dec 2026): under the amount, one line per source with what it paid, which the design lacks (agreed 21 Dec 2026).                                                                                                                            |
| Delete dialog (group 9)      | none (follows `WebReject.html`)                                                     | "Delete this entry?", the reasons (Entered twice, Wrong amount, Wrong date, Other), an optional note, "It leaves every total. Its history keeps it.", **Delete** and Cancel _(to approve at Gate 1)_.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| Meals (cost card, By member) | `colivo-design/web/WebMeals.html`                                                   | none: Phase 3's "—" and "Shows after the first groceries" give way to the cost per meal and the Cost column.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |

## API

All under `/api/v1/`, in the `StandardResponse` envelope
([tech-stack.md → API response format](../tech-stack.md#api-response-format)).
Every endpoint names its home in `X-Colivo-Home`. `EntryOut` is `id`,
`kind`, `occurred_on`, `amount`, `pocket_part`, `shared_from`, `fund`
(kind), `to_fund`, `member` and `holder` (id and name), `note`,
`receipt_id`, `status`, `created_by` and `decided_by` (names),
`decided_at`, `reject_reason`, `reject_note`, and `can_confirm`,
`can_withdraw` for the viewer. Group 7 adds `month_total` (groceries' month's
confirmed total, only in a groceries save's, confirm's or delete's answer). Groups 8–9 add `lines` (`name`, `price`),
`delete_reason`, `delete_note`, `can_edit` and `can_delete`. `GET /entries`
leaves deleted entries out. Agreed at the group 9 sketch (16 Dec 2026):
`history` (`at`, `by`, `action`, `changes` of `field`, `old`, `new`,
`reason`, `note`) is in every answer about one entry (read, edit, delete,
confirm, reject, withdraw) and null in lists; `spendable` (what the buyer
can spend of `grocery_fund`, `given` and `home_fund`, not counting this
entry) is in the read and edit answers while the viewer may edit it, null
otherwise. Group 11 adds `put_in_by` to `FundOut`: for each member with
money put in this month, `member` (id and name), `confirmed` (the
confirmed total) and `waiting` (the waiting total); the web looks up the
viewer's row and never adds. Group 11 also adds `receipt_url` (a 5-minute
link, as a member's `photo_url`) and `receipt_type` (its content type) to
`EntryOut`, in the answers about one entry (as `history`) and null in
lists, so the entry page shows a photo as a picture and a PDF as a tile
with no second request (agreed at the group 11 sketch, 20 Dec 2026,
instead of a `content_type` on the file link).

| Method    | Path                                                          | Role                                 | Request                                                                                                                                                                                                      | Response                                                                                                                                                                                                                                                                                             |
| --------- | ------------------------------------------------------------- | ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| POST      | `/entries/groceries`                                          | everyone                             | `id` (UUIDv7), `member_id?` (none = me), `occurred_on`, `amount`, `items`, `receipt_id`; `paid_from` (`pocket`; `grocery_fund` group 4; `given` group 5; `home_fund` group 6), `with_pocket`, `shared_part?` | 201 `EntryOut`; the same `id` again 200 with the saved entry. 400 date in the future or before the first month, not enough money, receipt not ready or used; 403 a member naming another; 404 another home's member or receipt; 409 the `id` used for something else; 422 amount, items (group 2)    |
| GET       | `/entries`                                                    | everyone                             | `month` (its 1st); the page filters by member, source and status itself                                                                                                                                      | 200 `list[EntryOut]`: the month's entries, latest first, with `total` (the month's confirmed groceries, whatever the filters). 400 a month the page doesn't offer (group 2; other kinds from groups 4–6)                                                                                             |
| GET       | `/entries/waiting`                                            | everyone                             | —                                                                                                                                                                                                            | 200 `list[EntryOut]`: the entries waiting for me to confirm, oldest first (group 2)                                                                                                                                                                                                                  |
| POST      | `/entries/{entry_id}/confirm`                                 | the confirmer (FR-75)                | —                                                                                                                                                                                                            | 200 `EntryOut`. 403 not the confirmer; 404; 409 not waiting (group 2)                                                                                                                                                                                                                                |
| POST      | `/entries/{entry_id}/reject`                                  | the confirmer                        | `reason`, `note?`                                                                                                                                                                                            | 200 `EntryOut`. 403; 404; 409 not waiting; 422 no reason, note over 200 (group 2)                                                                                                                                                                                                                    |
| POST      | `/entries/{entry_id}/withdraw`                                | the sender                           | —                                                                                                                                                                                                            | 200 `EntryOut`. 403 not the sender; 404; 409 not waiting (group 2)                                                                                                                                                                                                                                   |
| GET       | `/funds`                                                      | everyone                             | `month`                                                                                                                                                                                                      | 200 `list[FundOut]`: `id`, `kind`, `keepers` (id, name), `total`, `holders` (id, name, role, `cash`, `locked`, handover waiting), `with_shoppers` (shopper, given, spent, left), `put_in`, `spent`, `put_in_by` (group 3: kind and keepers; group 4: cash; group 5: shoppers; group 11: `put_in_by`) |
| PUT       | `/funds/{fund_id}/keepers`                                    | owner, manager (group 12)            | `membership_ids`                                                                                                                                                                                             | 200 `FundOut`. 400 not a current member of the home, removing one who still holds (group 6); 403; 404; 422 (group 3)                                                                                                                                                                                 |
| POST      | `/entries/fund-in`                                            | everyone                             | `id`, `fund_id`, `member_id?` (who put it in; none = me), `holder_id` (none = me, when I am the holder), `occurred_on`, `amount`, `note?`, `receipt_id`                                                      | 201 `EntryOut` (waiting for the holder, or confirmed when I am the holder). 400 not a holder of the fund, date, receipt, the member named has left (group 12); 404; 409; 422 (group 4; group 12: anyone names any member, no 403)                                                                    |
| POST      | `/entries/give`                                               | grocery fund holders                 | `id`, `fund_id` (grocery), `member_id` (shopper), `occurred_on`, `amount`, `note?`                                                                                                                           | 201 `EntryOut`, confirmed. 400 more than I hold, to myself, not a current member; 403 not a holder; 404; 409; 422 (group 5)                                                                                                                                                                          |
| POST      | `/entries/handover`                                           | holders; shoppers for a hand-back    | `id`, `fund_id`, `to_fund_id?` (owner, manager), `holder_id`, `from` (`held`, `given`), `occurred_on`, `amount`, `note?`, `receipt_id?`                                                                      | 201 `EntryOut`, waiting for the receiver (confirmed when it is to myself between funds). 400 more than I hold, to myself in one fund, the receiver not a holder; 403 `to_fund_id` by a member or keeper; 404; 409; 422 (group 5: hand-back; group 6: cash and between funds)                         |
| PUT       | `/members/{member_id}/role` _(changed)_                       | owner                                | `role`                                                                                                                                                                                                       | 400 when taking the Manager role from someone who still holds (group 6)                                                                                                                                                                                                                              |
| POST      | `/members/{member_id}/deactivate` _(changed)_                 | owner, manager                       | as before                                                                                                                                                                                                    | 400 while they still hold, with the amount (group 6)                                                                                                                                                                                                                                                 |
| GET       | `/meals` _(changed)_                                          | everyone                             | `month`                                                                                                                                                                                                      | 200: gains `groceries` (the month's confirmed groceries); `cost_per_meal` (rounded to the paisa), each member's `cost` and `cost_total` are filled once the month has a confirmed grocery, none before (group 2)                                                                                     |
| POST      | `/entries/groceries` _(changed)_                              | everyone                             | either `amount` and `items`, or `lines` (1–50 of `name`, `price`), never both                                                                                                                                | as above; the answer's `month_total` is the month's confirmed groceries after the save. 422 both or neither, a line without a price (groups 7, 8)                                                                                                                                                    |
| POST      | `/entries/{entry_id}/confirm` _(changed)_                     | the confirmer                        | —                                                                                                                                                                                                            | as above, with `month_total` for groceries (group 7)                                                                                                                                                                                                                                                 |
| GET       | `/entries/{entry_id}`                                         | everyone                             | —                                                                                                                                                                                                            | 200 `EntryOut` with `history` (`at`, `by`, `action`, `changes` of old and new values, `reason`), deleted entries too. 404 (group 9)                                                                                                                                                                  |
| PUT       | `/entries/{entry_id}`                                         | the sender, owner, manager           | as `POST /entries/groceries` without `id` and `member_id`, and an optional `reason` (up to 200 characters)                                                                                                   | 200 `EntryOut`, still waiting. 400 as the POST; 403 a member editing another's; 404; 409 not waiting or not groceries; 422 (group 9)                                                                                                                                                                 |
| POST      | `/entries/{entry_id}/delete`                                  | the sender (waiting); owner, manager | `reason`, `note?`                                                                                                                                                                                            | 200 `EntryOut`, deleted, with `month_total`. 403 a member deleting another's or a decided entry; 404; 409 already deleted or not groceries; 422 no reason, note over 200 (group 9)                                                                                                                   |
| GET       | `/entries/updates`                                            | everyone                             | —                                                                                                                                                                                                            | 200 `list[EntryOut]`: my entries someone else rejected or deleted in the last 30 days, latest first (group 10); group 11 adds groceries and money put in someone else recorded for me in those 30 days                                                                                               |
| POST      | `/attachments` _(changed)_                                    | everyone                             | `purpose = receipt`                                                                                                                                                                                          | 201 as before; PDF, JPEG, PNG or WebP up to 10 MB (group 2)                                                                                                                                                                                                                                          |
| GET       | `/home/summary`                                               | everyone                             | —                                                                                                                                                                                                            | 200: `home_fund` (`total`, and each holder's name and `cash`); `cost_per_meal`, `billable_meals`, `groceries` as `GET /meals`; `i_paid` (`total`, `fund`, `pocket`, `waiting`), this month (group 13)                                                                                                |
| GET       | `/entries` _(changed)_                                        | everyone                             | `month`                                                                                                                                                                                                      | as before, with `spendable_by`: for each member who has some now, `member_id`, `grocery_fund`, `given`, `home_fund` (group 14)                                                                                                                                                                       |
| GET       | `/funds` _(changed)_                                          | everyone                             | `month`                                                                                                                                                                                                      | as before, without `put_in_by`, which nothing reads once Home uses the summary (group 13)                                                                                                                                                                                                            |
| POST, PUT | every save, decision, edit and delete of an entry _(changed)_ | as before                            | as before                                                                                                                                                                                                    | `SavedEntryOut`: `EntryOut` with `funds` (the changed funds, as `GET /funds` for the entry's month; null when no fund cash is named) and `spendable_by` (group 14)                                                                                                                                   |
| POST      | `/entries/give` _(changed)_                                   | grocery fund holders                 | as before                                                                                                                                                                                                    | 201, **waiting** for the shopper (group 15)                                                                                                                                                                                                                                                          |
| POST      | `/entries/fund-in` _(changed)_                                | everyone                             | as before                                                                                                                                                                                                    | 201; someone else's money waits for that member first, unless I am the holder (group 15)                                                                                                                                                                                                             |
| POST      | `/entries/{entry_id}/confirm`, `/reject` _(changed)_          | whose turn it is                     | as before                                                                                                                                                                                                    | 200; the member's confirmation of their money put in leaves it `waiting` for the holder. 403 anyone else, the holder before the member included; 409 not waiting (group 15)                                                                                                                          |

`FundOut` gains `waiting` in group 15: the gives and handovers of its cash
still waiting, oldest first, whatever their month.
`EntryOut` gains `created_by_role` (owner, manager or member, as it is now)
and `created_at` in group 16, beside `created_by`.
`EntryOut` gains `waiting_for` (id and name) in group 15: whose turn it is
to confirm money put in, money given or a handover; null for groceries, which
any owner or manager confirms, and once decided.

The role change and deactivate endpoints are Phase 1's
(`accounts/router.py`); only the new 400 is added.

## Data model changes

Agreed with the user at Gate 0 on 14 Dec 2026. The full schema and the ER
diagram are in [data-model.md](../data-model.md); the decision is under
[Groceries and funds](../data-model.md#groceries-and-funds-agreed-14-dec-2026).

- **New table `entry`:** the ledger's one header table (kind, date, amount,
  pocket part, where the shared part came from, fund, to fund, member,
  holder, note, receipt, status, who created and decided it, reject reason
  and note). Its `id` is sent by the client.
- **New tables `fund` and `fund_keeper`:** two funds per home; keepers as
  links with `started_on` and `ended_on`.
- **`attachment.purpose`** gains `receipt`; **`change_log.entity`** gains
  `entry` and `fund_keeper`.
- **Grocery items are `entry.note`** (1a): no `entry_grocery` detail table
  while it would hold one column. Rejected: a detail table now.
- **The receipt is `entry.receipt_id`** (2a): one file per entry. Rejected:
  an `entry_attachment` link table (no entry has several files yet).
- **The cap is checked under a lock on the spender's `membership` row**
  (3a), then their cash summed from entries. Rejected: a cached
  `holder_cash` row (a second copy that can drift).
- **No month column** (4a): `occurred_on` decides the month until Phase 6
  adds `month`. Rejected: `month_start` now (nothing reads it).
- **New table `entry_item`** (group 8, agreed 16 Dec 2026): an entry's
  priced items (`entry_id`, `position`, `name`, `price`). With items the
  entry's `amount` is their sum and `note` is empty. Replaces 1a for
  groceries entered as lines; the single-amount form keeps `entry.note`.
  Rejected: a JSON column (the database can't check a price).
- **Deleting** (group 9, agreed 16 Dec 2026): `entry.status` gains
  `deleted`; `entry` gains `delete_reason` and `delete_note`; who deleted
  it and when are `decided_by` and `decided_at` (the confirmer, if any,
  stays in `change_log`). Rejected: a hard delete (FR-96, and "who paid
  what" would lose its proof) and a cancelling entry (a status leaves
  every total just as well while only confirmed entries count).
- **Editing a waiting entry** updates its row in place and replaces its
  `entry_item` rows, the old values in `change_log`. Confirmed entries are
  still never updated.
- **`entry.member_confirmed_at`** (group 15, agreed 21 Dec 2026): when the
  member confirmed money put in that someone else recorded for them.
  Rejected: a new status `waiting_member` (every query on waiting entries
  would change).
- **Money given waits** (group 15, agreed 21 Dec 2026): no schema change; a
  give is saved `waiting`, and its shopper confirms it.
- **Migrations:** group 2 `<rev>_groceries.py`; group 3 `<rev>_funds.py`
  (with two fund rows for every existing home); group 4
  `<rev>_fund_cash.py`; group 5 `<rev>_given_money.py`; group 6
  `<rev>_handovers.py`; group 8 `<rev>_entry_items.py`; group 9
  `<rev>_entry_delete.py`; group 15 `<rev>_member_confirms.py`. Phase 3c data
  is untouched.

## Decisions

| Decision                                   | Choice                                                                                                                                                                                                                | Why                                                                                                                                                                                                                                  |
| ------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Scope                                      | Groceries and the cost per meal; the grocery fund and keepers; give money, split and handover; the home fund as a source                                                                                              | User's choice (14 Dec 2026): all four                                                                                                                                                                                                |
| Groups                                     | Groundwork → own-pocket groceries and the cost per meal → funds and keepers → money put in and spending from the fund → give money and leftover → handovers, between funds, the home fund, removing a holder → verify | User's choice: the thinnest money path first                                                                                                                                                                                         |
| Merge bar                                  | Phase 3c's checks, CI green and a `/security-review` of the branch                                                                                                                                                    | User's choice: the first money code                                                                                                                                                                                                  |
| Items, receipt, cap, month                 | `entry.note`, `entry.receipt_id`, a lock on the spender's row, the month from `occurred_on`                                                                                                                           | Gate 0 (1a–4a)                                                                                                                                                                                                                       |
| Given money                                | Needs no confirmation. **Replaced 21 Dec 2026** by the Money given row below                                                                                                                                          | Gate 0: handed over face to face; the design shows it at once                                                                                                                                                                        |
| A fund keeper's groceries                  | Confirmed by the owner or a manager, from their fund cash too                                                                                                                                                         | Gate 0, FR-75                                                                                                                                                                                                                        |
| Waiting entries                            | Withdrawn by the sender, never edited; no delete or correction                                                                                                                                                        | Gate 0: editing comes with Phase 5's corrections, delete with Phase 8. **Replaced 16 Dec 2026** by the rows below                                                                                                                    |
| Editing (16 Dec 2026)                      | A waiting grocery entry, by the sender, the owner or a manager; confirmed entries wait for Phase 5's corrections                                                                                                      | FR-103 lets the sender edit while it waits; a confirmed edit needs linked corrections, built once in Phase 5 for members and the owner alike                                                                                         |
| Deleting (16 Dec 2026)                     | Soft: status `deleted` with a reason; groceries only; the sender while waiting, the owner or a manager any                                                                                                            | FR-96; other kinds could leave someone's cash below ৳0. Withdraw stays (it stays listed); Delete removes it from the list                                                                                                            |
| Item lines (16 Dec 2026)                   | `entry_item`, every line priced, the amount their sum from the backend; the form shows a running sum                                                                                                                  | User's choice after the group 2 manual check; the running sum is display only, an agreed exception to "the web never adds money"                                                                                                     |
| No second read (16 Dec 2026)               | Saving and confirming groceries answer the month's total in `EntryOut.month_total` (none elsewhere; the envelope has no meta)                                                                                         | The web never adds money, so the answer brings the total instead of a second `GET /entries`                                                                                                                                          |
| Told before the Inbox                      | Home's "Your entries": my entries rejected or deleted by someone else in 30 days, worked out from entries; group 11 adds groceries and money put in someone else recorded for me                                      | No `notification` table until Phase 8 (data-model.md → Inbox: worked out from entries)                                                                                                                                               |
| Feedback of 20 Dec 2026                    | Group 11 before Verify: the fixes, the entry page's receipt and back link, Your entries for what others recorded for me, and **I put in**                                                                             | User's choice: small, no table change; Phase 4 is not merged yet                                                                                                                                                                     |
| Editing confirmed entries (20 Dec 2026)    | Phase 5: the owner's or a manager's direct change (the member told) and a member's correction request, built together                                                                                                 | FR-103; a member's request needs the new values kept while the old ones count, which Phase 5's corrections and returns share                                                                                                         |
| Groceries for another member (20 Dec 2026) | Phase 5: a member records groceries another member bought; the owner or a manager confirms; the buyer and the sender are told                                                                                         | Changes FR-75 ("groceries they bought"); it belongs with Phase 5's confirmation rules                                                                                                                                                |
| I put in (20 Dec 2026)                     | **Replaced 21 Dec 2026** by I paid below. My confirmed money put in the grocery fund this month, with the waiting amount in its note; every role; from `FundOut.put_in_by`, which Home already reads                  | User's choice; the backend sums, the web only looks up its own row, and Home needs no new request                                                                                                                                    |
| Funds questions (20 Dec 2026)              | Group 12 before Verify: managers choose keepers, keepers listed first, Whose money for everyone, the Funds name, the Home fund card                                                                                   | User's choices; no table change; Phase 4 is not merged yet                                                                                                                                                                           |
| Keepers first (20 Dec 2026)                | Listed first, nobody chosen for you; the owner and managers still hold both funds                                                                                                                                     | Hiding the owner and managers would break FR-104; choosing for you picks the wrong person when forgotten (as Who is shopping)                                                                                                        |
| Whose money (20 Dec 2026)                  | Every member names any current member; the holder who got it confirms                                                                                                                                                 | One roommate often brings cash for two; the receiver's confirmation and Your entries catch a wrong name                                                                                                                              |
| Handovers (20 Dec 2026)                    | Only between holders, with no purpose; cash leaving the home is spending on its own screen                                                                                                                            | G4, BR-23: the app's cash matches the cash in hand, and groceries never skip the cost per meal                                                                                                                                       |
| Back from an entry (20 Dec 2026)           | A "‹ Expenses" link to the entry's month, not the browser's back                                                                                                                                                      | User's choice: the same place every time, also after a reload or from a shared link                                                                                                                                                  |
| Who holds                                  | The owner and managers both funds; keepers their own                                                                                                                                                                  | Gate 0, FR-65, FR-67                                                                                                                                                                                                                 |
| The home fund's cash                       | Arrives only by moving cash from the grocery fund; free to spend = cash held                                                                                                                                          | Gate 0: no payments in until Phase 5, no deposits until Phase 7                                                                                                                                                                      |
| Dates                                      | From the home's first month to today                                                                                                                                                                                  | Gate 0: groceries are recorded after they are bought                                                                                                                                                                                 |
| Use a grocery fund switch                  | Left out; both funds always exist                                                                                                                                                                                     | Gate 0                                                                                                                                                                                                                               |
| Confirming before the Inbox                | Home's Needs you and the Waiting rows                                                                                                                                                                                 | Gate 0: as meal and away requests                                                                                                                                                                                                    |
| Put money in                               | A form on the Funds page                                                                                                                                                                                              | Gate 0: the I paid screen is Phase 5                                                                                                                                                                                                 |
| Whose cash a grocery spends                | The buyer's own: their pocket, the cash they hold, money given to them                                                                                                                                                | FR-68: only from the cash they hold; one person, one cap                                                                                                                                                                             |
| Items                                      | Required for groceries (1–200 characters)                                                                                                                                                                             | The confirmer checks the receipt against them                                                                                                                                                                                        |
| Who sees entries                           | Every member sees every entry of the home, with its receipt and reason                                                                                                                                                | The mission's openness; the design's Expenses list has no per-role filter                                                                                                                                                            |
| Who chooses keepers                        | The owner or a manager (group 12; the owner only before 20 Dec 2026)                                                                                                                                                  | User's choice (20 Dec 2026): FR-64 and the role table give it to managers; FR-62 said the owner only and is corrected at Verify                                                                                                      |
| Moving between funds to yourself           | Allowed, saved confirmed                                                                                                                                                                                              | The owner often holds both funds; nobody else has to confirm their own cash                                                                                                                                                          |
| A give to yourself                         | Refused (CHECK `holder_id <> member_id` for `give` too)                                                                                                                                                               | Cash with yourself as a shopper is still your cash                                                                                                                                                                                   |
| Running low                                | The grocery fund's cash under ৳500 (`GROCERY_FUND_LOW`)                                                                                                                                                               | The design shows the tag with no rule; one constant, easy to change                                                                                                                                                                  |
| Module                                     | `backend/app/modules/ledger/` (funds, keepers, entries, cash); the cost per meal stays in `meals/service.py`, reading the month's groceries from `ledger`                                                             | One module for every money entry, read again by Phase 5 to 8; replaces the planned `groceries` and `payments` modules in [tech-stack.md](../tech-stack.md#project-conventions) (updated in group 7); meals keeps its own calculation |
| Cost per meal before groceries             | None until the month has a confirmed grocery; 0 with groceries and no billable meals                                                                                                                                  | Meals keeps "—" and "Shows after the first groceries" for a month with none (group 2 sketch, 14 Dec 2026)                                                                                                                            |
| Cost per meal in the API                   | Rounded half up to the paisa; every calculation uses full precision in the backend                                                                                                                                    | The web only formats money; it never rounds or adds it                                                                                                                                                                               |
| Expenses filters                           | On the web, from one read of the month; `total` ignores them                                                                                                                                                          | One request per month (WarpDrive cache rule); the total is the number the cost per meal uses                                                                                                                                         |
| Retried saves                              | The client sends the id; the same id again answers the saved entry, another body with it is 409                                                                                                                       | NFR-08, [Primary keys](../data-model.md#primary-keys-uuidv7-agreed-19-nov-2026)                                                                                                                                                      |
| Funds check (21 Dec 2026)                  | Groups 13–15 before Verify: who paid what, fewer requests, confirmations                                                                                                                                              | User approved the order; Phase 4 is not merged yet, and groups 14–15 change answers and money rules that Phase 5 builds on                                                                                                           |
| I paid (21 Dec 2026)                       | One card replaces I put in: money put in plus my pocket                                                                                                                                                               | BR-6's credits; one total answers "how much did I pay"                                                                                                                                                                               |
| Which fund pays (21 Dec 2026)              | Still only cash the buyer holds, one shared source per entry                                                                                                                                                          | FR-68, FR-98: spending cash in someone else's hand would break "the app matches the cash in hand" (G4)                                                                                                                               |
| Funds in a save's answer (21 Dec 2026)     | `SavedEntryOut` carries the changed funds                                                                                                                                                                             | The entry alone doesn't say the new cash, and the web never adds money; as `month_total` in group 7. Rejected: dropping the read (old numbers stay on screen)                                                                        |
| Home's requests (21 Dec 2026)              | Cards load by themselves, plus one small summary                                                                                                                                                                      | The wait for all of them was the freeze, not their number. Rejected: one big Home answer (one slow part holds up everything, and any save makes all of it stale); one Needs you answer waits for Phase 8's Inbox                     |
| Confirming what was seen (22 Dec 2026)     | Confirm sends the `updated_at` of the entry on screen; an entry edited since is 409 and shown again. Reject and Withdraw don't send it                                                                                | From the security review: a member could change ৳500 to ৳5,000 while the manager's screen still said ৳500. Rejected: sending only the amount (a changed receipt, date or source would pass)                                          |
| Money given (21 Dec 2026)                  | The shopper confirms it                                                                                                                                                                                               | User's choice; replaces Gate 0's "needs no confirmation". Cost: a shopper must confirm in the app before spending it there                                                                                                           |
| Another member's money (21 Dec 2026)       | That member confirms first, then the holder                                                                                                                                                                           | User's choice: nobody's name is on money they don't know of                                                                                                                                                                          |
| Manual check of group 15 (21 Dec 2026)     | Group 16 before Verify: who added an entry, requests only where needed, a back link                                                                                                                                   | User's choice: small, no table change; Phase 4 is not merged yet                                                                                                                                                                     |
| Added by (21 Dec 2026)                     | Role and time on money put in; the name alone on groceries                                                                                                                                                            | User's choice: the Groceries table already has six columns, and the entry page's history has the time                                                                                                                                |
| The role shown (21 Dec 2026)               | The role they have now                                                                                                                                                                                                | An entry doesn't store the role it was recorded with; storing it would need a column nothing else reads                                                                                                                              |
| The month picker (21 Dec 2026)             | Worked out from the home's first month in `/me`                                                                                                                                                                       | Funds needs no entries for it. Rejected: the months in `GET /funds` too, which changes its shape for a list the web already has the start of                                                                                         |
| After logging out (21 Dec 2026)            | The session remembers nobody is logged in                                                                                                                                                                             | Asking could only answer 401                                                                                                                                                                                                         |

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
  transaction. Every spend, give and handover checks the cap under a lock on
  the spender's `membership` row (`SELECT … FOR UPDATE`).
- Balances are computed from entries, never stored.
- Every query is scoped to the current home, and roles are checked in the
  router; who confirms an entry is checked in the service (it depends on the
  entry).
- Nothing is erased: entries are append-only, keepers are ended, and every
  decision is in `change_log`.
- `api/openapi.json` is exported and the web types regenerated
  (`make api-types`) after any endpoint change.
- Config comes from env vars, with `.env.example` updated and no secrets
  committed (this phase adds none).
- Alembic migrations apply cleanly to a Phase 3c database.
