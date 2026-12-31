# Changelog

All notable changes to Colivo, grouped by date (newest first).

## 2026-12-31

- In the specs, Phase 5 gained groups 24 and 25, for many funds on one page and an expense paid by several people.
- On Funds, the home's own funds shared one card, a line each that opens, and a drop-down chose the list's fund in place of tabs.
- An expense could be paid by several people, or from several places, in 2 to 10 parts that add up to its total, with one receipt and one confirmation.
- Expenses showed such an expense as one row that opens to its parts, and a filter that keeps only some of it reads "৳50 of ৳150".
- A return or a correction of an expense in parts was made on one part, and each person named was told on Home what they are said to have paid.
- Fixed a member being able to edit a bill in parts so that all of it was another member's money (found by the phase's security review).
- Long names wrapped in the tables of Expenses, Funds and Home's in and out, and long changes in an entry's history, so the other columns stay in view.
- Recorded Phase 5 as built: the data model checked against its migrations, its decisions and known limitations in the tech stack, and Phase 4's data checked to migrate unchanged.
- Completed Phase 5 — Bills, payments and confirmation.

## 2026-12-30

- In the specs, Phase 5 gained groups 19 to 23 from the manual checks: Funds asks for less, a refund from any fund, new funds, clearer moves between funds, and money from any fund.
- Funds read only the cash now, and took each month's totals from the list of money moved, so another month is one request.
- Move money asked only for the names of who can pay, and for the bills to pay only when the money is for a bill.
- Saving a money move kept Funds on its tab and read nothing again, with a See it in All link when the tab leaves the move out.
- In the API, a home's cash was read in one query, about halving the queries behind Funds and every save.
- A refund could come from any fund its payer holds cash of, and each fund's card said what it refunded.
- The owner and managers made their own funds, such as "New sofa", while putting money in or handing cash over, and could rename them, or close them once empty.
- A move between funds named both of them, and who keeps or gets the cash; a holder's line said how much is free to use.
- Money could be given and spent from any fund, for groceries, a bill or anything else, and Expenses could be filtered by the fund that paid.
- What a closed fund paid for could no longer be changed, and its page says why.
- Home's in and out said what grocery fund money was given for.

## 2026-12-29

- To pay was kept for a minute, so opening it again asks for nothing.
- Expenses and Funds loaded more rows by themselves near the end of the list, with Show more kept for the keyboard and for trying again.
- Every expense, groceries included, could say whom it was paid to, or no one.
- The owner and managers could add someone new to Contacts while saving an expense.
- A bill not paid yet kept whom it is owed to, and a bill saved to our bills kept whom it was paid to as its usual contact.
- Funds' list came in pages, and its fund and person filters looked through the whole month.
- A person chosen in a filter stayed named in a month without them.
- An end-to-end journey of the meals passes on any date.
- In the specs, Phase 5 gained group 18, Expenses asks for less and stays fast.
- In the API, bills and contacts were read in the same few queries however many there are.
- Add expense and the edit forms opened with small answers holding only the names they offer; members don't get the landlord among them.
- Saving an expense kept Expenses on its tab, so several bills can be paid one after another.
- Paid to said who each contact is, such as "Rahima (Cook)".
- A filter on Expenses made one request, which also says what its rows come to.

## 2026-12-28

- In the specs, Phase 5 gained groups 13 to 17: cards that follow the filters, long months in pages, a lighter Add expense, Paid to on every expense, and Funds' list in pages.
- Expenses' cards followed the filters, and a return updated what the month on screen spent.
- A long month came in pages of 30, with its tabs and filters looking through the whole month and its cards added up by the server.
- Add expense gained Something else, recorded by its own name.
- Add expense asked only for what each choice needs, and kept who can pay and the bills to pay for a minute.
- Saving or deciding a bill paid made one request.
- A refused expense kept what was typed and renewed its choices.
- Money could be given for an Estimated bill from To pay.

## 2026-12-27

- On Funds, one Move money form put money in, gave it, handed it over and refunded a member.
- Money given for something in the giver's own words could be paid with Pay on Home.
- All money moved to two pages, Expenses and Funds, linked to each other's form; I paid, Bills to pay, Give money, Hand over cash and Record a payment were removed.
- Funds showed the money given to me.
- Fund keepers got its own icon in the menu.
- Fixed a dialog opened from a table row cutting its text off.
- Fixed a rejected payment being sent again after its bill was removed.
- In the specs, Phase 5 gained group 12, each page reads only what it shows.
- Expenses and Funds each read only their own money, their rows only what they show, and the bills to pay only when To pay opens.
- Rejected and withdrawn amounts were struck through on Expenses, as they never count.

## 2026-12-26

- Funds showed each fund's cash, who has it, and the money that moved.
- Money could be put in any fund from one form, with a general payment described in one's own words.
- Money could be given for groceries, a bill or something else in one's own words, and the owner or a manager could save a new bill with it.
- Cash was handed over, and money given handed back, from the same form, and members were refunded from Funds.

## 2026-12-25

