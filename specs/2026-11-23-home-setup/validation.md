# Phase 2 — Home Setup: Validation

Setup from a clean checkout: `cp .env.example .env`, `docker compose up -d`
(now with MinIO), `cd backend && uv sync && uv run alembic upgrade head`,
`cd web && pnpm install --frozen-lockfile`. `alembic upgrade head` must
apply this phase's migrations cleanly to a Phase 1c database that has homes,
members, a past member and a person in two homes in it.

## Behaviours

**Gate 1** of [testing-workflow.md](../testing-workflow.md#spec-time-feature-spec). Money
against the October 2026 spreadsheet doesn't apply yet: rent and estimates
are stored, not charged (Phase 6). The one money figure, Each pays, is
checked against the October sheet's rooms (Room A ৳6,670 for one person,
Room B ৳7,775 for two → ৳3,887.50 each). Phase 1, 1b and 1c behaviours
still hold.

### Rooms

- B1 — The owner or a manager adds a room with a name, its rent and its
  beds; Rooms lists each room with the people in it, its rent and what each
  person pays (rent ÷ people in it, ৳7,775 for two → ৳3,887.50). [backend]
  [web]
- B2 — Room names are unique in a home, ignoring case: "There's already a
  room called Room B." [backend] [web]
- B3 — A room needs at least 1 bed and a rent of ৳0 or more; anything else
  is refused with a clear message (422). [backend] [web]
- B4 — The owner or a manager edits a room's name, rent and beds; a rent
  edit corrects the room's current rent, and the old value is kept in
  history. [backend] [web]
- B5 — The owner or a manager removes a room nobody is in; it leaves the
  list and stays on record. A room with people in it can't be removed:
  "Move its people to another room first." [backend] [web]
- B6 — A member is put in a room when they are added, or from the Edit tab,
  which also moves them from a chosen date; the members list and the
  member's own My profile show their room. [backend] [web]
- B7 — A room can't hold more people than its beds ("Room B is full: 2
  beds."), and its beds can't be set below the people already in it.
  [backend] [web]
- B8 — A member is in one room at a time: a move ends the old room from the
  move date, and the history keeps both. [backend]
- B9 — Deactivating a member takes them out of their room from the same
  date; a reactivated member is in no room until one is chosen. [backend]
  [web]
- B10 — A member can't add, change or remove rooms or move anyone (403),
  and doesn't see Rooms. [backend] [web] _(B82: they see Rooms, read-only)_
- B11 — Another home's room or member can't be seen, changed or used for a
  room, and the answer doesn't reveal they exist (404). [backend]

### Home rules

- B12 — The owner sets the deposit months, the notice months, the default
  way to share a landlord's rent change and who covers a rent gap; Home
  settings shows them. [backend] [web]
- B13 — Each save keeps the earlier rules with the date they applied from;
  two saves on the same day keep one version. [backend]
- B14 — Deposit and notice months are whole numbers from 0 to 12; anything
  else is refused with a clear message (422). [backend] [web]
- B15 — Only the owner changes the home rules: a manager sees them
  read-only, and a manager's or member's change is refused (403). [backend]
  [web]
- B16 — The setup checklist ticks "Add rooms and rent" once the home has a
  room, "Set home rules" once the rules are saved, and "Add bills" once it
  has a bill besides Household and Landlord rent; each step opens its page.
  [backend] [web]

### Home & landlord

- B17 — The owner changes the home's name, address, lease start and the
  landlord's monthly rent; a rent change corrects the current rent and is
  kept in history. [backend] [web]
- B18 — The owner adds the landlord with a name, start date, phones and
  emails, and edits them later on Home & landlord; a home has one active
  landlord. [backend] [web]
- B19 — Rooms and Home & landlord compare the rooms' total rent with the
  landlord's: "৳1,200 short of landlord", "৳300 over landlord" or "Matches
  the landlord's rent". [backend] [web]
- B20 — Only the owner changes Home & landlord: a manager sees it
  read-only, and a manager's or member's change is refused (403). [backend]
  [web]

### Contacts

- B21 — The owner or a manager adds a contact with a kind, name and start
  date, any number of phones and emails each with an optional label, an
  account or customer ID and a note. [backend] [web]
- B22 — A contact has one primary phone and one primary email; the first of
  each is primary unless another is chosen, and two primaries are refused.
  [backend] [web]
- B23 — A contact's phones and emails are checked like log-ins: a phone in
  the wrong form or an email that isn't one is refused with a clear message
  (422). [backend] [web]
- B24 — The owner or a manager edits a contact, and every change is kept in
  history; the landlord is changed only by the owner, on Home & landlord.
  [backend] [web]
- B25 — The owner or a manager marks a contact as left with an end date (not
  before their start): they move to Past contacts with all their details
  and are never deleted. [backend] [web]
- B26 — Every member sees the names, kinds and phones of current contacts
  other than the landlord, and nothing else: no landlord, emails, account
  IDs, notes, documents or past contacts. [backend] [web]
