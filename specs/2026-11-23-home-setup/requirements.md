# Phase 2 — Home Setup: Requirements

## Context

Phase 2 follows Phases 1, 1b and 1c in the [roadmap](../roadmap.md). Those
delivered sign-up, log-in with a one-time code, members and roles, a person
in several homes, and changing a phone or email. A new home shows a setup
checklist (FR-95) whose "Add rooms and rent", "Set home rules" and "Add
bills" steps can't be done yet.

After this phase the owner can describe the home the app will calculate
for: its **rooms** and who lives in each, the **home rules**, the home and
its **landlord**, the people and companies it deals with (**contacts**), its
**bills** and their optional estimates, and the files that go with them:
**ID documents**, **profile photos**, contact documents and home and room
photos. It serves the [mission](../mission.md)'s "the owner sets up rooms,
rent, home rules and bills" and "the owner or a manager keeps the home's
contacts", and keeps every home's data separate (NFR-03). Nothing here moves
money; later phases read these tables (meals in Phase 3, statements and rent
changes in Phase 6, deposits and notice in Phase 7).

Moved out of this phase at the spec (23 Nov 2026): **starting balances**
and **custom deals**. Both need `month`, `fund`, `entry` and `bill`
(Phases 4–6); starting balances are the same carry-forward records month
close writes (FR-24), and a custom deal's preview is the BR-4 split. Both go
to Phase 6.

Design references:

- `colivo-design/web/WebSettings.html`: Home settings, the hub, with the
  Home rules card and the Sections list.
- `colivo-design/web/WebSetHome.html`: Home & landlord.
- `colivo-design/web/WebSetRooms.html`: Rooms.
- `colivo-design/web/WebSetContacts.html`: Contacts.
- `colivo-design/web/WebSetBills.html`: Bills & categories.
- `colivo-design/web/WebMembers.html`: Members & roles (Room and ID
  columns, Add a member with room and ID document).
- `colivo-design/web/WebProfile.html`: My profile (photo, room, ID
  document).
- `colivo-design/web/WebHomeEmpty.html`: the setup checklist and the app
  shell (sidebar Contacts card).

Technical rules: [tech-stack.md](../tech-stack.md); schema:
[data-model.md](../data-model.md).

## Scope

**In scope**