- Expenses became one page for groceries and bills paid, with what the month spent and what is still to pay.
- One Add expense form recorded groceries, a bill or household things, with priced items for household things too.
- What a fund doesn't cover could be paid from the pocket in the same entry.
- A bill that isn't in our bills could be paid by its own name, and the owner or a manager could save it to our bills in the same save.
- To pay became a tab of Expenses.
- A bill's note showed on its row and its page.
- Pay and Spend on Home opened Add expense with Paid from already at that money.

## 2026-12-24

- Money back beyond the payer's pocket part went back to the fund cash that paid it, and the return page says so.
- Members sent a correction of their own confirmed entry, which counts only once confirmed; the owner's or a manager's counts at once.
- An entry's history listed every version, and only the latest confirmed one counts.
- Fixed an edited bill's date going unchecked, and bills staying out of date after a decision.
- The owner or a manager refunded a member from the home fund cash they hold; it counts once the member confirms it.
- Added the bills and payments end-to-end journey.
- Rejected and withdrawn payments got a tag in Recent payments.
- Members no longer see the landlord's phone on bills (found by the phase's security review).
- In the specs, Phase 5 gained groups 10 and 11, Expenses and Funds with one form each.

## 2026-12-23

- A home fund holder gave a member money to pay a bill; the member confirms it, pays from it, their pocket or both, and hands back what is left.
- A member reported a bill paid on the spot, with what it was and whom it was paid to, for the owner or a manager to confirm.
- A rejected entry could be fixed and sent again with a new receipt, or withdrawn, by its sender only.
- Members recorded groceries another member bought from their own pocket; both are told on Home what became of them.
- Something bought could be returned or exchanged, with its receipt, never for more than is left of the entry.
- A confirmed return lowered the cost per meal or the bills' total, and gave money back to the payer's pocket part first.

## 2026-12-22

- The Groceries table says who bought and who added each entry.
- Confirming an entry names the version on screen: groceries edited since, even one item's name, are not confirmed, and the page shows them as they are now and says why (found by the phase's security review).
- An end-to-end journey no longer leaves "Go to my home" before Home has opened, which failed when several ran at once.
- Recorded Phase 4 as built: the ledger tables marked built and checked against their migrations, the decisions and known limitations of Phase 4 in the tech stack (an uploaded file can be replaced for 10 minutes among them), and change notes on FR-15, FR-62, FR-63, FR-69 and FR-75; Phase 3c data was checked to migrate unchanged.
- Completed Phase 4 — Groceries and the grocery fund.
- In the specs, added Phase 5 — Bills, payments and confirmation.
- Members reported rent and other payments into the home fund, with a purpose, a method and a transaction ID, to the holder who got the money and confirms it.
- On the web, I paid became one page for every purpose, with my entries this month under it.
- The owner or a manager recorded a payment for any member.
- A waiting payment could be edited by its sender, the owner or a manager; one changed by someone else asks its member to confirm it again.
- The owner or a manager added, edited and removed the bills the home owes, each with its payments and history on its own page.
- Bills could be paid on the spot from a member's pocket or a holder's home fund cash, or marked paid later, never for more than is left, even by two people at once.
- Bills to pay listed what is left, earlier months' bills, the cash free to spend and how much the home is short by.
- Landlord rent and bills with a default estimate showed as Estimated until the real bill was entered; marking one paid asks the actual amount.
- Home's I paid counted the pocket part of bills too, and matched October 2026's sheet to the paisa.

## 2026-12-21

- The card on Settings → Funds reads "Fund keepers".
- In the specs, Phase 4 gained groups 13 to 15 from the check of the funds: who paid what, fewer requests, and confirming money given or put in.
- An entry's page lists what each source paid, for example ৳800 from money given and ৳440 from the pocket.
- Home shows "I paid", my money put in and my groceries' pocket parts this month, in place of "I put in", from one small summary that follows every confirm.
- Paid from always lists both funds, with what there is to spend.
- The API reads the funds and a month's entries in the same few queries however many there are.
- A save answers with the funds it changed and what each member can spend, so the page shows them with nothing read again, and Expenses reads the funds only where they show.
- Home opens at once and its cards load by themselves, each with a placeholder and Try again.
- Money given to a shopper waits until they confirm it; until then it stays locked in the giver's cash.
- Money put in that someone else recorded is confirmed by the member whose money it is, then by the holder who received it, and waiting money says whose turn it is.
- A member can't be deactivated while money waits for them to confirm it.
- In the specs, Phase 4 gained group 16, from the manual check of group 15.
- Money put in says who added it, their role, and the day and time.
- Each Expenses page asks only for what it shows, Give money has a "‹ Funds" link, and logging out no longer asks who is logged in.

## 2026-12-20

- In the specs, Phase 4 gained group 11, from the manual check of groups 7 to 10, and group 12, from the questions about the funds.
- Typing in Add groceries' item lines keeps the cursor in its field.
- A click anywhere on an Expenses row opens its entry.
- An entry's page shows the receipt photo itself and has a "‹ Expenses" link back to the entry's month; deleting goes back there too.
- Home's Your entries also tells a member when someone else recorded groceries or money put in for them.
- Home shows "I put in", my money put in the grocery fund this month.
- Managers choose fund keepers too, not only the owner.
- A fund's keepers are listed first among the people who hold it.
- Put money in asks whose money it is, and any member can record another current member's.
- The Expenses tab and the settings page are called "Funds", and the tab shows the home fund beside the grocery fund.