- B27 — A member can't add, change or end a contact (403). [backend] [web]
- B28 — Another home's contact can't be seen or changed, and the answer
  doesn't reveal it exists (404). [backend]
- B29 — The sidebar's Contacts card names the current cook and internet
  provider and how many contacts are past ("Cook Rahima · Internet SpeedNet
  · 1 past"; members don't see the past count). [web] _(removed by B77)_

### Bills & categories

- B30 — Every home has the Household and Landlord rent bills, new homes
  from sign-up and existing homes from this phase; neither can be removed.
  [backend] [web]
- B31 — The owner or a manager adds a bill with a name, a group (prepaid,
  postpaid, rent, other), an optional estimate every month and an optional
  Paid to contact; the list shows the split from the group (By room for
  rent, Equal otherwise), the estimate or "Actual only", and the contact's
  name and primary phone. [backend] [web]
- B32 — Bill names are unique in a home, ignoring case: "There's already a
  bill called Cook." [backend] [web]
- B33 — An estimate is ৳0 or more; a negative one is refused (422), and
  clearing it means "Actual only". [backend] [web]
- B34 — Paid to must be a current contact of this home; a contact marked as
  left stays on their bills, shown "(left)", until the bill is changed.
  [backend] [web]
- B35 — The owner or a manager edits or removes a bill; a removed bill
  leaves the list and stays on record, and every change, estimates
  included, is kept in history with who, when and the old and new value.
  [backend] [web]
- B36 — A member can't see or change bills (403), and another home's bill or
  contact can't be used (404). [backend] [web] _(B82: they see them,
  read-only)_

### Files, ID documents and photos

- B37 — An upload is accepted only in the types and sizes its purpose
  allows (images up to 5 MB; PDF up to 10 MB for contact documents), and
  only from someone allowed to make that kind of upload; anything else is
  refused before the file is sent. [backend] [web]
- B38 — A file is never public: it can be viewed only through a link that
  ends after about 5 minutes, given only to someone allowed to see it.
  [backend]
- B39 — A record accepts only a finished upload of the same home and the
  right purpose; an unfinished upload, one whose size or type differs from
  what was asked, or another home's file is refused. [backend]
- B40 — The owner or a manager adds a member's ID document (type, number,
  front and back; the back is optional for a passport) on Add a member or
  from the Edit tab; the members list shows "NID ✓" or "ID missing".
  [backend] [web]
- B41 — Replacing an ID document keeps the old one in history; a member has
  one current ID document. [backend] [web]
- B42 — Only the owner and managers see ID document images, past members'
  included; a member sees only their own, on My profile, and anyone else's
  is refused (403). [backend] [web]
- B43 — ID documents and contact documents are stored encrypted. [backend]
- B44 — A member sets their own profile photo at the first log-in check or
  on My profile, and the owner or a manager can set it from the Edit tab;
  it is shown instead of their initials. [backend] [web]
- B45 — The owner or a manager adds a contact's photo and documents (the
  owner, for the landlord's lease and NID); documents are seen only by the
  owner and managers. [backend] [web]
- B46 — The owner adds home photos on Home & landlord, and the owner or a
  manager adds one photo per room. [backend] [web] _(B114: several per room)_
- B47 — Removing a document or photo takes it off its record and keeps it in
  history. [backend] [web]
- B48 — Uploads left unfinished for 24 hours are removed by the clean-up
  command, and finished ones are never touched. [backend]

### How rent is shared

Added on 25 Nov 2026, after group 6, at the user's request (Gate 1 approved
the same day).

- B49 — The owner chooses how rent is shared in the home rules: By room
  (room rent ÷ the people in it) or Everyone equally; rules saved before
  this choice existed keep By room. [backend] [web]
- B50 — Under Everyone equally, each member living in the home (an open
  stay, so not an owner who only runs it) pays the landlord's rent ÷ those
  members, to the paisa (৳15,645 for 4 → ৳3,911.25);
  Rooms shows it, with no room rent, rent total or gap, and "—" with a link
  to Home & landlord while the landlord's rent isn't set. [backend] [web]
- B51 — A change of how rent is shared applies from the next 1st: until
  then Rooms shows the current way, with "From 1 Dec 2026, rent is shared
  equally."; a home's first saved rules apply at once. [backend] [web] _(replaced by
  B86)_
- B52 — Under Everyone equally, the home rules hide "When the landlord
  changes rent" and "If members pay less than the landlord", and keep their
  saved values. [web]
- B53 — Under Everyone equally, a room is added without a rent (kept as
  ৳0), and editing a room neither shows nor changes its rent. [backend]
  [web]

### Log-in codes

Added on 26 Nov 2026 at the user's request, after group 7 (Gate 1 approved
the same day). Changes Phase 1's B11 and Phase 1c's resend rule.