- **Rooms:** add, edit and remove rooms with rent and beds; put a member in
  a room and move them; "Each pays" per room
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Home rules:** deposit months, notice months, the default way to share a
  rent change and who covers a rent gap, each save kept with the date it
  applies from
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Home & landlord:** home name, address, landlord rent, lease start, and
  the landlord with phones and emails; the room total against the landlord's
  rent
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Contacts:** add, edit and mark as left; any number of phones and emails;
  Past contacts; members see names and phones only
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Bills & categories:** a new home's Household and Landlord rent bills;
  add, edit and remove bills with a group, an optional estimate every month
  and an optional Paid to contact
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- **Files:** private uploads (presigned POST, presigned GET); ID documents;
  profile photos; contact photos and documents (the lease among them); home
  and room photos
  ([tech-stack.md → Responsive design](../tech-stack.md#responsive-design)).
- The setup checklist's rooms, rules and bills steps become doable.
- `/security-review` of the branch.

**Out of scope**

- Starting balances (`WebSetStart.html`) and custom deals
  (`WebSetDeals.html`): Phase 6 (above).
- Meal sessions (the Home settings card): Phase 3.
- Fund keepers and Funds and keepers settings: Phase 4.
- One month's estimate (on Utilities), dated room and member rent changes,
  sharing a rise between members with a preview, rent overrides: Phase 6.
  (The landlord's own dated rent change came into group 12.)
- Deposit needed on Add a member, the landlord deposit, vacant seats ("Room B
  (after Maruf)"), the deposit and notice snapshot per member: Phase 7.
- Bill payments, so payment counts on Contacts: Phase 5.
- A Google Maps location picker (FR-57): address text only; revisit in
  Phase 9.
- Replacing the landlord (a new lease): the one landlord is edited in place.
- A scheduled clean-up of unfinished uploads: the command exists, scheduling
  waits for the background jobs decision (Phase 9).
- A real SMS or email provider; the mobile app.

## Features

### Rooms

Who: the owner and managers. Members see only their own room (from group 11:
every room, read-only).

- A room has a name (unique in the home, ignoring case), a rent (৳ 0 or
  more) and beds (at least 1) (FR-02).
- **Each pays** = room rent ÷ the people in the room now (FR-03, BR-3). A
  room with nobody in it pays nothing, and its rent shows as a shortfall
  against the landlord's rent.
- Beds are the most people a room holds: putting a member in a full room is
  refused, and beds can't be lowered below the people already in it.
- A member is in at most one room at a time. They are put in one when added
  (Add a member's **Room**), or from the Edit tab, which also moves them
  (from a date). Deactivating a member takes them out of their room from
  the same date; reactivating puts them in no room until one is chosen.
- Editing a room's rent corrects its current rent (no month has been closed
  yet); the old value is kept in history. Dated rent changes come in
  Phase 6.
- Removing a room archives it; it is kept on record. A room with people in
  it can't be removed.

### Home rules

Who: the owner changes them; managers see them (from group 11: every member).

- Deposit months (0–12), notice months (0–12; a minimum, FR-34), the default
  way to share a landlord's rent change (same amount each, or same percent,
  BR-19) and who covers a gap (others equally, by rent share, home fund, ask
  members, BR-20) (FR-28, FR-55).
- A new home has no rules until the owner first saves them; the checklist's
  "Set home rules" is done from then on. Each save keeps the earlier rules
  with the date they applied from (US-R1); two saves on one day keep one
  version. "Current members keep the rules from when they joined" (BR-11):
  Phase 7 reads the version in force on each member's join date.
- How rent is shared (added 25 Nov 2026, group 7): By room (room rent ÷ the
  people in it) or Everyone equally (the landlord's rent ÷ the members living in the home, those with an open stay; an owner who doesn't live there isn't counted).
  A month uses the way in force on its 1st, so a change applies from the
  next 1st; a home's first saved rules apply at once. (Group 12: the owner
  chooses this month or next.) Under Everyone
  equally, the rent-change and rent-gap rules are hidden and kept.

### Home & landlord

Who: the owner changes it; managers see it (from group 11: every member, with
the landlord's name only). Members never see the landlord's phones, emails or
documents (FR-112).

- Home name, address (text, no map) and lease start; the landlord's monthly
  rent, corrected in place like room rent until Phase 6.
- The landlord is the home's one active landlord contact (FR-109): name,
  phones and emails (one primary of each), photo and documents (lease
  agreement, NID) from group 5.
- Rooms and Home & landlord show the room total against the landlord's rent:
  "৳1,200 short of landlord", "৳300 over landlord" or "Matches the
  landlord's rent" (US-C5).

### Contacts

Who: the owner and managers add, edit and end contacts and see everything;
every member sees names and phones of active contacts other than the
landlord (FR-112).

- Kind (cook, internet, electricity, gas, caretaker, other; the landlord is
  on Home & landlord), name, start date, any number of phones and emails
  with an optional label and one primary of each, an optional account or
  customer ID, a note (FR-109). Photo and documents from group 5.
- Phones are checked and stored like log-in phones (E.164, Bangladesh by
  default), emails in lower case.
- **Mark as left** with an end date (not before the start): the contact
  moves to Past contacts with all their details; contacts are never deleted
  (FR-110). A replacement is a new contact.
- Account IDs, notes, emails and documents are for the owner and managers
  only (FR-112).

### Bills & categories

Who: the owner and managers (from group 11, every member sees them).

- A new home starts with **Household** (Other, FR-05) and **Landlord rent**
  (Rent, paid to the landlord once there is one); existing homes get both
  too. Neither can be removed.
- A bill has a name (unique in the home, ignoring case), a group (prepaid,
  postpaid, rent, other), an optional **estimate every month** (৳ 0 or more;
  none means "Actual only", FR-100), and an optional **Paid to** contact
  (FR-111). Split is shown from the group: By room for rent, Equal otherwise.
- Paid to must be an active contact of the home when it is chosen. A contact
  later marked as left stays on their bills, shown "(left)", until changed.
- Every change, estimates included, is kept in history (FR-100).
- Removing a bill archives it.

### Files, ID documents and photos

Who: as each record's own rules; below.

- Every file is an `attachment`: the client asks the API for an upload, sends
  the file straight to the private bucket (presigned POST), then tells the
  API it is done; a record accepts only a finished upload of the same home
  ([data-model.md → Files](../data-model.md#files-s3-and-presigned-urls-agreed-21-nov-2026)).
  Images (JPEG, PNG, WebP) up to 5 MB; contact documents may also be PDF, up
  to 10 MB. Viewing gives a link valid for about 5 minutes, only to someone
  allowed to see the file.
- **ID document** (FR-60, FR-61): type (NID, passport, driving licence,
  birth certificate, student ID), number, front image and back image
  (optional for a passport). Added by the owner or a manager on Add a
  member (optional) or from the Edit tab; the members list shows the type
  with ✓, or "ID missing". Replacing one keeps the old in history. Only the
  owner and managers see ID images, kept after the member leaves; a member
  sees only their own, on My profile. Stored encrypted.
- **Profile photo** (FR-59, FR-86): the member sets their own at the first
  log-in check or on My profile; the owner or a manager can set it from the
  Edit tab. Shown instead of initials. Per home, like the name.
- **Contact photo and documents** (FR-109, FR-112): on Contacts and on Home &
  landlord (the lease agreement is a landlord document). Documents are for
  the owner and managers only and stored encrypted.
- **Home photos** (several) and **one room photo** (FR-58): the owner adds
  home photos; the owner or a manager adds a room photo. _(Group 15: several
  per room.)_
- Removing a document or photo takes it off its record and keeps it in
  history; the file itself is kept.
- Uploads left unfinished for 24 hours are removed by a clean-up command.

### Log-in codes

Added on 26 Nov 2026, group 8. Who: anyone logging in or creating a home.

- Log in asks for the phone or email first, with Send code; the code box,
  Log in and Resend code appear once a code is sent. Create home works the
  same way after its fields.
- Resend code works at any time: no wait between codes, still at most 5 an
  hour per phone or email (against SMS flooding and cost). Each new code
  lasts 5 minutes and replaces the old one (FR-94 as changed).
- Creating a home logs the owner in and opens Home (as since Phase 1).

### Fixes from the manual check

Added on 28 Nov 2026, group 9, from the user's manual check of groups 1–8.

- Members: the Add form clears after adding; a room move can't start too
  early and the date box starts on the earliest allowed day; the owner and
  managers view a member's ID images from the Edit tab.
- Forms: Save stays off until something changes, and only changed fields
  are sent; required fields and numbers are checked before sending.
- Fewer requests: a room change answers with the whole rooms table; the
  sidebar's Contacts card comes from one summary request; Home asks for the
  checklist only until setup is finished; an upload is attached without a
  separate finish step.
- Setup: the checklist gains "Add the landlord and rent".

### WarpDrive cache

Added on 1 Dec 2026, group 10, at the user's request for every phase.

- The web keeps what it reads in WarpDrive's cache as records, reshaped
  from the API's answers in one handler; the API doesn't change.
- Fresh for 1 minute, then shown and read again in the background; after
  10 minutes a screen waits for a new read.
- Saves update the cache from their reply; no list is read again.
- The cache is emptied on switching home, log out, session end, and a 403
  for leaving the home or a role change. Log-in, uploads and file links are
  never cached.

### Home settings in the sidebar

Added on 2 Dec 2026, group 11, from the user's manual check of groups 1–10.

- The sidebar has Home, then a **Home settings** heading over Home &
  landlord, Rooms, Members, Home rules, Bills and Contacts. Later phases'
  daily pages (Meals, Expenses…) go above the heading.
- Every member reads all six pages; who may change each stays as above.
- Members don't get: ID documents, other members' phones and emails, past
  members, the landlord's phones, emails, photo and documents, past
  contacts, and contacts' emails, account IDs, notes and documents. The API
  leaves these out of a member's answers.

### Rent changes, rent sharing and rooms

Added on 2 Dec 2026, group 12.

- **Change rent** (owner, on Home & landlord): the landlord's new monthly
  rent, the month it starts and why. The rent history lists every rent with
  its difference and reason; a change that hasn't started can be removed. The Monthly rent field stays, for correcting a
  mistake in the current rent. Under By room the owner still updates the room
  rents; the gap line shows what is missing. Sharing a rise between members,
  with a preview, and dated room and member changes stay in Phase 6.
- **How rent is shared** starts from this month (chosen at first) or from next
  month. Every month is still open in this phase; Phase 6 never recalculates
  a closed month (FR-51).
- **Moving to a room** works for any day from the start of the member's
  current stay or room. Rent is for the full month, whatever the day.
- A home has one **address**, asked for at Create home (optional); the
  separate area, which the design never had, goes.

### Fewer requests, code timers and returning contacts

Added on 2 Dec 2026, group 13.

- A save is one request, and the page shows what it answered. Only the
  changed fields are sent, and Save is off when nothing changed.
- Files still go straight to the storage as they are picked, so each picked
  file is two requests of its own before the save.
- The code steps show how long the code still works, 5 minutes from each
  send.
- **Working again** brings a past contact back to Current. Their first start
  date stays; the time away is only in history.
- Agreed at the sketch (3 Dec 2026):
  - Lists stay A to Z on screen after a save, without a new read.
  - Home & landlord makes two saves when both the home and the landlord
    changed: they are separate records. _(Group 14: each has its own card and
    Save.)_
  - A document already on another contact is refused; the same one sent twice
    is saved once.
  - After five wrong tries the countdown goes: the code can't be used, and the
    page shows its own wait. "Expired" leaves it, since it may be about an
    older code (changed 3 Dec 2026, from the user's check; it went at first).
    There is no "Send a new code" button beside Resend code (the design has
    one).
  - Edit on Rooms or Contacts reads its list again first when the page was
    open long enough for its photo links to end.

### Home & landlord as text, and only real changes saved

Added on 3 Dec 2026, group 14, from the user's check after group 13.

- Home & landlord opens as **text in two cards**. **The home**: name, Home ID,
  address, photos, monthly rent and lease start. **Landlord**: photo, name,
  phones, emails and documents. The owner presses **Edit** on a card to change
  it ("Add landlord" when there is none).
- Each card has its own Save, which sends that record only. Rent and lease
  start are on The home's card because they are saved with the home
  (`PATCH /home`).
- Photos and documents are saved as soon as they are picked. The owner adds,
  changes and removes them **on the cards, without Edit**, and removing asks
  first. The two Edit forms have no files: they were never part of Save or
  Cancel.
- Clicking a home photo or the landlord's opens it **full size in a popup**; the
  owner changes the landlord's photo there.
- **Several documents** can be picked at once, for the landlord and on Contacts,
  saved in one request. There is no limit on their number (user's choice).
- The owner picks **one or several home photos at once**, saved in one request.
  A home has **at most 5**, not counting removed ones; the number is kept in
  the backend, which sends it as `photos_max`.
- The landlord's "Since" follows the lease start, whichever is saved first.
- **Only real changes are saved**, in every edit form: see B106.

### Room photos, a room's page and people

Added on 3 Dec 2026, group 15, from the user's check of Rooms.

- A room has **several photos, at most 5**, as the home has: picked one or
  several at once, removed with a ×, seen full size in a popup. On Edit and on
  the room's page each change is saved at once. In **Add a room** they are saved
  with the room, in one request.
- **Clicking a room's row opens its page** (`/settings/rooms/{id}`): the room's
  facts, photos and people. Every member opens it; only the owner and managers
  have buttons. The row's **Edit** still opens the form under the table, as in
  the design.
- **Members are added from the room too.** In Add a room: people already living
  in the home, each with the day they move in, saved with the room in the same
  request. On Edit and the room's page: one of them, or a **New person**, who
  gets the usual Add a member form with the room chosen. A new person isn't in
  Add a room, because the room doesn't exist until it is saved.
- Choosing someone from another room moves them. The rules for beds and dates
  don't change (B7, B88, B89). Taking someone out of a room stays on Members.
- **The Rent column doesn't change** (user's choice): it shows By room only.
  Under Everyone equally a room's own rent is used for nobody's share.
- Adding someone who lives in the home is one request. A new person is their
  save and one read of Rooms, because everyone's share may change.

### Rooms by month, leaving a room, and who shares

Added on 3 Dec 2026, group 16, from the user's check after group 15.

- **A room is joined and left by month**, this one or the next, because rent is
  for the full month. Earlier months aren't offered. A choice for next month
  waits: nothing changes before the 1st.
- **Remove** on the room's page and in Edit takes someone out of the room without
  another room to go to. They stay a member of the home. The people left in the
  room share its whole rent.
- **A member with no room shares nothing by default:** no rent and no bills. The
  owner can include them in the rent (now), and in all or some bills (Phase 6,
  when bills are split; `expense_share` already fits it). Groceries follow meals
  (Phase 4), with or without a room.
- **A member with a room shares as before**, whatever was chosen while they had
  none.
- **Rent for the days stayed:** a full month is the default. An option to charge
  someone for the days they stayed in a month comes with custom deals in Phase 6:
  the days are given for that person and month, so a room needs no exact dates.
  The others who share that rent cover the rest, split equally between them, so the landlord is still paid in full (user's choice, 3 Dec 2026).

### A member's own page

Added on 3 Dec 2026, group 17, from the user's check of Members.

- **Members is the list.** "+ Add a member" opens the form, which closes again.
- **A row opens the member's page**, in the style of a room's page. It has what the
  list has and their phone, email and join date; the money, messages and activity
  of `WebMemberDetail.html` come with their phases.
- **There is one Edit form**, on that page. Edit in the table opens it too. Its tabs
  ("Add member", "Edit Maruf") are gone.
- Every member opens these pages; what they see doesn't change (B80).

### Changing a member where it is shown

Added on 3 Dec 2026, group 18, from the user's check of a member's page.

- **Edit has only the name, joined on, phone and email**, in place on the details,
  with one Save. The photo, room and ID are changed on the details themselves.
- **No code for a member's phone or email** when the owner or a manager changes it
  (user's choice). The code caught a mistyped number; now whoever owns a wrong
  number could log in as the member until it is corrected. It gives an owner no
  new power: they could already confirm their own number with the code. A number
  someone else uses is refused, which tells them that it is used.
- **Your own phone and email always need the code**, on My profile, for the owner,
  managers and members. They can't be changed from Members, or anyone at your
  open browser could take your account.
- Someone also in another home still changes their own log-in only.

## Screens

Every screen follows its design. Differences agreed with the user on
23 Nov 2026 (Phase 2 spec). Throughout, parts from later phases are hidden,
not shown greyed out, and the brand is "Colivo".

| Screen                        | Design file                                     | Differences                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| ----------------------------- | ----------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Home settings (hub)           | `web/WebSettings.html`                          | No Meal sessions card (Phase 3). Sections lists only Home & landlord, Rooms, Members & roles, Home rules, Bills & categories and Contacts (Custom deals and Starting balances: Phase 6; Grocery fund: Phase 4). Managers see the Home rules card read-only, without Save rules. Members don't get Home settings. Its rule choices are pills at least 44px tall (the design: 38px), for touch. The Sections rows keep fixed descriptions ("Rent and beds per room") instead of live facts ("2 rooms"). A new home's rules form starts on None, None, Same amount each, Others equally; nothing is saved until Save rules (agreed after group 2, 25 Nov 2026). Group 7: a first choice "How rent is shared" (By room, Everyone equally) with the hint "Changes apply from the 1st of next month"; under Everyone equally the two rent-change rules are hidden (agreed 25 Nov 2026). Group 11 (agreed 2 Dec 2026): there is no hub and no Sections list; this page is **Home rules** (`/settings/rules`), full width, titled "Home rules" over "Home settings · deposit, notice and how rent is shared" (no "Owner can change everything…" line), and members see it read-only. Until the owner saves the rules, managers and members see "No home rules yet. The owner sets them." Group 12: when How rent is shared changes, "From this month" and "From next month" appear under it, and while a change is waiting; the hint is "By each room's rent, or the same for everyone" (it was "Changes apply from the 1st of next month"). A waiting change is said at the top, as on Rooms.                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| Settings · Home & landlord    | `web/WebSetHome.html`                           | Address is a text field; no "Pick on Google Maps". No "Deposit with landlord" line (Phase 7) and no "Change rent" button (Phase 6). The room total line ("৳1,200 short of landlord") is shown under Monthly rent. Home photos and the landlord's photo and documents arrive with group 5. Managers see it read-only. Lease started is a date, not a month; the rent field shows "15645" (no comma, like room rent); phones and emails that aren't primary show "Make primary" (agreed after group 3). Group 6 (agreed at its sketch and design match): home photos as designed, each with a small × for the owner; the landlord's round "+ Photo" shows the photo once set; each document is its own file, by name ("nid-front.jpg", no "Landlord NID (front, back) · 2 photos"), with View and Remove; managers see photos and documents with no buttons. Group 11 (agreed 2 Dec 2026): no Sections list; members see the facts as plain text, not form fields, with the landlord's name only. Group 12: a **Change rent** button beside Monthly rent opens a dialog (New monthly rent, Starts from, Reason), with a line saying when to use it instead of correcting Monthly rent, and a **Rent history** card is under the form, for members too, with **Remove** and a confirm dialog on a change that hasn't started (the owner). The design's Change rent opens the Rent page with sharing and a preview (Phase 6). Group 14 (agreed 3 Dec 2026): the page opens as text, not as a form, in two cards, The home and Landlord, each with its own Edit, Save and Cancel (the design: one form, one Save); Monthly rent, Change rent and Lease started are on The home's card, not with the landlord; members see The home's card, with the landlord's name in it. The owner sees how many photos there are ("Home photos · 3 of 5"), and adds and removes photos (× on each, with a confirm dialog) on the card; clicking a photo opens it full size, with Change photo on the landlord's; the landlord's documents are added and removed on the card. |
| Settings · Rooms              | `web/WebSetRooms.html`                          | The edit note reads "Each person pays ৳3,887.50. A rent change here corrects this room's rent; dated rent changes come later." instead of "creates a rent change from next month" (Phase 6). The edit form has a **Remove room** link with a confirm dialog (not in the design). The "short of landlord" line shows once the landlord's rent is set (group 3). Room photo with group 5. Group 6: the room photo is on the edit form only ("+ Room photo (optional) · helps new members see the room"), then a tile with Remove photo. "Add a room" and "Edit Room B" each have **Cancel** at the top right, which closes the form without saving (not in the design; agreed 25 Nov 2026). Group 7, under Everyone equally: a line "Landlord rent ৳15,645 shared by 4 members: ৳3,911.25 each", no Rent column, no rent total or gap, no rent field on the room form; each room's Each pays is the equal share. A pending change shows a notice "From 1 Dec 2026, rent is shared equally." (agreed 25 Nov 2026). Group 9 (agreed 28 Nov 2026): a **Beds** column between People and Rent (not in the design). Group 11 (agreed 2 Dec 2026): no Sections list; members see the table with no Edit or Add. Group 15 (agreed 3 Dec 2026): Edit and Add a room have the room's photos as tiles with a ×, "Room photos · 3 of 5" and a "+" tile instead of the one "+ Room photo (optional)" button, and its people with **+ Add a member** (not in the design). A room's row, its name marked "›", opens the room's page (next row).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| A room's page                 | None: no design has one                         | Group 15 (agreed 3 Dec 2026): in the style of Home & landlord's cards (`web/WebSetHome.html`). "‹ Rooms" back to the table, the room's name as the title, a card of facts (Beds with how many are free, Rent only By room, Each pays) with the photos and **Edit**, and a **People** card with each person's photo, name and "since 1 Dec 2026", and **+ Add a member**. Group 16 (agreed 3 Dec 2026): people say the month ("since Dec 2026", "from Jan 2027", "until the end of Dec 2026"), each with **Remove** (or **Keep**) for the owner and managers; the dialog has From and, under Everyone equally for the owner, **Shares the rent**.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| Settings · Bills & categories | `web/WebSetBills.html`                          | The intro has no "Change one month's estimate on Utilities." (Phase 6). Split is shown, not chosen. Each bill opens an edit form like Add a bill, with a **Remove bill** link and confirm dialog (not in the design); Household and Landlord rent have none. A Paid to contact who has left shows "(left)". The starting bills can be renamed but not removed or moved to another group. The page starts with a **+ Add a bill** button instead of the open "Add a bill" form; the button opens the form, and the Add and Edit forms have **Cancel** at the top right (agreed 25 Nov 2026). Group 11 (agreed 2 Dec 2026): no Sections list; the sidebar link says "Bills"; members see the table with no Edit or Add.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| Settings · Contacts           | `web/WebSetContacts.html`                       | No payment counts in "Bills paid to them" (Phase 5): it lists the bill names. Photo and Document buttons arrive with group 5. Members get the same page read-only: Current contacts other than the landlord, with name, kind and phones only; no Past list, no buttons. Mark as left opens a dialog asking for the end date; Edit opens the same form as Add a contact, titled "Edit Rahima Begum" (agreed at group 3's sketch). Group 6: the "Account ID, note, documents" cell lists each document by file name (no "NID (2 photos)"), each opening in a new tab, or "No documents". The form's "+ Photo (optional)" and "+ Document (optional)" sit under the phones and emails, not in one row with "+ Add phone"; on Edit the photo shows as a circle and the documents as rows with View and Remove. The page starts with a **+ Add a contact** button instead of the open "Add a contact" form; the button opens the form, and the Add and Edit forms have **Cancel** at the top right (agreed 25 Nov 2026). Group 9 (agreed 28 Nov 2026): **Current** and **Past** tabs instead of both lists on one page; Past loads when opened (owner and managers). Group 11 (agreed 2 Dec 2026): no Sections list; the Past tab shows its count once opened (the sidebar's summary, where the count came from, is gone). Group 13: each past contact has **Working again**, with a confirm dialog (not in the design). Agreed at its sketch (3 Dec 2026): each document picked in Add a contact has **Remove**.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| Members & roles               | `web/WebMembers.html`                           | Room column and Add a member's Room select as designed, without "(after Maruf)" (Phase 7). No "Deposit needed" line (Phase 7). The ID fields on Add a member are optional (FR-60 as clarified 22 Nov 2026): "+ ID front and back (optional)". The Edit tab gains Room (with a move date) and, in group 5, ID document and photo. Fund keeper stays Phase 4. Phase 1, 1b and 1c differences still apply. The Room column shows the room's name ("Room A"; the design: "A"). The Edit tab's Room and "Moves on" have their own Move button (agreed after group 2). Group 5 (agreed at its design match): the ID column ("NID ✓", "Passport ✓", "ID missing") replaces Phase 1's stand-in Joined column, as designed; the join date stays on the Edit tab. The ID button is the neutral dashed "+ ID front and back (optional)" (the design's orange marks a required ID); once the front is up, "Front ✓ front.png" and a "+ ID back" button (none for a passport). The Edit tab gains "+ Add a photo" ("Change photo" once set) and an **ID document** section with its own **Save ID**. Avatars show the photo. Group 11 (agreed 2 Dec 2026): members see the Current list read-only, as Name, Room, Role and Joined (no Status or ID), and no Past tab. Group 12: an owner who doesn't live in the home has no Room on the Edit tab. Group 16 (agreed 3 Dec 2026): the Edit tab's "Moves on" date is **From**, with this month and the next; a member with no room has **Shares the rent** (the owner, under Everyone equally); the Room column adds a planned move ("Room A from Jan 2027"). Group 17 (agreed 3 Dec 2026): the add form opens from **+ Add a member** at the top right and has **Cancel** (the design: always open); a row, its name marked "›", opens the member's page; Edit is there, so the form's tabs are gone.                                                                                                                                                                                                                    |
| A member's page               | `web/WebMemberDetail.html`                      | Group 17 (agreed 3 Dec 2026): "‹ Members", the photo and name, and one Member card with the facts, the ID and the buttons. No month, balances, purposes, Record payment, Message or Recent activity (Phases 5 to 8). Editing is on this page. Group 18 (agreed 3 Dec 2026): the photo opens with **Change photo** and **Remove**; **Change room** and **Change ID** (or **Add ID**) open popups; **Edit** has the name, joined on, phone and email, with no code.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| My profile                    | `web/WebProfile.html`                           | The photo replaces the initials once set; the subtitle gains the room ("Owner · Manager · Room A · member since September 2026"); "ID document · NID · uploaded ✓" with View, or "ID missing" with "Ask the owner or a manager to add it". Still no Preferences card (Phase 1c). Phase 1c's other differences still apply. Group 5: a dashed "+ Add a photo" ("Change photo" once set) under the avatar, not in the design (FR-59 needs a place to add it); View opens a dialog with the front and back. Group 13 (agreed 2 Dec 2026): Save by the name stays off until it changes, and the code step shows the countdown. Its code step also has **Resend code**, as on Log in, and typing a different phone or email goes back to Send code (agreed 3 Dec 2026; also on Members).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| First log-in check            | `mobile/Login.html` (web layout, as in Phase 1) | Shows the room (group 2) and gains "Add a photo (optional)" (FR-86, group 5). Otherwise as built in Phase 1. Group 5: "+ Add a photo (optional)" under Your name as designed; once added it reads "Photo added ✓ · Change".                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| Log in · Create your home     | `web/WebAuth.html`                              | Group 8 (agreed 26 Nov 2026): Log in shows only Phone or email and **Send code** at first; after sending, "Sent to … · Change", the 6-digit code box, **Log in** and **Resend code** (the design shows all at once). Create your home keeps its fields, then **Send code**; after sending, the same code step with **Create home** and **Resend code** (the design's one "Send code and create home" button). No resend countdown. Group 12 (agreed 2 Dec 2026): Create home has an optional Address, not in the design, instead of Phase 1's area. Group 13: the code step shows "Code expires in 4:59" counting down, restarted by Resend code (not in the design).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| App shell and new home        | `web/WebHomeEmpty.html`                         | The sidebar gains **Home settings** (owner and managers) and the **Contacts** card ("Cook Rahima · Internet SpeedNet · 1 past"; members see it without the past count). The checklist's rooms, rules and bills steps link to their pages and tick when done. Phase 1, 1b and 1c differences still apply. Group 9 (agreed 28 Nov 2026): the checklist gains **Add the landlord and rent** (opens Home & landlord), not in the design. Group 11 (agreed 2 Dec 2026): under a **Home settings** heading the sidebar lists Home & landlord, Rooms, Members, Home rules, Bills and Contacts, for every member, instead of the design's Members, Contacts card and one Home settings link. Members keeps the design's icon and Home rules takes Home settings'; the other four are drawn in the same line style.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |

## API

All responses use the `StandardResponse` envelope
([tech-stack.md → API response format](../tech-stack.md#api-response-format)).
Every endpoint acts in the `X-Colivo-Home` home (Phase 1b). Another home's
record is 404 and never revealed; a role that may not act is 403; invalid
input is 422.

### Group 2 — Rooms and home rules

| Method | Path                        | Role           | Request                           | Response                                                                                                                                               |
| ------ | --------------------------- | -------------- | --------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| GET    | `/api/v1/rooms`             | Owner, manager | —                                 | 200 `list[RoomOut]` (`id`, `name`, `rent`, `beds`, `people` [`membership_id`, `name`], `each_pays`). **New**                                           |
| POST   | `/api/v1/rooms`             | Owner, manager | `RoomIn` (`name`, `rent`, `beds`) | 201 `RoomOut`. 409 name taken. 403, 422. **New**                                                                                                       |
| PATCH  | `/api/v1/rooms/{id}`        | Owner, manager | `RoomPatch`                       | 200 `RoomOut`. 400 beds below the people in it. 409 name taken. 403, 404, 422. **New**                                                                 |
| DELETE | `/api/v1/rooms/{id}`        | Owner, manager | —                                 | 200 `RoomOut`; archives it. 400 people still in it. 403, 404. **New**                                                                                  |
| PUT    | `/api/v1/members/{id}/room` | Owner, manager | `{ room_id \| null, on }`         | 200 `MemberOut`; ends the open stay and starts the new one from `on`. 400 room full, past member, `on` before the current stay. 403, 404, 422. **New** |
| POST   | `/api/v1/members`           | Owner, manager | gains optional `room_id`          | 201 `MemberOut`. 400 room full. 404 another home's room. **Changed**                                                                                   |
| GET    | `/api/v1/members`           | Owner, manager | —                                 | `MemberOut` gains `room` (`id`, `name`) or null. **Changed**                                                                                           |
| GET    | `/api/v1/me`                | Logged in      | header                            | `MeOut.membership` gains `room`. **Changed**                                                                                                           |
| GET    | `/api/v1/home/rules`        | Owner, manager | —                                 | 200 `HomeRulesOut` or `null` when never saved. **New**                                                                                                 |
| PUT    | `/api/v1/home/rules`        | Owner          | `HomeRulesIn`                     | 200 `HomeRulesOut`; a new version from today, or today's updated. 403, 422. **New**                                                                    |
| GET    | `/api/v1/home/setup`        | Owner, manager | —                                 | `rooms`, `rules` and `bills` steps now computed. **Changed**                                                                                           |

### Group 7 — How rent is shared

| Method | Path                 | Role           | Request                          | Response                                                                                                                                |
| ------ | -------------------- | -------------- | -------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| PUT    | `/api/v1/home/rules` | Owner          | `HomeRulesIn` gains `rent_basis` | `HomeRulesOut` gains `rent_basis`. **Changed**                                                                                          |
| GET    | `/api/v1/home/rules` | Owner, manager | —                                | `HomeRulesOut` gains `rent_basis`. **Changed**                                                                                          |
| GET    | `/api/v1/rooms`      | Owner, manager | —                                | `RoomsOut` gains `rent_basis` (this month), `members`, `share` and `rent_basis_change` (`rent_basis`, `starts_on`) or null. **Changed** |
| POST   | `/api/v1/rooms`      | Owner, manager | `RoomIn.rent` optional (৳0)      | as before. **Changed**                                                                                                                  |

### Group 8 — Log-in codes

| Method | Path                 | Role | Request       | Response                                                                                                    |
| ------ | -------------------- | ---- | ------------- | ----------------------------------------------------------------------------------------------------------- |
| POST   | `/api/v1/auth/codes` | None | `{ contact }` | `CodeSentOut` loses `resend_in_seconds`; no 429 `too_soon` (a new code at any time, 5 an hour). **Changed** |

### Group 9 — Fixes from the manual check

| Method | Path                               | Role             | Request     | Response                                                                                                  |
| ------ | ---------------------------------- | ---------------- | ----------- | --------------------------------------------------------------------------------------------------------- |
| POST   | `/api/v1/rooms`                    | Owner, manager   | `RoomIn`    | 201 `RoomsOut` (the whole table). **Changed**                                                             |
| PATCH  | `/api/v1/rooms/{id}`               | Owner, manager   | `RoomPatch` | 200 `RoomsOut`. **Changed**                                                                               |
| GET    | `/api/v1/contacts/summary`         | Logged in        | —           | 200 `ContactsSummaryOut`: current `[{kind, name}]`, `past_count` (null for members). **New**              |
| GET    | `/api/v1/me`, `/api/v1/home/setup` | Logged in; staff | —           | `MeOut` gains `setup_done`; the checklist gains a `landlord` step. **Changed**                            |
| POST   | `/api/v1/uploads/{id}/finish`      | —                | —           | Removed: attaching a file checks it arrived (400 when it didn't, or its size or type differ). **Removed** |

### Group 3 — Home & landlord, and contacts

| Method | Path                        | Role                            | Request                                        | Response                                                                                                                                                                         |
| ------ | --------------------------- | ------------------------------- | ---------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GET    | `/api/v1/home`              | Owner, manager                  | —                                              | 200 `HomeDetailsOut` (`name`, `code`, `area`, `address`, `lease_started_on`, `rent`, `rooms_total`, `rent_gap`, `landlord`). **New**                                             |
| PATCH  | `/api/v1/home`              | Owner                           | `HomeDetailsPatch`                             | 200 `HomeDetailsOut`. 403, 422. **New**                                                                                                                                          |
| PUT    | `/api/v1/home/landlord`     | Owner                           | `LandlordIn` (`name`, `started_on`, `methods`) | 200 `ContactOut`; creates the landlord or updates them. 403, 422. **New**                                                                                                        |
| GET    | `/api/v1/contacts`          | Logged in                       | `?status=current\|past`                        | 200 `list[ContactOut]` for the owner and managers; members get `list[ContactPublicOut]` (`name`, `kind`, phones), current only, no landlord; `past` for a member is 403. **New** |
| POST   | `/api/v1/contacts`          | Owner, manager                  | `ContactIn`                                    | 201 `ContactOut`. 400 kind landlord ("Add the landlord on Home & landlord."). 403, 422. **New**                                                                                  |
| PATCH  | `/api/v1/contacts/{id}`     | Owner, manager; landlord: owner | `ContactPatch` (methods replace the list)      | 200 `ContactOut`. 400 a contact who has left. 403, 404, 422. **New**                                                                                                             |
| POST   | `/api/v1/contacts/{id}/end` | Owner, manager                  | `{ ended_on }`                                 | 200 `ContactOut`. 400 already left, the landlord, a date before the start. 403, 404, 422. **New**                                                                                |
| GET    | `/api/v1/rooms`             | Owner, manager                  | —                                              | Gains the home totals (`rooms_total`, `rent_gap`) beside the list. **Changed**                                                                                                   |

`methods` is a list of `{ kind, value, label, is_primary }`; with no primary
of a kind, the first of that kind is primary. Two primaries of a kind is 422.

### Group 4 — Bill categories

| Method | Path                           | Role           | Request                                                                           | Response                                                                                                               |
| ------ | ------------------------------ | -------------- | --------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| GET    | `/api/v1/bill-categories`      | Owner, manager | —                                                                                 | 200 `list[BillCategoryOut]` (`id`, `name`, `bill_class`, `split`, `default_estimate`, `paid_to`, `removable`). **New** |
| POST   | `/api/v1/bill-categories`      | Owner, manager | `BillCategoryIn` (`name`, `bill_class`, `default_estimate`, `paid_to_contact_id`) | 201. 400 Paid to has left. 404 another home's contact. 409 name taken. 403, 422. **New**                               |
| PATCH  | `/api/v1/bill-categories/{id}` | Owner, manager | `BillCategoryPatch`                                                               | 200. 400, 404, 409, 403, 422 as above. **New**                                                                         |
| DELETE | `/api/v1/bill-categories/{id}` | Owner, manager | —                                                                                 | 200; archives it. 400 Household or Landlord rent. 403, 404. **New**                                                    |

### Group 5 — Files, ID documents and photos

| Method | Path                                                                                 | Role                            | Request                                           | Response                                                                                                                                              |
| ------ | ------------------------------------------------------------------------------------ | ------------------------------- | ------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| POST   | `/api/v1/attachments`                                                                | Per purpose (below)             | `{ purpose, content_type, size_bytes, filename }` | 201 `UploadOut` (`id`, `url`, `fields`: the presigned POST). 400 type or size not allowed for the purpose. 403, 422. **New**                          |
| POST   | `/api/v1/attachments/{id}/finish`                                                    | Who started it                  | —                                                 | 200 `AttachmentOut`; status `ready`. 400 not uploaded, or size or type differ. 403, 404. **New**                                                      |
| GET    | `/api/v1/attachments/{id}/link`                                                      | Whoever may see it              | —                                                 | 200 `{ url, expires_at }` (presigned GET, about 5 minutes). 403, 404. **New**                                                                         |
| PUT    | `/api/v1/members/{id}/id-document`                                                   | Owner, manager                  | `{ doc_type, number, front_id, back_id }`         | 200 `IdDocumentOut`; the current one becomes replaced. 400 attachment not ready, wrong purpose, back missing (not a passport). 403, 404, 422. **New** |
| GET    | `/api/v1/members/{id}/id-document`                                                   | Owner, manager                  | —                                                 | 200 `IdDocumentOut` or `null`; past members too. **New**                                                                                              |
| GET    | `/api/v1/me/id-document`                                                             | Logged in                       | header                                            | 200 your own `IdDocumentOut` or `null`. **New**                                                                                                       |
| PUT    | `/api/v1/members/{id}/photo`, `/api/v1/me/photo`                                     | Owner, manager; yourself        | `{ attachment_id \| null }`                       | 200 `MemberOut` / `MeOut`. 400, 403, 404, 422. **New**                                                                                                |
| PUT    | `/api/v1/contacts/{id}/photo`                                                        | Owner, manager; landlord: owner | `{ attachment_id \| null }`                       | 200 `ContactOut`. **New**                                                                                                                             |
| POST   | `/api/v1/contacts/{id}/documents`                                                    | Owner, manager; landlord: owner | `{ attachment_ids }` (group 14; one before)       | 201 `ContactOut`. **New**                                                                                                                             |
| DELETE | `/api/v1/contacts/{id}/documents/{attachment_id}`                                    | Owner, manager; landlord: owner | —                                                 | 200 `ContactOut`; the link gets `removed_at`. **New**                                                                                                 |
| POST   | `/api/v1/home/photos`                                                                | Owner                           | `{ attachment_ids }` (group 14; one before)       | 201 `HomeDetailsOut`. 400 over 5 photos. **New**                                                                                                      |
| DELETE | `/api/v1/home/photos/{attachment_id}`                                                | Owner                           | —                                                 | 200 `HomeDetailsOut`. **New**                                                                                                                         |
| PUT    | `/api/v1/rooms/{id}/photo`                                                           | Owner, manager                  | `{ attachment_id \| null }`                       | 200 `RoomOut`. **New**                                                                                                                                |
| GET    | `/api/v1/members`, `/api/v1/me`, `/api/v1/contacts`, `/api/v1/home`, `/api/v1/rooms` | as before                       | —                                                 | Gain `photo_id`; `MemberOut` gains `id_document` (`doc_type`, or null); contacts and home gain their documents (owner, managers). **Changed**         |

Who may start an upload, by purpose: `profile_photo` anyone (for
themselves) and the owner or a manager; `id_document`, `contact_photo`,
`contact_document` and `room_photo` the owner or a manager; `home_photo`
the owner. Who may see one: profile, room and home photos any member of the
home; contact photos any member (non-landlord) or the owner and managers;
ID documents the owner, managers and the member themselves; contact
documents the owner and managers.

### Group 11 — Home settings in the sidebar

| Method | Path                                  | Role      | Request | Response                                                                                                                        |
| ------ | ------------------------------------- | --------- | ------- | ------------------------------------------------------------------------------------------------------------------------------- |
| GET    | `/api/v1/home`                        | Logged in | —       | Members: `HomeDetailsPublicOut` (`name`, `code`, `address`, `lease_started_on`, `rent`, `landlord_name`, `photos`). **Changed** |
| GET    | `/api/v1/members`                     | Logged in | —       | Members: current members only, `MemberPublicOut` (`id`, `name`, `role`, `joined_on`, `room`, `photo_url`). **Changed**          |
| GET    | `/api/v1/rooms`, `/api/v1/home/rules` | Logged in | —       | As for the owner and managers. **Changed**                                                                                      |
| GET    | `/api/v1/bill-categories`             | Logged in | —       | As for the owner and managers, with no phone when paid to the landlord. **Changed**                                             |
| GET    | `/api/v1/contacts/summary`            | —         | —       | Removed with the sidebar card. **Removed**                                                                                      |

### Group 12 — Rent changes, rent sharing and rooms

| Method | Path                                | Role           | Request                                                                                                                                             | Response                                                                                                                                                                                                                                     |
| ------ | ----------------------------------- | -------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| POST   | `/api/v1/home/rent-changes`         | Owner          | `{ amount, starts_on, reason }` (`starts_on` on the 1st)                                                                                            | 201 `HomeDetailsOut`. 400 a month not allowed (B83). 403, 422. **New**                                                                                                                                                                       |
| DELETE | `/api/v1/home/rent-changes/{month}` | Owner          | — (`month` is its 1st)                                                                                                                              | 200 `HomeDetailsOut` without it. 400 a rent already in force. 404 no rent from that month. 403. **New**                                                                                                                                      |
| GET    | `/api/v1/home`                      | Logged in      | —                                                                                                                                                   | Gains `rents` (`starts_on`, `amount`, `difference`, `reason`, `coming`), newest first; `rent` is the one in force; `area` goes. The owner's and managers' answer also gains `rent_change_months`, the months a change may start. **Changed** |
| PUT    | `/api/v1/home/rules`                | Owner          | `HomeRulesIn` gains optional `rent_basis_from` (`this_month`, `next_month`); left out, a planned way stays as it is and a new one starts this month | `HomeRulesOut` gains `rent_basis_change` or null. **Changed**                                                                                                                                                                                |
| PUT    | `/api/v1/members/{id}/room`         | Owner, manager | as before                                                                                                                                           | 400 names the earliest day; 400 for an owner who doesn't live there. **Changed**                                                                                                                                                             |
| GET    | `/api/v1/members`                   | Logged in      | —                                                                                                                                                   | The owner's and managers' answer gains `move_from`, the earliest day of a move (null: not living there). **Changed**                                                                                                                         |
| POST   | `/api/v1/auth/sign-up`              | None           | `address` instead of `area`                                                                                                                         | 201 `MeOut`. **Changed**                                                                                                                                                                                                                     |
| GET    | `/api/v1/me`, `/api/v1/me/homes`    | Logged in      | —                                                                                                                                                   | `address` instead of `area`. **Changed**                                                                                                                                                                                                     |

### Group 13 — Fewer requests, code timers and returning contacts

| Method | Path                                                         | Role           | Request                                                  | Response                                                                                               |
| ------ | ------------------------------------------------------------ | -------------- | -------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| POST   | `/api/v1/contacts`                                           | Owner, manager | `ContactIn` gains optional `photo_id` and `document_ids` | 201 `ContactOut`; nothing is saved when a file is refused. **Changed**                                 |
| POST   | `/api/v1/contacts/{id}/reactivate`                           | Owner, manager | —                                                        | 200 `ContactOut`. 400 still current. 403, 404. **New**                                                 |
| PUT    | `/api/v1/members/{id}/id-document`                           | Owner, manager | as before                                                | 200 `MemberOut`. **Changed**                                                                           |
| GET    | `/api/v1/members/{id}/id-document`, `/api/v1/me/id-document` | as before      | —                                                        | `IdDocumentOut` gains `front_url` and `back_url` (5-minute links) instead of the file ids. **Changed** |
| DELETE | `/api/v1/rooms/{id}`                                         | Owner, manager | —                                                        | 200 `RoomsOut` (the whole table). **Changed**                                                          |
| POST   | `/api/v1/auth/log-in`                                        | None           | as before                                                | 200: `me` for one home, or `homes` for several; the other is null. **Changed**                         |
| GET    | `/api/v1/me`                                                 | Logged in      | —                                                        | `other_homes` instead of `homes`; `membership` gains `id_document_type`. **Changed**                   |

### Group 15 — Room photos, a room's page and people

| Method | Path                                        | Role           | Request                                                                              | Response                                                                                                                                                                 |
| ------ | ------------------------------------------- | -------------- | ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| POST   | `/api/v1/rooms`                             | Owner, manager | `RoomIn` gains optional `photo_ids` (at most 5) and `people` (`membership_id`, `on`) | 201 `RoomsOut`; nothing is saved when a photo or a person is refused. 400, 403, 404, 409, 422. **Changed**                                                               |
| GET    | `/api/v1/rooms`                             | Logged in      | —                                                                                    | `RoomOut` has `photos` (`id`, `url`) instead of `photo_url`; each of its `people` gains `since` and `photo_url`; `RoomsOut` gains `room_photos_max`. **Changed**         |
| POST   | `/api/v1/rooms/{id}/photos`                 | Owner, manager | `{ attachment_ids }`                                                                 | 201 `RoomOut`. 400 over 5 photos. 403, 404, 422. **New**                                                                                                                 |
| DELETE | `/api/v1/rooms/{id}/photos/{attachment_id}` | Owner, manager | —                                                                                    | 200 `RoomOut`. 403, 404. **New**                                                                                                                                         |
| PUT    | `/api/v1/rooms/{id}/photo`                  | —              | —                                                                                    | Replaced by the two above. **Removed**                                                                                                                                   |
| POST   | `/api/v1/rooms/{id}/people`                 | Owner, manager | `{ membership_id, on }`                                                              | 201 `RoomsOut` (the whole table: someone may leave another room). 400 room full, already there, past member, not living there, a day not allowed. 403, 404, 422. **New** |

A photo already in use is 400, for the home's photos too (B122).

### Group 16 — Rooms by month, leaving a room, and who shares

| Method | Path                                        | Role           | Request                                          | Response                                                                                                                                                                                 |
| ------ | ------------------------------------------- | -------------- | ------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| PUT    | `/api/v1/members/{id}/room`                 | Owner, manager | `{ room_id \| null, starts_on }` (a month's 1st) | 200 `MemberOut`. 400 a month not allowed, room full, already there, past member, not living there. **Changed**                                                                           |
| POST   | `/api/v1/rooms/{id}/people`                 | Owner, manager | `{ membership_id, starts_on }`                   | 201 `RoomsOut`. Also keeps someone who was to leave. **Changed**                                                                                                                         |
| DELETE | `/api/v1/rooms/{id}/people/{membership_id}` | Owner, manager | `?starts_on=`, `&shares_rent=true` (owner)       | 200 `RoomsOut`. Cancels a plan to move in. 400 a month not allowed, or their old bed is taken. 403, 404, 422. **New**                                                                    |
| PUT    | `/api/v1/members/{id}/rent-share`           | Owner          | `{ shares_rent }`                                | 200 `MemberOut`, from this month. 400 for someone with a room. 403, 404, 422. **New**                                                                                                    |
| POST   | `/api/v1/rooms`                             | Owner, manager | `people` have `starts_on` instead of `on`        | as before. **Changed**                                                                                                                                                                   |
| GET    | `/api/v1/rooms`                             | Logged in      | —                                                | `RoomOut` gains `coming`; people gain `leaves_on`; `RoomsOut` gains `room_months` (this month and the next) and `sharers_without_room` (names); `members` counts who shares. **Changed** |
| GET    | `/api/v1/members`, `/api/v1/me`             | Logged in      | —                                                | `room` gains `leaves_on`; `MemberOut` gains `coming_room` and `shares_rent`; `move_from` is a month's 1st. **Changed**                                                                   |

### Group 18 — Changing a member where it is shown

| Method            | Path                                                                  | Role           | Request                                                                                 | Response                                                                                                                                                                                          |
| ----------------- | --------------------------------------------------------------------- | -------------- | --------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| PATCH             | `/api/v1/members/{id}`                                                | Owner, manager | `{ name, joined_on, phone, email }`, only what changes; `null` removes a phone or email | 200 `MemberOut`. 400 the last way to log in, or a past member's. 403 your own, the owner's by a manager, or someone in another home. 409 a name or a phone or email in use. 404, 422. **Changed** |
| POST, PUT, DELETE | `/api/v1/members/{id}/contact/code`, `/contact`, `/contact/{channel}` | —              | —                                                                                       | Replaced by the PATCH. **Removed**                                                                                                                                                                |
| GET               | `/api/v1/members`                                                     | Owner, manager | —                                                                                       | `contact_editable` is false for your own row. **Changed**                                                                                                                                         |

## Data model changes

The full schema and ER diagram are in [data-model.md](../data-model.md);
this is the delta agreed at Gate 0 on 23 Nov 2026, with group 7's on 25 Nov,
group 12's on 2 Dec, and groups 15 and 16's on 3 Dec.

| Table                            | Change                                                                                                                               | Group and migration            |
| -------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------ |
| `room`                           | New: name, beds, `archived_at`; `photo_id` in group 5                                                                                | 2 · `<rev>_rooms_and_rules.py` |
| `room_rent`                      | New: a room's rent from a month (`starts_on` on the 1st)                                                                             | 2                              |
| `room_assignment`                | New: who lives in which room, from and to a date                                                                                     | 2                              |
| `home_rules_version`             | New: deposit and notice months, rent split, rent gap policy, from a date                                                             | 2                              |
| `change_log`                     | Entity CHECK gains `room`, `room_assignment`, `home_rules_version` (group 2), `home`, `contact` (group 3), `bill_category` (group 4) | 2, 3, 4                        |
| `home`                           | Adds `address`, `lease_started_on`                                                                                                   | 3 · `<rev>_contacts.py`        |
| `home_rent`                      | New: the landlord's monthly rent from a month                                                                                        | 3                              |
| `contact`                        | New, with the one-active-landlord rule; `photo_id` in group 5                                                                        | 3                              |
| `contact_method`                 | New: a contact's phones and emails, one primary of each kind                                                                         | 3                              |
| `bill_category`                  | New; Household and Landlord rent added to every existing home                                                                        | 4 · `<rev>_bill_categories.py` |
| `attachment`                     | New                                                                                                                                  | 5 · `<rev>_files.py`           |
| `id_document`                    | New: one current per member                                                                                                          | 5                              |
| `contact_document`, `home_photo` | New link tables with `removed_at`                                                                                                    | 5                              |
| `membership`, `contact`, `room`  | Add `photo_id` FK `attachment`                                                                                                       | 5                              |
| `home_rules_version`             | Adds `rent_basis` (`by_room`, `equal`); existing rows `by_room` (agreed 25 Nov 2026)                                                 | 7 · `<rev>_rent_basis.py`      |
| `home_rent`                      | Adds `reason` (agreed 2 Dec 2026)                                                                                                    | 12 · `<rev>_rent_changes.py`   |
| `home_rent_basis`                | New: how rent is shared, from a month                                                                                                | 12                             |
| `home_rules_version`             | Drops `rent_basis`, moved to `home_rent_basis`                                                                                       | 12                             |
| `home`                           | Drops `area`, copied into an empty `address`                                                                                         | 12                             |
| `room_photo`                     | New: a room's photos, the same shape as `home_photo` (agreed 3 Dec 2026)                                                             | 15 · `<rev>_room_photos.py`    |
| `room`                           | Drops `photo_id`, moved to `room_photo`                                                                                              | 15                             |
| `expense_share`                  | New: a bill a member with no room shares, from a month (agreed 3 Dec 2026)                                                           | 16 · `<rev>_expense_share.py`  |

Phase 1c's data stays valid: existing homes get the two starting bills and
nothing else; members start in no room and "ID missing". Each downgrade
drops what its group added and restores the previous entity CHECK.

Groups 11, 13, 14, 17 and 18 change no tables; group 16 adds one and moves no data. Group 12's migration keeps each month's way
of sharing as it was: a home's first rules version becomes a row for its own
month; each later one a row for that month if it was saved on the 1st, else
for the next. The last save for a month wins. Its downgrade puts `rent_basis`
back on each version and an empty `area`; the area's text stays in `address`.

Group 15's migration makes each room's `photo_id` its first `room_photo`,
archived rooms included. Its downgrade puts the oldest current photo back in
`photo_id`.

Contested choices, agreed at Gate 0 (23 Nov 2026):

- **Rent rows from a month** (`room_rent`, `home_rent`), not a rent column:
  October's statement always uses October's rent (FR-51), and Phase 6's rent
  revisions only add a link column. Rejected: `room.rent` moved to rows
  later (a data migration and a late start to the history).
- **The landlord's rent in its own `home_rent`**, the same shape as
  `room_rent`, so a home-wide revision writes both the same way. Rejected:
  a column on `home_rules_version` (a rent change would make a rules
  version).
- **Each pays divides by the people in the room**, as BR-3, US-A1 and the
  edge case "rent per person recalculates from the new occupant count" say;
  beds are only a cap, and an empty room is a shortfall. Rejected: dividing
  by beds.
- **A rent edit corrects the current rent** while no month is closed, kept
  in `change_log`. Nothing has been billed, and dated changes with a preview
  are Phase 6. Rejected: a new row from next month on every edit (a setup
  typo would apply to this month).
- **No rules row until the first save**, then a version per date. The
  checklist can tell whether rules were chosen. Rejected: defaults at
  sign-up.
- **Who edits what:** the owner alone changes Home & landlord and Home rules
  ("Change home settings and rules"); the owner or a manager rooms and
  room assignments, contacts, and bills with their estimates (FR-02, FR-05,
  FR-100, FR-109). Rejected: the owner or a manager for everything.
- **How rent is shared is a rule** (`home_rules_version.rent_basis`, agreed
  25 Nov 2026): a month uses the version in force on its 1st, so it needs no
  date of its own. Rejected: a column on `home` (no history of the change),
  reusing `rent_split` (that shares a rent change, BR-19), and a separate
  "from" date (the version's date and the month's 1st are enough).
  _Replaced on 2 Dec 2026, next item._
- **How rent is shared has its own rows from a month** (`home_rent_basis`,
  agreed 2 Dec 2026), because the owner now chooses this month or next.
  Rejected: a "starts from" date on `home_rules_version` (two saves on one
  day update one row, so the earlier way would be lost).
- **A rent change's reason is on its `home_rent` row** (agreed 2 Dec 2026):
  the rent history reads one table. Rejected: reading it from `change_log`.
- **A room's photos are in their own `room_photo`** (agreed 3 Dec 2026), as
  every record with several files has its link table. Rejected: a `room_id` on
  `home_photo` (two things with different rules: only the owner changes the
  home's photos, managers change a room's too).
- **Who shares without a room is rows from a month** (`expense_share`, agreed
  3 Dec 2026): a member, a bill category (Landlord rent now, the others in
  Phase 6), from and to. No row: they don't share. Rejected: a yes or no on
  `membership` (rent only, and it would change past months).
- **No deposit and notice snapshot yet:** Phase 7 reads the
  `home_rules_version` in force on each join date, and adds a column only
  for re-applying rules to a member. Rejected: copying the months onto
  `membership` now.

## Decisions

| Decision                                                     | Choice                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        | Why                                                                                                                            |
| ------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| Scope                                                        | Rooms, rent and rules; Home & landlord and contacts; bill categories; files, ID documents and photos                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          | User's choice (23 Nov 2026)                                                                                                    |
| Starting balances, custom deals                              | Moved to Phase 6                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              | User's choice; they need `month`, `fund`, `entry` and `bill`, and are the records month close writes                           |
| Groups                                                       | Groundwork → rooms and home rules → Home & landlord and contacts → bill categories → files, ID documents and profile photos → contact, home and room files → how rent is shared → log-in codes → manual-check fixes → WarpDrive cache → Home settings in the sidebar → rent changes, rent sharing and rooms → fewer requests, code timers and returning contacts → Home & landlord as text → room photos, a room's page and people → rooms by month and who shares → a member's own page → changing a member where it is shown → verify (files split at group 5's sketch; rent sharing added 25 Nov 2026, log-in codes 26 Nov 2026, the fixes and the cache 28 Nov 2026, the next three 2 Dec 2026, the last five 3 Dec 2026) | User's choice: feature order, files last; each slice demoable early                                                            |
| Web data                                                     | WarpDrive cache as records (a handler reshapes the API's answers; a schema per record type); fresh 1 minute, kept 4 minutes (10 before group 13); emptied per home and on log out                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             | User's choice (28 Nov and 1 Dec 2026), for every phase; overrules Phase 0's "skip the cache"                                   |
| Merge bar                                                    | The usual gate, CI green, and `/security-review` of the branch                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                | User's choice; ID and landlord documents behind presigned links are the main risk                                              |
| Branch                                                       | `phase-2-home-setup` from `main` after Phase 1c was merged                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    | User merged Phase 1c first                                                                                                     |
| Location                                                     | Address text only, no Google Maps picker                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | User's choice; no API key, billing or third-party script now                                                                   |
| Removing rooms and bills                                     | A Remove link in the edit form, with a confirm dialog; archives                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | User's choice; an extra control agreed against the design                                                                      |
| Later-phase parts on screens                                 | Hidden, each listed in Screens with its phase                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | User's choice                                                                                                                  |
| Data model                                                   | The eight contested choices above                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             | Agreed at Gate 0                                                                                                               |
| History entities                                             | `change_log` gains `home`, `room`, `room_assignment`, `home_rules_version`, `contact`, `bill_category`; rent edits under `room` and `home`; a contact's methods, photo and documents under `contact`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          | Settled at Gate 0                                                                                                              |
| Removing a contact's phone                                   | Its `contact_method` row is deleted; the old value is in `change_log`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | Settled at Gate 0; the same as removing a person's phone in Phase 1c                                                           |
| Deactivating a member                                        | Ends their room stay on the same date; reactivating starts in no room                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | Settled at Gate 0; nobody inactive counts as an occupant                                                                       |
| Starting bills                                               | Household (Other) and Landlord rent (Rent) on every home, marked by `bill_category.starting`; neither removable                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | Settled at Gate 0; FR-05, and rent needs a category                                                                            |
| Split                                                        | From the group, not stored: rent By room, others Equal                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        | Settled at Gate 0; other split methods are after the MVP                                                                       |
| The landlord                                                 | One landlord contact, edited on Home & landlord, never "Mark as left" here                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    | Settled at Gate 0; a new lease is out of scope                                                                                 |
| Paid to a contact who left                                   | Kept on the bill, shown "(left)", until changed; choosing one requires an active contact                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | Settled at Gate 0; the "cook leaves mid-month" edge case                                                                       |
| Files                                                        | Images (JPEG, PNG, WebP) up to 5 MB; PDF up to 10 MB for contact documents; ID and contact documents with SSE-KMS (MinIO's built-in key locally)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              | Settled at Gate 0                                                                                                              |
| Unfinished uploads                                           | A clean-up command now; scheduled with the background jobs decision (Phase 9)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | Settled at Gate 0; keeps that Deferred decision open                                                                           |
| ID documents                                                 | Added by the owner or a manager; back image optional for a passport; the member views their own                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | Settled at Gate 0; FR-60, FR-61, roadmap                                                                                       |
| Contact phones                                               | E.164 with `phonenumbers` (Bangladesh by default), shown in national form                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     | Settled at the spec; the same rules as log-in phones                                                                           |
| Members on Contacts                                          | The same page, read-only, names, kinds and phones of current non-landlord contacts                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | Settled at the spec; FR-112 and the design's own note                                                                          |
| Modules                                                      | `homes` (rooms, rules, Home & landlord), new `contacts`, `bills` and `files` modules; ID documents and photos in `accounts`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | Settled at the spec; follows the module list in tech-stack.md                                                                  |
| Home settings navigation                                     | Every Home settings page is a link in the sidebar, under a heading; no hub, no Sections list, no Contacts card                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                | User's choice (2 Dec 2026): each is already a page of its own. Rejected: tabs on one Home settings page, and the design's hub  |
| What members see                                             | All six pages read-only, without private details (listed under Features)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | User's choice (2 Dec 2026); changes "Members don't get Home settings". Rejected: showing members everyone's phones             |
| The landlord raises the rent                                 | Change rent with a month and a reason now; sharing it between members in Phase 6                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              | User's choice (2 Dec 2026). Rejected: waiting for Phase 6 (an edit hid the old rent)                                           |
| When a new way of sharing starts                             | This month (chosen at first) or next month                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    | User's choice (2 Dec 2026); replaces "always the next 1st"                                                                     |
| Area and address                                             | One address                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | User's choice (2 Dec 2026); the area from sign-up was never shown in Home settings                                             |
| A contact who comes back                                     | Their end date is removed; the old one stays in history                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       | User's choice (2 Dec 2026). Rejected: a row per working period, as members have                                                |
| A room's details                                             | A page of its own, opened from the row                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        | User's choice (3 Dec 2026). Rejected: a popup (photos, people and a form don't fit one on a phone, and Back wouldn't close it) |
| Joining a room                                               | From this month or the next, not a day                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        | User's choice (3 Dec 2026): rent is for the full month. Replaces "any day up to today"                                         |
| A member's phone or email, changed by the owner or a manager | No code; your own still needs one, on My profile                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              | User's choice (3 Dec 2026). Replaces Phase 1c's code for both                                                                  |
| Members with no room                                         | Share nothing unless the owner includes them                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  | User's choice (3 Dec 2026). Replaces "everyone who lives in the home" under Everyone equally                                   |
| New dependency                                               | An S3 client (`boto3`) and a MinIO service in `compose.yaml`, asked for at group 1                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | Files are stored in a private S3 bucket (decided Phase 1)                                                                      |

## Constraints

- Follow [tech-stack.md → Project conventions](../tech-stack.md#project-conventions):
  `CoreRouter` only, `set_response_message` on every endpoint, business
  rules in `service.py`, roles checked in the router, config only through
  `app.core.config.settings`.
- Fetch current docs with `ctx7` for every library this phase touches, at the
  installed version, before coding: FastAPI, Pydantic (decimal fields),
  SQLModel and SQLAlchemy (partial unique indexes, `numeric`), Alembic
  (adding values to a CHECK, data migrations that insert rows), boto3
  (`generate_presigned_post` with conditions, `generate_presigned_url`,
  `head_object`, SSE-KMS), MinIO (built-in KMS key, bucket policy),
  `phonenumbers`, Ember (nested routes under `authenticated`), WarpDrive
  (request builders), MSW, Playwright (file uploads).
- Every behaviour is built test-first, as in [testing.md](../testing.md).
- The schema follows [data-model.md](../data-model.md); a change to it is
  agreed with the user first.
- Money is `Decimal`, never float (rent and estimates are `numeric(12,2)`),
  and every change is one database transaction with its `change_log` rows.
- Every query is scoped to the current home, and roles are checked in the
  router; a file is reachable only through its home's records.
- Nothing is erased: rooms and bills are archived, contacts end, ID
  documents are replaced, documents and photos are unlinked, and every
  change is in `change_log`.
- `api/openapi.json` is exported and the web types regenerated
  (`make api-types`) after any endpoint change; the mobile client comes with
  the first `[mobile]` phase.
- Config comes from env vars, with `.env.example` updated (the S3 endpoint,
  bucket, keys and KMS key) and no secrets committed.
- Alembic migrations apply cleanly to Phase 1c's database.
- No dependency beyond the S3 client is expected; anything else is asked
  first.