## 2026-12-17

- Home's Quick actions add groceries in a dialog, for every role.
- Home's Your entries tells a member which of their entries someone else rejected or deleted in the last 30 days, and why.
- The groceries and funds end-to-end journey also adds groceries from Home, then edits, rejects and deletes them.

## 2026-12-16

- A holder hands cash to another holder of the fund; it is locked until the receiver confirms it, and "Not received" gives it back.
- The owner or a manager moves cash between the grocery fund and the home fund.
- Removing a fund keeper or manager, or deactivating a member, is refused while they still hold money or have some waiting for them.
- A holder pays for groceries from the home fund cash they hold.
- The funds show each holder's locked cash and who it goes to.
- Home's cards show the home fund, the cost per meal and the month's groceries.
- Saving a fund's keepers now keeps them; before, the answer showed them but they were lost.
- Home no longer goes blank or crashes after choosing a home.
- An end-to-end journey: money goes into the grocery fund, out to a shopper and back, and a keeper is removed once they hold nothing; the journeys now run one at a time.
- In the specs, Phase 4 gained groups 7 to 10, from the manual check of group 2.
- Saving or confirming groceries answers with the month's total, so Expenses reads nothing again.
- Groceries can be added as priced items, 1 to 50; the amount is their sum, shown while typing.
- The Funds page and Home name the items of groceries paid from a fund.
- An entry opens on its own page, with its history.
- The sender, the owner or a manager edits groceries that still wait; the history keeps the old and new values.
- Groceries are deleted with a reason: they leave every total but stay in the history. The sender can delete them while they wait, the owner or a manager at any time.
- The backend's fast tests run on four workers, in about 30 seconds instead of 71.

## 2026-12-15

- Expenses has a Grocery fund tab with the fund's cash, who holds it, and the month's money in and out; a holder's Home shows the cash they hold.
- A grocery fund holder gives a member money for groceries, up to the cash they hold.
- A shopper pays for groceries from the money given to them, with anything above it from their pocket in the same entry.
- A shopper hands the leftover back, and the holder confirms it.
- The grocery fund shows the money with shoppers: given, spent and left.
- A member who holds the grocery fund can choose who gave the money again; the list was empty on Expenses and Home.

## 2026-12-14

- In the specs, planned Phase 4 — Groceries and the grocery fund, with its data model agreed: one `entry` table for every money movement, funds with keepers, and each holder's cash summed from entries, never stored.
- A member records groceries they bought from their own pocket, with a receipt; they count once the owner or a manager confirms them.
- The owner and managers record groceries for any current member, saved confirmed.
- Waiting groceries are listed on Home's Needs you, to confirm or to reject with a reason and a note; nobody confirms their own.
- The sender can withdraw their waiting groceries.
- Meals shows the cost per meal, from the month's confirmed groceries, and each member's cost.
- The new Expenses page lists a month's groceries, latest first, with filters and the confirmed total, to everyone.
- Every entry has a receipt (PDF or photo, up to 10 MB) that everyone in the home can open; a receipt is used on one entry only.
- Groceries are refused, with the reason shown, for an amount of ৳0 or less, or a date after today or before the home's first month.
- A save sent twice, for example after a lost connection, is saved once.
- Every decision on an entry is kept in history, and another home's entries can't be seen or decided.
- Every home has a grocery fund and a home fund.
- The owner chooses each fund's keepers in Home settings → Grocery fund; removed keepers stay in the history.
- Waiting groceries dated in another month show there when that month is opened.
- A member puts money in the grocery fund and names who received it; it counts once that holder confirms it, or at once when the holder records it.
- A holder pays for groceries from the grocery fund cash they hold, alone or together with their pocket, and never more than they hold, even with two saves at once.

## 2026-12-13

- In the specs, Phase 3c gained group 6, asked for after the manual check: Home shows coming away days and a member's plans.
- Home's away line now lists everyone's away days from today to the end of the month ("Away: Maruf, 20–22 Nov; Hijam, 26–27 Nov"), in place of "Away today", and follows every away days answer with nothing read again.
- On Home, I'm away… reads "I'm away · until 22 Nov" while the member is away, and Plan days… reads "Plan days · until 25 Nov" when they have planned days; today's meals and the plan, undo and away answers carry it, so Home reads nothing more.
- Recorded Phase 3c as built: `absence` marked built and checked against its migrations, the decisions and known limitations of Phase 3c in the tech stack, and change notes on FR-08 and FR-09; Phase 3b data was checked to migrate unchanged.
- Completed Phase 3c — Away days.

## 2026-12-12