- B54 — Log in starts with only Phone or email and Send code; once a code is
  sent it shows "Sent to 01711-234567 · Change", the 6-digit code box, Log
  in and Resend code. [web]
- B55 — Resend code sends a new code at any time, with no wait, up to 5 an
  hour; the new code works for 5 minutes from then, the old one stops
  working, and the page says "New code sent to …". [backend] [web]
- B56 — Create home uses the same code step: its fields with Send code, then
  "Sent to … · Change", the code box, Create home and Resend code; on success
  the owner is logged in and on Home. [web]

### Fixes from the manual check

Added on 28 Nov 2026 from the user's manual check of groups 1–8 (Gate 1
approved the same day). The WarpDrive cache that removes reloads after a
save is group 10.

- B57 — After adding a member, the Add member form is empty and ready for
  the next one. [web]
- B58 — Changing a member's room starts the move date on the earliest day
  allowed (today, or the day their stay or current room began if later);
  an earlier date is refused with that earliest date named. [backend]
  [web] _(backend: the room carries its `since` date, found at the sketch;
  replaced by B88)_
- B59 — On a member's Edit tab, the owner and managers see the ID document
  type and can View its front and back. [web]
- B60 — Save on Home & landlord, a room, a contact and a bill stays off
  until something changes; Home & landlord sends only the changed fields,
  and the landlord only when it changed. [web]
- B61 — The room, member, contact and bill forms check required fields and
  number formats before sending, with the message under the field; the API
  stays the final check. [web]
- B62 — On Home & landlord, before the landlord is saved, the documents area
  says "Save the landlord to add documents". [web]
- B63 — Adding or editing a room answers with the whole rooms table (each
  pays, total, gap). [backend] [web]
- B64 — `GET /contacts/summary` fills the sidebar card in one request:
  current kinds and names, and the past count for the owner and managers.
  [backend] [web] _(removed by B77)_
- B65 — `/me` says whether the setup checklist is finished; Home stops
  asking for the checklist once it is. [backend] [web]
- B66 — Attaching an uploaded file checks it arrived, so there is no
  separate finish step: 3 requests per file. [backend] [web]
- B67 — Rooms has a Beds column. [web]
- B68 — Contacts has Current and Past tabs; Past loads only when opened, for
  the owner and managers. [web]
- B69 — The setup checklist has "Add the landlord and rent", done once the
  landlord's rent is set, opening Home & landlord. [backend] [web]

### WarpDrive cache

Added on 1 Dec 2026 (Gate 1 approved the same day): the web uses
WarpDrive's cache, as records, and keeps requests to a minimum. The API is
unchanged; the web reshapes its answers into records.

- B70 — What the web reads stays in WarpDrive's cache as records: opening a
  screen again in the same tab and home makes no request while the data is
  fresh. Pickers use the cache too (rooms on Members, current contacts on
  Bills). [web]
- B71 — Cached data is fresh for 1 minute; after that a screen shows it at
  once and reads it again in the background; after 10 minutes it waits for
  a new read. [web] _(B100: the 10 minutes become 4)_
- B72 — A save updates the cache from its own reply: every screen showing
  that record shows the change, and no list is read again. Adding or
  removing updates the lists that hold it; lists a reply can't cover (a
  member's room move changes how full rooms are) are marked stale and read
  again only when next shown. [web] _(made true for lists older than a
  minute by B91)_
- B73 — Switching home in a tab empties that tab's cache: nothing from one
  home ever shows in another. [web]
- B74 — Log out and a session ending (401) empty the cache; so does a 403
  because the person left the home or their role changed. [web]
- B75 — Never cached: log-in and codes, uploads, file view links (they
  expire in 10 minutes), `/me` (read on purpose for what is true now), and
  the setup checklist (nearly every setup save changes it; Home stops
  asking once setup is done, B65). [web] _(`/me` and the checklist added at
  the sketch, 1 Dec 2026)_ _(changed
  3 Dec 2026, from the user's check: `/me` follows B71 too. My profile makes
  no request while it is under a minute old, and what you change on your own
  row on Members shows in the app at once)_
- B76 — Tests count requests: opening a screen makes at most one request
  per kind of data it shows, and none when cached; a save makes one; an
  unchanged form makes none. [web]

### Home settings in the sidebar

Added on 2 Dec 2026, group 11, from the user's manual check of groups 1–10.
Gate 1 for B77–B100 approved the same day.

- B77 — The sidebar lists Home, then under a "Home settings" heading Home &
  landlord, Rooms, Members, Home rules, Bills and Contacts, each opening its
  own page. There is no Home settings hub, no Sections list beside the pages
  and no Contacts card. [web]
- B78 — On a phone, choosing a page closes the menu; on a short screen the
  sidebar scrolls, so Log out can be reached. [web]
- B79 — Every member opens the same six pages read-only: no button that adds,
  changes or removes anything, and any such change is still refused (403).
  [backend] [web]
- B80 — On Members, a member sees the current members' names, photos, roles,
  rooms and join dates; no phones, emails, ID documents or past members.
  [backend] [web]
- B81 — On Home & landlord, a member sees the home's name, Home ID, address,
  photos, lease start and monthly rent, and the landlord's name; no landlord
  phones, emails, photo or documents. [backend] [web]
- B82 — A member sees Rooms, Home rules and Bills as the owner does; a bill's
  Paid to shows the contact's phone, except the landlord and a contact who
  left, who are shown by name only. [backend] [web] _(a contact who left:
  agreed at the sketch)_

### Rent changes, rent sharing and rooms

Added on 2 Dec 2026, group 12, from the same manual check.

- B83 — The owner changes the landlord's rent from a month, with the new
  rent and a reason. The month is after the one the current rent began in,
  from this month up to 12 months ahead; any other is refused (400), and an
  empty reason or a negative rent too (422). [backend] [web]
- B84 — Home & landlord lists the landlord's rents, newest first, each with
  its month, the difference from the one before and the reason ("৳21,000
  from Jan 2027 · +৳1,000 · Yearly increase"); one still to come says
  "Starts Jan 2027". [backend] [web]
- B85 — Each month uses the rent in force: until a new rent starts, Rooms,
  the gap and the equal share use the current one. Changing the rent again
  for the same coming month replaces that change; Monthly rent still
  corrects the current rent in place. [backend] [web]
- B86 — When the owner changes how rent is shared, they choose "From this
  month" (chosen at first) or "From next month". From this month changes
  Rooms at once and drops a change still waiting; from next month, Rooms and
  Home rules say "From 1 Jan 2027, rent is shared by room." [backend] [web]
- B87 — Saving other rules never changes how rent is shared or when a change
  starts, even when the rules are saved several times on one day. [backend]
- B88 — A member is put in, or moved to, a room with a free bed from any day
  since their current stay and their current room began, up to today; when
  their stay starts later (reactivated from tomorrow), from that day. The
  date box starts on today, or that later day; an earlier day is refused
  with the earliest one named. Rent is for the full month (no pro-rating).
  [backend] [web]
- B89 — An owner who doesn't live in the home can't be put in a room: "They
  don't live in this home." (400), and their Edit tab has no Room. [backend]
  [web]
- B90 — Create home asks for an optional Address instead of an area; it shows
  on Home & landlord and on Choose a home. An existing home's area becomes
  its address when it has none. [backend] [web]
- B101 — The owner removes a landlord rent change that hasn't started yet,
  after a confirm; the old values are kept in history. The current rent and
  past ones can't be removed. [backend] [web] _(added at the sketch, 2 Dec 2026)_

### Fewer requests, code timers and returning contacts

Added on 2 Dec 2026, group 13, from the same manual check.

- B91 — A save makes one request and no list is read after it, however long
  ago the list was read: adding, moving, deactivating or reactivating a
  member, removing a room, the landlord's photo and documents, contacts and
  bills. The Room select's "(full)" follows the saved member at once; Rooms
  itself is read when next opened. [backend] [web]
- B92 — A contact is added with its photo and documents in one save; if a
  file is refused, the contact isn't added. (Each file picked still goes to
  the storage first: one request to start it, one to send it.) [backend]
  [web]
- B93 — Saving a member's ID document shows its type ("NID ✓") in the
  members list at once. [backend] [web]
- B94 — View opens an ID's front and back with one request, and neither My
  profile nor the Edit tab reads the ID document before View. [backend]
  [web]
- B95 — Editing a room, member, contact or bill sends only the changed
  fields; Save on My profile's name, a member's details and the saved home
  rules stays off until something changes. A home with no rules yet can save
  them as they are shown. [web]
- B96 — Nothing is sent twice at log-in: a person in one home gets `me`, a
  person in several gets their homes to choose from, and `me` lists only
  their other homes. [backend] [web]
- B97 — Once a code is sent, Log in, Create home, and changing a phone or
  email on My profile and Members show "Code expires in 4:59" counting down;
  sending a new code starts it again from 5:00, and Change (or going back)
  removes it. [web]
- B98 — At 0:00 it says "This code expired. Send a new one." and the code
  can't be submitted until a new one is sent. The time left is right after
  the tab was in the background. [web]
- B99 — The owner or a manager brings a past contact back with "Working
  again": they are under Current with their details, bills and first start
  date, and the end date is kept in history. A member can't (403); a contact
  who is still current is refused (400). [backend] [web]
- B100 — A photo never shows from a link that has ended: what the web keeps
  is read again before its 5-minute links end. [web]

### Home & landlord as text, and only real changes saved

Added on 3 Dec 2026, group 14, from the user's check after group 13.

- B102 — Home & landlord opens as text in two cards, The home and Landlord.
  The owner's Edit turns that card into a form with its values, one card at a
  time; Cancel drops what was typed. A manager sees the same text with no
  buttons. [web]