- On a member's page, the owner and managers add, change and cancel their away days on an Away days card; away days in another month have that month's grid read again.
- A member's away days that start before today became a request, shown as waiting until the owner or a manager approves or declines it on Needs you or Change requests.
- Answering an away request that was already answered or cancelled, or that now overlaps other away days, is refused, and the page says why.
- Away days can set guest meals per session for every away day; left empty, saved guest meals stay.
- Members shows an "Away until 15 Dec" tag on the row of anyone away today, to everyone.
- The meal grid shades a member's away days, read "away" by screen readers.
- An end-to-end journey: a member is away, everyone sees it, the owner adds a past day, and cancelling brings the meals back.

## 2026-12-11

- An end-to-end journey: the owner undoes a mistaken leaving, and the member then sees the owner's phone on Members.
- The Stays card reads Living here, Lived here and Moved out, each stay to its last day here; Undo leaving sits on the Moved out line, and Change dates asks for the last day here.
- Change dates and Undo leaving ask for the member's own and guest meals on each day they add before today, replacing the defaults written on 10 Dec; empty counts as 0, and today and later count usual meals.
- A stay change answers with the member, so the page shows the new join date and status with no second read of the members.
- A stay change that overlaps another says to use Undo leaving if they never left.
- Deactivating a member from a past day removes their meals and declines their pending requests from that day on.
- A refused save no longer empties the page it came from: the Stays card after a refused change, and Rooms, which crashed after a refused room save.
- In the roadmap, Phase 3c — Away days is added, for a member who still lives in the home but is out for some days.
- Completed Phase 3b — Member details: phones, emails and stays.
- In the specs, planned Phase 3c — Away days, with its data model agreed: one `absence` table, meals written as Not eating entries, and past days as pending requests.
- A member adds away days from today to a day, with an optional note, and sees them in I'm away on Home.
- Away days make every session that is on Not eating (own 0, ✗), keep guest meals, and list today's closed or confirmed sessions they left as they were.
- A default meal never counts on an approved away day: not in the live count, not at confirmation, and not in a session turned on later.
- Home says who is away today and until when, from the answer, with nothing read again.
- A member changes or cancels their away days from today on; days that stop being away go back to the usual meals.
- On an away day a member's own meal change, ✓ and ✗ are refused, Plan days skips the day as "away", and Home says so instead of showing the steppers.
- A member who is away can still ask to change any of today's meals, open ones too, for example to bring a guest.
- Away days are refused, with the reason shown, when longer than 92 days, before today, outside the member's stay or overlapping other away days; notes are up to 200 characters.
- Every away days change is kept in history, and a member can't see or change another member's away days.
- In the API, the owner and managers add, change and cancel anyone's away days, past days included, and days they take out go back to the usual meals.

## 2026-12-10

- Plan and undo answers carry the grid's changed cells and totals, so the grid updates with nothing read again.
- The owner and managers see every member's planned days in Plan days, under each name, and can edit or clear them.
- The API compresses answers over about 1 KB (gzip); a month's grid drops from about 41 KB to under 2 KB.
- A member asks to change an earlier day, or today's closed or confirmed meal, from its grid cell; the cell then reads "Asked".
- On the web, Meals uses the whole width beside the sidebar, and its side cards go under the grid when the grid doesn't fit beside them.
- Open change requests are read fresh on every visit, and the owner and managers see them on Home as Needs you, with Approve and Decline.
- On the web, pressing a "—" cell says the member didn't live there that day.
- A member can ask to change a meal again after an approval, not only after a decline.
- In the roadmap, meal change requests will notify the owner, managers and the member with the Inbox (Phase 8), and Phase 3b covers members' phones and emails and correcting a stay.
- Recorded Phase 3 as built: the meal tables marked built and checked against the migrations, the decisions and known limitations of Phase 3 in the tech stack, and change notes on FR-08, FR-09, FR-106 and FR-108; every automated and manual check passed.
- Completed Phase 3 — Meals and cost per meal.
- In the specs, Phase 3b — Member details: phones, emails and stays is planned, with its data model agreed (stays corrected in place, no new table).
- Every member sees the current members' phones and emails: a Phone column on Members, and Phone and Email on a member's page; past members stay hidden.
- On a member's page, the owner and managers see a Stays card, latest first; members see none, and asking for stays is refused.
- The owner or a manager changes a stay's start or the day it ended, kept in history; dates before the start, after today or overlapping another stay are refused, and a manager can't change a manager's or the owner's stays.
- Days a stay change adds get the member's default meals on confirmed sessions; days it removes lose their meals, and pending change requests there are declined.
- The first stay's start is the join date: the Edit form's Joined on follows the same rule.
- Moving the day a member left moves their room stay and bill shares with it.
- After a stay change, today's meals and the meal grids are read again when next shown.
- Undo leaving joins an ended stay with the next one; on the last stay it reopens it, and the member is active again with their room stay and shares; it is refused when the room is full now or an active member has their name.
- After Deactivate or Reactivate on a member's page, the Stays card reads the stays again.

## 2026-12-09