- B103 — Each card saves only its own record, in one request with no read
  after it, and shows the answer as text. The home and the landlord need a
  name. A new or changed landlord shows on Contacts at once, and Bills is read
  when next opened. [web]
- B104 — A changed home name shows in the sidebar and on Home at once, with no
  request; Rooms is read again only after the rent changed. [web]
- B105 — When the owner sets or corrects the lease start, the landlord's start
  date becomes it, kept in the history; clearing the lease start leaves it.
  Contacts shows the new date at once. [backend] [web]
- B106 — A field counts as changed only when its value is different: spaces at
  the start or end, or doubled in the middle, don't count; nor do spaces and
  dashes in a phone, nor `15645.00` for `15645`. With nothing really changed,
  Save stays off, a log-in phone or email offers no code, and nothing is
  sent. [web]
- B107 — On Home & landlord's cards, without Edit, the owner changes the
  landlord's photo (B111) or sets one with "+ Photo", and adds home photos with
  the "+" tile. A manager and a member only see them. [web]
- B108 — The owner picks one or several home photos at once: they are saved
  together in one request, in the order picked. A file that can't be used is
  named with why, and the others are still saved. [backend] [web]
- B109 — A home has at most 5 photos, not counting removed ones; a save that
  would pass 5 is refused (400) and none of its photos are saved. The owner
  sees "Home photos · 3 of 5"; at 5 the "+" tile goes. Picking more than fit
  uploads nothing and says how many can be added. [backend] [web]
- B110 — Each home photo on the card has a × at its top right corner, for the
  owner only: it asks first, then removes the photo in one request, and the
  count and the "+" tile follow. Cancel removes nothing; a refusal is said in
  the dialog. Edit has no photos. [web]
- B111 — On Home & landlord, clicking a home photo or the landlord's opens it
  full size in a popup, for everyone who sees it. The owner's popup of the
  landlord's photo has Change photo. A photo whose link has ended is read again
  first. [web]
- B112 — The owner adds one or several of the landlord's documents on the card,
  saved together in one request (all or none); on Contacts, the owner and
  managers do the same for a contact. A file that can't be used is named with
  why, and the others are still saved. [backend] [web]
- B113 — The owner removes a landlord's document on the card, after a confirm.
  The landlord's Edit has only the name, phones and emails. [web]

### Room photos, a room's page and people

Added on 3 Dec 2026, group 15, from the user's check of Rooms.

- B114 — A room has several photos, at most 5, not counting removed ones. The
  owner or a manager adds one or several in one save, in the order picked, all
  or none, and removes one; both are kept in history. A save that would pass 5
  is refused (400). A room's photo from before this is kept. A member can't
  (403); another home's room is 404. [backend] _(replaces B46's one photo per
  room)_
- B115 — On Edit and on the room's page, the owner or a manager adds photos with
  the "+" tile, without Save: "Room photos · 3 of 5", no tile at 5, and a × that
  asks first. Clicking a photo opens it full size, for everyone; a photo whose
  link has ended is read again first. A member only looks. [web]
- B116 — Photos picked in "Add a room" show there, and each can be taken off
  again; they are saved with the room in its one request. If a file is refused,
  no room is added. [backend] [web]
- B117 — Clicking a room's row opens its page, for every member: its beds and how
  many are free, its rent (only By room), what each pays, its photos, and who
  lives there with their photo and since when. It makes no request while Rooms
  is fresh, opens from its own address, and goes back to Rooms. A room that is
  gone shows Rooms instead. [backend] [web]
- B118 — On the room's page, the owner's or a manager's Edit turns the room's
  facts into the form (name, rent, beds): one request, nothing sent when nothing
  really changed, and Cancel drops what was typed. Remove room, after its
  confirm, goes back to Rooms. [web]
- B119 — From Edit and the room's page, the owner or a manager puts someone
  living in the home in the room, from a date, by the rules of B7, B88 and B89;
  someone from another room moves. It is one request that answers the whole
  rooms table; Members and My profile show the new room with no request. A room
  with no free bed says so and offers no one. A member can't (403); another
  home's room or member is 404. [backend] [web]
- B120 — From the same places, "New person" opens the Add a member form with this
  room chosen; once added, the room shows them. [web]
- B121 — "Add a room" also takes people living in the home, each with their date,
  saved with the room in its one request. If one is refused (more people than
  beds, a day not allowed), no room is added and nobody moves. [backend] [web]
- B122 — A photo already added to the home or a room can't be added again: "That
  photo is already in use; upload it again." (400), as a contact's document
  already says. [backend] _(found while planning: for a home photo it was a
  server error; the web never sends one twice)_

### Rooms by month, leaving a room, and who shares

Added on 3 Dec 2026, group 16, from the user's check after group 15. The rules
of B58 and B88 (any day from an earlier one up to today) are replaced.