- Plan and undo answer only what changed today, and one undo covers many meals, skipping locked ones; on Home, "Eating today" and "Not eating today" are toggles that send only changes.
- Plan days lists my planned days as runs of the same answer, to edit or clear.
- The owner or a manager confirms today's meals and changes today's member meals and home guests from Home; a confirm says which defaults it wrote.
- A day's home guests in several sessions save in one request.
- Months, saves and plans go only up to the end of this month.
- A member changes only today's own meals directly, until the session closes; their grid opens today's cells only.
- Plan days moved to Meals, for me, everyone or chosen members (owner and managers); plans skip confirmed sessions, and the Confirm… popup is gone.
- A later day counts only what was planned; defaults count on today and earlier days only.

## 2026-12-08

- Every meal session starts with a home default of 1 per member.
- A member says "I'm eating" (with their default count) or "I'm not eating" for a session or all of today, and can undo it back to the default; the grid shows ✓ and ✗.
- On Home, a member adds guest meals with their own meals.
- Plan days sets eating or not eating over a range of days, from Home.

## 2026-12-07

- The owner or a manager manages meal sessions: each has a closing time and counts as any weight above 0 up to 10; members read each session as a line.
- A member logs up to 10 own meals in a session, in half steps.
- A member's meals lock when the session closes or is confirmed; a range of dates or a month can be confirmed, and a confirmation can be undone before the session closes.
- After the lock a member asks to change a meal; the owner or a manager approves or declines it on Meals.
- A member ticks "I'm eating" until the meal locks; Today's meals shows it.
- Default meals: the home's for everyone and each member's own, set on Home rules and My profile, counted where nothing is set and written as meals when a session is confirmed; a member can turn the home's default off.
- A home adds, renames, reorders and removes its own meal sessions; a removed session keeps its past meals.
- In the specs, split the testing rules into core rules and linked details.

## 2026-12-06

- Recorded Phase 2 as built: the data model's tables marked built and checked against the database, the decisions and known limitations of Phase 2 in the tech stack, MinIO in the README, and change notes on FR-57 (address as text for now) and FR-60 (no back image for a passport).
- Ran the Phase 2 checks and security review: every automated check passed, Phase 1c data migrates, and there were no findings; texts with no limit when adding a member or changing a phone are recorded as a known limitation, to be limited with the SMS provider in Phase 9.
- Moved starting balances to Phase 6 in the roadmap.
- On the web, My profile shows your details as text like a member's page: Edit changes only your name in place, "Change phone or email" opens the code form in a popup, and your photo opens full size to change or remove it.
- Completed Phase 2 — Home setup.
- Recorded the Phase 2 manual checks as done.
- In the specs, added Phase 3 — Meals and cost per meal.
- Every home gets breakfast (off), lunch and dinner (on), with their weights from the home's first month.
- A member sets their own and guest meals for today on Home in half steps, only on days they live in the home and in sessions that are on; Home shows today's meals with Cook for; every meal change is kept in history.
- Meals shows the month's grid with day and month totals, a month choice, "—" on days a member didn't live there, and a popup to change a cell; the owner and managers change any member's meals.
- The owner or a manager sets home guests (counted in Cook for, never billed) and confirms sessions; confirmed sessions lock for members.
- Billable meals count confirmed sessions by weight, shown by member on Meals; cost per meal shows "—" until groceries are recorded.
- On Home rules, the owner turns meal sessions on or off (at least one stays on) and chooses their weights for the month; others read them as text.

## 2026-12-05

- On the web, every popup has a × at its top right, and "+ Add a bill" and "+ Add a room" open their forms in a popup.

## 2026-12-04

- On the web, Bills reads the contacts only when a bill's form opens.
- On the web, each contact has a page of their own with their photo, documents and Edit in place; adding a contact or a member opens in a popup.

## 2026-12-03

- Each save makes one request: a contact is added with its photo and documents in one save, a removed room or a saved ID document answers what the screen shows, log-in answers either who you are or your homes, and edit forms send only the fields that changed.
- A past contact can be brought back with "Working again".
- On the web, an ID document is read only when View is pressed; a code shows how long it still works; photo links are renewed before they end; a changed name shows on Members and Rooms at once.
- On the web, Home & landlord shows the home and landlord as text with one save per card, saves only real changes, and manages up to 5 home photos and the landlord's documents on the cards; photos open full size.
- Rooms keep up to 5 photos each; a room has its own page, opened from its row, with its people and their photos; people can be added from the room, and a room is added with its photos and people in one save.
- Rooms are joined and left by month (this month or the next, which is a plan); a member with no room shares no rent unless the owner includes them; members can be removed from a room.
- In the specs, decided that when rent is charged by the days stayed (Phase 6), the others who share that rent cover the rest.
- On the web, each member has a page of their own, opened from their row; the add form opens from a button; the owner or a manager changes a member's details, room, photo and ID where they are shown, and changes their phone or email with no code (your own still needs one).
- On the web, Members reads the rooms only when Change room or Add a member opens.

## 2026-12-02

- Members can read every Home settings page without private details: who lives in the home, the home with its landlord by name only, rooms, home rules, bills and contacts; every page is in the sidebar for everyone, and instructions members can't follow are left out.
- The landlord's rent changes from a month, with a reason and its history on Home & landlord; a change that hasn't started can be removed.
- A new way of sharing rent starts this month or next; a member can be moved from any day of their stay; a home keeps one address instead of an area.
- On the web, the phone menu closes when a page or home is chosen; the sidebar's contacts summary was removed.

## 2026-12-01

- On the web, what the app reads is kept in the WarpDrive cache as records: shown at once, read again after a minute, and emptied when switching home, logging out, or when access changes; saves update the cache without reading lists again; file links and `/me` are never cached.
- Fixed: a switched home opened on its first page with one render; members saw the phones of cached contacts; who you are in a new home was read before its Home opened.

## 2026-11-30

- On the web, forms check required fields and numbers before sending, and say the landlord must be saved before documents are added.

## 2026-11-29

- On the web, a member's ID images show on their Edit tab, and Save stays off on Home & landlord, room, contact and bill edits until something changes.

## 2026-11-28

- Fixed from the manual check: a room change answers the whole rooms table and says since when a member is in their room; the setup checklist gained a landlord and rent step and stops once setup is done; uploads are checked when a record first uses them, with no finish step; rooms show their beds; Contacts has Current and Past tabs, Past read when opened; the Add member form empties after adding; a room move starts on the earliest day allowed.

## 2026-11-27

- Added the KISS and DRY code design rule to the project instructions.

## 2026-11-26

- On the web, the home rules choose how rent is shared; under Everyone equally, Rooms shows each equal share, rooms need no rent and the rent-change rules are hidden; the page says when a new way starts.
- A new log-in code can be sent at any time, up to 5 an hour; log-in asks for the phone or email first, then the code, and Create home uses the same code step.

## 2026-11-25

- Home & landlord changes the home's details, the landlord and the landlord's rent, and compares the rooms' total with it.
- Added Contacts: contacts with any number of phones and emails, an account ID and a note, marked as left when they stop; members see their names, kinds and phones.
- Added Bills & categories: every home starts with Household and Landlord rent; bills are added, edited and removed, and paid to a current contact (Landlord rent to the landlord).
- Added files in a private S3 bucket (MinIO locally): uploads only in each purpose's types, sizes and roles, views through a 5-minute link, ID and contact documents encrypted with SSE-KMS, and unfinished uploads cleaned up after a day.
- Added ID documents (replaced ones kept, seen only by the owner, managers and the member), profile photos shown instead of initials, a contact's photo and documents, home photos and a photo per room.
- Added an end-to-end journey where the owner sets up the home and a member sees it.
- On the web, the add bill and add contact forms open from a button, and the add and edit room forms can be cancelled.
- The home rules choose how rent is shared: by room, or everyone equally among the members living there, from the next 1st; a room can be added without a rent.

## 2026-11-24

- Added Rooms and Home rules: rooms with rent and beds and unique names, edited or removed (kept on record), members put in and moved between rooms within their beds, a deactivated member taken out of their room, home rules saved as versions by day, and both ticked on the setup checklist.
- On the web, Home settings shows Rooms with what each person pays, the room forms with their refusals, choosing a member's room, and the home rules; only the owner and managers see it.

## 2026-11-23