- B123 — A room is joined or left from a month: this month (chosen at first) or
  the next. Any other month is refused: "Choose December 2026 or January 2027."
  (400). Someone whose stay in the home starts next month has only that month;
  one whose stay starts later can't have a room yet. A new member's room starts
  in their first month, or this month when they joined before it; their join
  date stays. Rooms, Members and My profile say the month ("since Dec 2026").
  Room stays saved before keep their dates. [backend] [web]
- B124 — A room from next month is a plan: until then the person lives in, and
  shares, the room they have now, and the new room shows them as "from Jan
  2027". On the 1st it changes by itself. Choosing again replaces the plan.
  Nobody is in two rooms in one month. [backend] [web]
- B125 — A room's beds hold everyone who lives there and everyone with a plan to:
  a month is offered only while a bed is free from it on ("Room B is full: 2
  beds."). Beds can't be set below them, and a room with a plan can't be
  removed. [backend] [web]
- B126 — On the room's page and in Edit, the owner or a manager removes someone
  from the room, from this month or the next, after a confirm: they stay a
  member, in no room, and the people left share the room's rent. Someone
  leaving next month shows "until the end of Dec 2026", with Keep. Removing someone with a
  plan to move in cancels the plan, and they stay where they are. One request,
  answering the whole table; Members and My profile follow. A member can't
  (403); someone who isn't in the room is 404. [backend] [web]
- B127 — A member in no room shares nothing by default. Under Everyone equally
  the landlord's rent ÷ the members with a room this month; with nobody in a
  room it shows "—", "Nobody has a room yet." [backend] [web]
- B128 — Under Everyone equally, the owner includes a member with no room in the
  rent: "Shares the rent", when removing them from a room, or on Members → Edit.
  Rooms names them. It ends when they get a room or leave the home. Only the
  owner can (403 for a manager). By room it isn't offered: a room's rent is
  shared by the people in it. [backend] [web]

### A member's own page

Added on 3 Dec 2026, group 17, from the user's check of Members.

- B129 — Members shows only the list. "+ Add a member" opens the form beside it;
  Cancel closes it, and it closes once someone is added. [web]
- B130 — Clicking a member's row opens their page (`/members/{id}`), past members
  too: photo, phone, email, join date, room (linked) and any plan, role, status
  and ID, with the buttons the viewer may use (Edit, Make manager, Deactivate,
  Reactivate). Another member sees only the photo, name, role, room and join
  date, with no button that changes anything. It makes no request while
  Members is fresh, also from its own address after the one read; someone who
  isn't listed shows Members. The photo opens full size, from a link that works.
  [web]
- B131 — Edit, in the table or on the page, opens the one edit form on their page
  (`/members/{id}/edit`). A save shows their details; a phone or email change
  keeps the form open; Cancel drops what was typed. Someone who may not edit
  them sees the details. [web]

### Changing a member where it is shown

Added on 3 Dec 2026, group 18, from the user's check of a member's page.

- B132 — On a member's page, Edit turns the Member card into a form in place, with
  name, joined on, phone and email. One Save sends only what changed, in one
  request; Cancel drops what was typed and shows the details. There is no edit
  address: Edit in the table opens the page with the form open. _(replaces B131)_
  [web]
- B133 — The owner or a manager changes, adds or removes a member's phone or email
  with no code, together with the name and join date or not at all. An emptied
  one is removed, but not the last: "They need a phone or an email to log in."
  (400). One someone else logs in with is 409. The member is told on the old and
  the new, their sessions end when one is replaced or removed, and the history
  keeps it. _(changes Phase 1c's B2, B3 and B6: they needed a code)_ [backend]
  [web]
- B134 — Not this way: your own phone and email (403, "Change yours on My profile.",
  where the code stays for everyone), those of someone also in another home
  (403), of the owner by a manager (403), or of a past member (400). Edit shows
  them as text with why. [backend] [web]
- B135 — On the details, whoever may edit a member changes their photo by clicking
  it (Change photo and Remove in the popup; with no photo, the circle adds one),
  their room with Change room and their ID with Change ID or Add ID, each in a
  popup and one request. Others only look. The owner's Shares the rent is under
  the room. [web]

### Rooms read only when needed

Added on 3 Dec 2026, group 19, from the user's check of the requests.

- B136 — Opening Members or a member's page reads no rooms. Change room and "+ Add
  a member" read them when pressed, by the cache's rule (no request while fresh),
  and open once they are there. Shares the rent is in the Change room popup, by
  B128's rules. [web]

### Contacts read only for a bill's form

Added on 4 Dec 2026, group 20, from the user's check of the requests.

- B137 — Opening Bills reads no contacts. "+ Add a bill" and Edit read the current
  ones when pressed, by the cache's rule (no request while fresh), and open once
  they are there. [web]

### A contact's own page

Added on 4 Dec 2026, group 21, from the user's check of Contacts.

- B138 — "+ Add a contact", at the top right of the table, opens the form in a
  popup, with its photo and documents; Cancel closes it, and it closes once the
  contact is added. "+ Add a member" opens in a popup too. [web]
- B139 — Clicking a contact's row opens their page (`/contacts/{id}`), past ones
  too, from its own address as well; someone who isn't there shows Contacts. The
  owner and managers see the photo, kind, since (or from and to), account ID,
  phones and emails, note, bills paid to them and documents. Another member sees
  only the photo, name, kind and phones, and nothing to change. The landlord's is
  only to look at, with a link to Home & landlord; a past contact's has Working
  again and nothing else. Opening a current one makes no request while its photo
  links work; a past one follows the cache's rule. [web]
- B140 — On the page the owner or a manager changes the photo by clicking it (Change
  photo, Remove), adds one or several documents and removes one after a confirm,
  each in one request. Edit, in the table too, opens the form in place, with only
  what is typed: name, kind, started, account ID, phones and emails, note. One
  Save sends only what changed; Cancel shows the details. [web]

### Popups

Added on 5 Dec 2026, group 22, from the user's check.

- B141 — Every popup has a × at its top right that closes it without saving, as
  Esc and its Cancel or Close do. [web]
- B142 — "+ Add a bill" and "+ Add a room", at the top right of their table, open
  the form in a popup; it closes once saved. Edit stays under the table. [web]

### My profile as a page

Added on 6 Dec 2026, group 24, from the user's check.

- B143 — My profile shows your details as text: your photo, name and the line
  under it, Phone and Email ("Not added yet" when there is none), and your
  ID. **Edit** changes only your name, in place: Save stays off until it
  changes, saving or **Cancel** goes back to the details. [web]
- B144 — Your photo opens full size with **Change photo** and **Remove**
  (asked first); with none, the circle adds one. Removed, your initials show
  again. The "+ Add a photo" button is gone. [web]
- B145 — **Change phone or email** opens a popup with the code form as before
  (Send code, the code, Resend code, Remove); your own change still needs a
  code. The popup closes once saved or removed, and the details show it. [web]

### Security review follow-ups

Filled in after the `/security-review` in the last group: each finding the
user accepts as a fix becomes a behaviour here, built test-first.

Review of 6 Dec 2026: no high or medium finding. Every id from a path or
body is checked against the caller's home and role; upload keys, types and
sizes are fixed by the presigned policy; members get no private details.
The one open question, texts with no limit when adding a member or when
the owner or a manager changes a phone or email, is recorded with the
user's OK (option 1) in
[tech-stack.md → Known limitations](../tech-stack.md#known-limitations)
and built with the SMS provider (roadmap Phase 9). No behaviour added.

Automated checks run on 6 Dec 2026: fast and full tests (611 backend, 368
web, 4 end-to-end journeys), lint, format, no missing migration, down to
base and up on the test database, Phase 1c data migrates (two homes, a
past member, a person in two homes: Household and Landlord rent on both,
every active member logs in, the past member is refused), the
CHECK-vs-enum test, contract and web types with no diff, and the web build
all pass. CI waits for the push.

## Automated checks

| Check                     | Command                                                                                                                    | Pass criteria                                                                                  |
| ------------------------- | -------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| Fast tests                | `make test-fast`                                                                                                           | All pass; backend under 60 s, web under 90 s                                                   |
| All tests with end-to-end | `docker compose up -d && make test`                                                                                        | All pass, every earlier journey and the home-setup journey included; none skipped              |
| Lint                      | `make lint`                                                                                                                | Ruff, pyright, ESLint, ember-template-lint, Stylelint, Glint clean                             |
| Format                    | `make format-check`                                                                                                        | Ruff format and Prettier report no changes                                                     |
| No missing migration      | `make backend-migrations-check`                                                                                            | "No new upgrade operations detected"                                                           |
| Migrations up and down    | `cd backend && uv run alembic downgrade base && uv run alembic upgrade head` on the test database                          | Both succeed                                                                                   |
| Phase 1c data migrates    | `alembic downgrade 1c59687c8639`, seed homes with members, a past member and a person in two homes, `alembic upgrade head` | Succeeds; every home has Household and Landlord rent; everyone still logs in                   |
| Value sets match enums    | The CHECK-vs-`StrEnum` test for every new value set                                                                        | Passes                                                                                         |
| Contract and web types    | `make api-export api-types && git diff --exit-code api/ web/app/data/types/`                                               | No diff                                                                                        |
| Web build                 | `cd web && pnpm build`                                                                                                     | Succeeds                                                                                       |
| CI                        | `CI OK` on the pull request                                                                                                | Green                                                                                          |
| Security review           | `/security-review` on the branch                                                                                           | No open high or medium finding; each finding fixed (test first) or recorded with the user's OK |

## TDD record

Every group's section in `tests.md` (groups 2–22) is complete: each selected
test is ✅, each unticked test has its reason, and no `xfail` or `test.todo`
mark is left. Any earlier test changed by this phase (for example the setup
checklist's steps, or `MemberOut` gaining `room`) is named in `tests.md`
with what changed and why, and was approved at Gate 2. Group 1 is
groundwork and has no tests.

## Manual checks

_Done by the user on 6 Dec 2026: all nine checks passed._

1. **End-to-end walkthrough against the design.** Sign up as Rabbi and
   create "Our Flat" (`WebAuth.html`). On Home & landlord
   (`WebSetHome.html`) set the address, landlord rent ৳15,645 and lease
   start, add the landlord Nurul Hossain with two phones (one "bKash") and
   an email, a home photo and the lease PDF. On Rooms (`WebSetRooms.html`)
   add Room A (৳6,670, 1 bed) and Room B (৳7,775, 2 beds); the total line
   says "৳1,200 short of landlord". Add Hijam and Maruf to Room B with an ID
   document each (`WebMembers.html`); Room B shows ৳3,887.50 each. Save the
   home rules (`WebSettings.html`). On Contacts (`WebSetContacts.html`) add
   Rahima (cook) and SpeedNet (internet, customer ID); on Bills & categories
   (`WebSetBills.html`) add Cook (Postpaid, ৳2,500 estimate, paid to Rahima)
   and Internet. The checklist is done and leaves Home (`WebHomeEmpty.html`).
   Mark Rahima as left: she is under Past, and Cook shows "Rahima Begum
   (left)".
2. **As a member.** Log in as Maruf: the six Home settings pages open with no
   button that changes anything. Members has no phones, emails or ID column;
   Home & landlord has the landlord's name only; Bills shows no landlord
   phone; Contacts shows SpeedNet's name and phone only, no landlord. In the
   browser's Network tab, none of those hidden values are in the answers. My
   profile shows Room B and "ID document · NID · uploaded ✓" with View. Set
   a profile photo; it replaces his initials in the sidebar and on Rabbi's
   Members list.
3. **As a manager.** Make Hijam a manager. Home rules and Home & landlord are
   read-only for him; he can add a room, a contact and a bill, and see
   Maruf's ID images.
4. **Rent and sharing.** As Rabbi, change the landlord's rent to ৳16,645 from
   next month with a reason: Home & landlord lists it as still to come with
   "+৳1,000", and Rooms keeps this month's gap. Change how rent is shared to
   Everyone equally from this month: Rooms shows the share at once.
   Deactivate Maruf today, reactivate him from tomorrow and put him back in
   Room B. Remove him from Room B this month: the others' share goes up; tick
   Shares the rent on Members: it goes down again. Plan Hijam's move to Room A
   for next month: both rooms say so, and this month's shares stay.
   On Rooms, add Room C with two photos and Hijam in it: one save, and Hijam
   has left Room B. Open Room C's page from its row, add a photo, see it full
   size, remove it, and add a new person there.
5. **Requests and timers.** With the Network tab open, wait two minutes on a
   form before saving: a member, a room move, an ID document, a contact with
   a photo and a document, and the landlord's photo each make one save and
   read nothing after it. Send a log-in code: the timer counts down, restarts
   on Resend code, goes on Change, and at 0:00 the code can't be submitted.
   Mark Rahima as left, then bring her back.
6. **Files.** Try a 6 MB photo and a `.exe`: refused before upload. Copy an
   ID image's link, wait 6 minutes, open it: refused. Open the MinIO console:
   the bucket has no public access, keys are under `homes/<home_id>/`, and ID
   documents show server-side encryption.
7. **Widths.** Home rules, Home & landlord, Rooms, Contacts, Bills &
   categories, Members and My profile at **320px, 768px and 1280px**, in the
   light scheme (the design's only one): no horizontal page scroll, wide
   tables scroll in their own box, file buttons and phone rows fit, every
   tap target is at least 44×44px.
8. **Keyboard only.** Add a room, add a contact with two phones and choose
   the primary, add a bill with a Paid to contact, and upload an ID front
   using only the keyboard: visible focus ring, logical order, the confirm
   dialogs trap and return focus, and errors are read out.
9. **Polish and Lighthouse.** Lighthouse (mobile) on Home rules, Contacts
   and Members: no accessibility or best-practice failures, no console
   errors, no third-party requests, and the wording matches
   [Screens](requirements.md#screens).

## Done means

- Every automated check above passes and every manual check is done.
- `specs/data-model.md` (this phase's tables marked _built_ and matching the
  migrations), `specs/tech-stack.md` (**Decided in Phase 2**, file storage
  built, known limitations), `README.md` (MinIO in the local setup),
  `specs/roadmap.md` (Phase 2 complete; starting balances and custom deals
  under Phase 6), `colivo-design/requirements.md` (change lines on FR-57
  and FR-60 where the phase decided them) and `CHANGELOG.md` are updated.
- `api/openapi.json` is current.
- No secrets, `.env`, database files, uploaded files, MinIO data or presigned
  links are committed.