- Allowed a person to be an active member of several homes: an owner or manager can add someone who is active elsewhere, someone already in a home can sign up for another, and a past member who joined another home can be reactivated; adding an active member of the same home again is refused ("Already a member of this home.").
- Each home sees only its own membership of a person (their name, role and dates there), and a change in one home leaves their other homes alone.
- On the web, reworded the sign-up note to say that someone already in a home can create their own.
- In the API, every home-scoped request names its home in an `X-Colivo-Home` header: log-in lists the person's homes and goes straight into the only one; `GET /me/homes` lists them for choosing; a request that names no home for someone in several is refused ("Choose a home") and changes nothing; naming a home they aren't in gives the same 403 whether or not it exists; log-out needs no home; roles are checked in the chosen home; the web app's origin may send the header.
- On the web, a person in several homes picks one on "Choose a home" after log-in and switches from the home name in the sidebar or the phone top bar; each tab keeps its own home and a new tab starts in the last one chosen; log-out forgets it; signing up opens the new home; being removed from the open home shows "Choose a home" with "You're no longer a member of …".
- Added `make web-screens` shots of the "Create a home" tab, "Choose a home" and the home menu, and an end-to-end journey where Rabbi, added to two homes, chooses one, switches in a second tab and is told when one removes him.
- Ran the security review of Phase 1b and of Phase 1's 22 Nov web changes: no findings.
- Completed Phase 1b — A person in several homes.
- In the specs, added the Phase 1c spec (change a member's phone or email): a person can have a phone and an email, every new one is confirmed with a code sent to it, and a change ends their other sessions.
- In the API, the owner or a manager can add, change or remove a member's phone or email: a code goes to the new one and the change is saved once it is typed; the last way to log in can't be removed ("They need a phone or an email to log in."); a phone or email someone else logs in with is refused only after the right code; the one they already have is refused; a wrong code changes nothing.
- In the API, only the person can change a log-in they also use in another home, now or in the past ("Only they can change their log-in, from My profile."); a manager can't change the owner's; another home's member is not found; a past member must be reactivated first.
- In the API, codes for a change are kept apart from log-in codes, so neither works as the other; changing or removing a member's phone or email logs them out everywhere; they are told on their old and new phone or email; every change is kept in the home's history; two saves of the same new phone or email at once give one a "taken" answer.
- On the web, the members' Edit tab adds, changes and removes a phone or email with a code, offers a code only for a new one, explains each refusal, and shows the log-in read-only for a member who is also in another home or has left.
- Added My profile, opened from your name in the sidebar: it shows your name, role, "member since", phone and email; you fix your name for this home, and add, change or remove your own phone or email with a code, without choosing a home; a change applies to every home you are in and keeps this browser logged in while your other sessions end.
- Added an end-to-end journey where the owner adds a member's email and the member changes their own phone on My profile.
- Fixed from the manual check: the phone or email field lost focus while typing; My profile showed an old phone after a change on Members; removing both at the same moment answered 500 instead of 400; a refused name on My profile showed no message. Send code and Remove now sit beside the field.
- Fixed from the Phase 1c security review: a request in flight could bring back a session that a log-in change had just ended.
- Completed Phase 1c — Change a member's phone or email.
- In the specs, added the Phase 2 spec (home setup): rooms, rules, the landlord, contacts, bills, files, ID documents and photos.

## 2026-11-22

- On the web, restyled every Phase 1 screen to match colivo-design: form controls, buttons and cards; the sidebar with icons, the current page in teal and a profile card with initials; the home page with its header, four stat cards (empty until their phases) and the setup checklist with a progress bar; Members & roles with role and status pills; and log-in with its brand panel, card forms and styled code errors.
- On the web, the home page's header names the current month in the home's time zone; "Start ›" on "Add members" and an "Add members" button on the empty meals card open Members for the owner and managers.
- On the web, log-in and sign-up became two tabs; "Send code" sits beside the code box and "Log in" waits until a code is sent; a wrong or expired code marks the box invalid.
- On the web, drew the taka sign with Noto Sans Bengali, which Inter and Space Grotesk lack.
- In the roadmap, planned Phase 1c: changing a member's phone or email.
- On the web, Members has one add-or-edit card: Edit opens an "Edit <name>" tab with Cancel, and you can switch back to adding; editing another member now starts from their own details instead of what was typed for the last one.
- In the requirements, removing the Manager role is blocked while that person holds fund cash or has money waiting for their confirmation (FR-104, built in Phase 4).
- On the web, a manager who lost the role is sent home on their next action, and the Members link disappears.
- In the specs, log-in codes are read from the development outbox in Redis; ID documents and profile photos are planned as Phase 2's last group, the ID optional when adding (FR-60) and the photo settable by the owner or a manager too (FR-86).
- In the project rules, every phase follows colivo-design for web and mobile, with each difference agreed and listed in the phase's Screens table; recorded Phase 1's agreed differences.
- Added `make web-screens`, which saves every page at 390px and 1440px with sample data to compare with the design; it found and fixed the members table widening the page on phones.
- Deferred the security review of the 22 Nov web changes to Phase 1b.
- In the specs, added the Phase 1b spec (a person in several homes): one person can be active in several homes, and each request names its home in a header, so each browser tab keeps its own home.

## 2026-11-21

- In the specs, added the Phase 1 spec (accounts and log-in) and its data model: people, homes, memberships with their stays, and a change log.
- In the API, answered invalid input with a 422 in the standard envelope, naming each field.
- Added owner sign-up: it creates the home with a unique Home ID and makes the person signing up its owner, paying from the first month (this month or next, in the home's time zone) when they live there too; someone already in a home is told to log in instead.
- Added one-time codes by SMS or email, with the same answer for any phone or email; a phone in any form, or an email in any letter case, is one person.
- Added log-in sessions: a random token in an httpOnly cookie that other sites can't send, kept hashed in Redis for 30 days from its last use; everything but sign-up, codes and the health check needs a log-in, and log-out ends the session at once.
- Added the new-home setup checklist for the owner and managers, and empty lists that explain what will appear.
- On the web, added sign-up and the new home: the sign-up form and its errors, a greeting with the Home ID, the checklist, and log-out in the shell; log-in replaced the start page, and the web sends the session cookie instead of a bearer token.
- Added log-in with a one-time code, "Not added yet" for anyone active in no home, and code limits: a code works once for 5 minutes, five wrong codes lock the phone or email for 15 minutes, and a new code can be sent once a minute and five times an hour.
- On the web, added the log-in form with its code messages (tries left, expired, locked with a countdown, resend) and "Not added yet", which offers to create a home.
- Added a history of who changed what, kept for every change to a member.
- Added members: the owner or a manager adds a member by phone or email, who gets a notice; only the owner adds managers; names are unique among a home's active members; someone active in another home can't be added, and a past member is reactivated instead.
- Added changing a member's name and join date, and a first log-in check that shows a member where they were added and lets them fix their name.
- Fixed home scoping: another home's members are never found or changed.
- On the web, added the Members page for the owner and managers: the member list, adding and editing members, and the first log-in check.
- In CI, migrated the database before checking for missing migrations.
- Added roles and member status: the owner gives and takes away the Manager role (the owner's own role never changes; a home has one owner), and the owner or a manager deactivates a member from a date, logging them out at once, and reactivates them from the date charges start again.
- On the web, added current and past member tabs, the deactivate and reactivate dialogs, the owner's role editor, and sending a page whose session ended to log-in.
- Added an end-to-end test of the whole journey in two browsers: sign-up, adding a member who logs in, then deactivating them.
- After a security review, made reactivating a manager and changing the owner's details the owner's call only, and made production refuse to start with the development notifier, which logs one-time codes.
- In the specs, recorded Phase 1 as built (data model, tech stack, README), moved fund keepers to Phase 4, and planned Phase 1b, a person in several homes.
- Completed Phase 1 — Accounts and log-in.

## 2026-11-20

- In the API, answered unknown paths with a 404 and unexpected errors with a generic 500, both in the standard envelope, and never with internal details.
- In the API contract, described every response inside the standard envelope, so the web's generated types match what the API sends.
- Allowed only the web app's address to call the API from a browser (CORS).
- Added a healthcheck to the backend container.
- On the web, added the data layer: it reads the data out of the API envelope, turns API errors into plain errors by kind, and sends the session token as a bearer token.
- On the web, added the Colivo app shell, with a menu button below 1024px, and a start page that shows whether the server is connected.
- Added an end-to-end test that opens the web app against the real backend.
- Added CI on GitHub Actions: one workflow that checks only the parts a change touches, everything on `main`, with a single required `CI OK` check; branches are checked through their pull request.
- Built slim backend images in stages: a dev image with auto-reload and a non-root production image, down from 439 MB to 213 MB.
- Moved the backend to Python 3.14, so UUIDv7 keys come from the standard library.
- Made the backend and web tests fail on deprecation warnings.
- Applied a baseline documentation check: end-to-end runs in CI always start a fresh web server, and the API envelope's OpenAPI wiring is documented.
- On the web, adopted `@action` for component event handlers as the project convention.
- Required the owner's review on every change (`CODEOWNERS`).
- In the specs, recorded Phase 0's decisions and known limitations, and in the design named Ember as the web front end.
- Completed Phase 0 — Project skeleton.
- Added the project README.

## 2026-11-19

- Added meal sessions and meal confirmation to the design, data model, scope, roadmap, and mobile and web screens.
- Added home contacts to the design, data model, and mobile and web screens.
- Added a fund kind to the data model.
- Added the `/changelog` skill and a rule to run it before every merge.
- Added the `/tdd` skill for building each roadmap phase test-first, one plan group at a time.
- In the specs, agreed the domain sketch for every phase and the schema conventions: UUIDv7 keys, text and `CHECK` value sets, singular table names, effective-dated rows and one change log.
- Added the Phase 0 (project skeleton) spec: requirements, plan and validation.
- Added the monorepo groundwork: Docker Compose with PostgreSQL 16 and Redis 7, a separate test database, the root Makefile and `.env.example`.
- Scaffolded the FastAPI backend with uv and Alembic, with tests that rebuild the test database and roll back every test.
- Scaffolded the Ember web app with TypeScript, WarpDrive, Tailwind CSS v4, MSW and Playwright.
- In the API, added a health check that reports the database and Redis, answers 503 when either is down, and gives up on an unreachable one after 2 seconds.

## 2026-11-17

- Adopted an outside-in TDD workflow in `specs/testing.md`, with review gates for behaviours and test cases.
- Adopted the ember-scaffold web layout, split the test settings into backend and web, and set the per-group build order: backend, contract, web.
- Added a data-model gate to `/feature-spec` and the living schema in `specs/data-model.md`.
- Added returns, exchanges and member corrections, with refunds counted only after the member confirms receipt, to the design, scope, roadmap, and mobile and web screens.
- Decided ledger money storage: balances are computed from entries, confirmed entries are never edited, and corrections are new linked entries.
- Tracked fund cash per holder, with several managers and fund keepers, cash handovers, and receiver confirmation of every payment, in the design, data model, scope, roadmap, and mobile and web screens.

## 2026-11-16

- Added the `/feature-spec` skill for writing roadmap phase specs.
- Adopted the fastapi-orm-scaffold backend layout (SQLModel, Alembic, uv) with the `StandardResponse` API format, and narrowed Phase 0 to backend and infra.

## 2026-11-14

- Added carry-forward, estimated bills and split funding rules to the requirements, and extended prior-month import to fund cash and unpaid bills.
- Added estimates, carry-forward and split funding to the design screens, and aligned the grocery fund display and October status.
- Added estimates, carry-forward and split funding to the specs.
- Pointed the tech-stack design paths to `colivo-design`.

## 2026-11-13

- Added the Colivo design reference.
- Added the specs scaffold: mission, roadmap and tech stack.
- Renamed the requirements title to Colivo.
