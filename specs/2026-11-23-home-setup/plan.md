# Phase 2 — Home Setup: Plan

Branch: `phase-2-home-setup`, from `main` after Phase 1c's merge, pushed
early with a draft pull request.

Each group is built with `/tdd` as in
[testing-workflow.md → Build time](../testing-workflow.md#build-time-tdd-one-planmd-group-per-run):
Gate 2 on `tests.md`, then backend → contract → web, one test at a time.
Group 1 is groundwork (no **Behaviours:** line): no tests, one commit, then
stop for review.

Per-behaviour gate: `make test-fast`, `make lint` and `make format-check`
green, then a conventional commit (e.g. `feat(homes): add a room with rent
and beds`, `feat(web): show what each person pays on Rooms`) with no
Co-Authored-By or AI attribution lines.

## 1. Groundwork

Docs, settings, local storage and empty modules. Commit:
`chore: add phase 2 groundwork`.

- Fetch current docs with `ctx7`, at the installed versions: SQLAlchemy and
  SQLModel (partial unique indexes on expressions, `Numeric(12, 2)`),
  Pydantic (`Decimal` fields with `ge=0`, `max_digits`), Alembic (recreating
  a CHECK, inserting rows in a migration), `phonenumbers` (national format),
  Ember (nested routes under `authenticated`), WarpDrive (request builders
  for `PATCH` and `DELETE`), MSW. Groups 4–5 look up boto3 (presigned POST
  conditions, presigned GET, `head_object`, SSE-KMS), MinIO (built-in KMS
  key, private bucket) and Playwright (`setInputFiles`) before their
  backend half.
- **Ask first**, then add: `boto3` (with `boto3-stubs[s3]` as a dev
  dependency for pyright) via `uv add`; rebuild the backend container.
- `compose.yaml`: a `minio` service (pinned image, healthcheck, a
  `minio-data` volume, a built-in KMS key from `.env`) and a one-shot
  `minio-init` that creates the private bucket; the backend depends on it.
  CI gets the same service for the backend job.
- `backend/app/core/config.py` and `.env.example`: `S3_ENDPOINT_URL`,
  `S3_PUBLIC_ENDPOINT_URL` (the URL a browser reaches), `S3_BUCKET`,
  `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, `S3_REGION`, `S3_KMS_KEY_ID`,
  `MINIO_KMS_SECRET_KEY` (Compose only). No secret committed. Also
  `web/config/environment.js` or the CSP, if it needs the storage origin.
- Modules: `backend/app/modules/{contacts,bills,files}/` with empty
  `models.py`, `schemas.py`, `service.py`, `router.py`, registered in
  `backend/app/api/api_v1.py`; `backend/app/modules/files/storage.py` with
  the S3 client factory (no behaviour yet).
- `specs/tech-stack.md` Project conventions: add `contacts`, `bills` and
  `files` to the module list.
- Check: `make test-fast`, `make lint`, `make format-check` still green;
  `docker compose up -d --wait` brings MinIO up healthy.

## 2. Rooms and home rules (slice 1)

- **Behaviours:** B1–B16 (B16's "Add bills" step is finished in group 4).
- **Acceptance:**
  - Backend: `backend/tests/homes/test_api.py::test_owner_adds_a_room_and_puts_a_member_in_it`.
  - Web: `web/tests/acceptance/rooms-test.ts` › owner adds a room and sees
    what each person pays.
- **Tables:** `room`, `room_rent`, `room_assignment`, `home_rules_version`;
  `change_log` entity values `room`, `room_assignment`,
  `home_rules_version`, as in [data-model.md](../data-model.md#room-phase-2-planned);
  migration `backend/alembic/versions/<rev>_rooms_and_rules.py`.

### Backend

- `backend/app/modules/homes/models.py`: `Room`, `RoomRent`,
  `RoomAssignment`, `HomeRulesVersion`; `RentSplit` and `RentGapPolicy`
  `StrEnum`s; model imports in `backend/alembic/env.py`; the group's
  migration. `backend/app/modules/history/models.py`: the new
  `ChangeEntity` values.
- `backend/app/modules/homes/service.py`:
  - rooms: `add_room`, `update_room` (rent corrects the current
    `room_rent` row; beds not below the people), `remove_room` (archive;
    400 with people), `list_rooms` with `each_pays` as `Decimal`
    (rent ÷ people, unrounded, shown to 2 decimals);
  - assignments: `assign_room(member, room, on)` (one open stay, beds cap,
    row lock on the room so two assignments can't both fill the last bed);
    deactivation in `accounts/service.py` ends the stay on the same date;
  - rules: `get_rules`, `save_rules` (a version from today in the home's
    time zone, or today's updated);
  - `get_setup`: `rooms` and `rules` steps from the data;
  - `record_change` in the same transaction for every change.
  - Constants: `ROOM_NAME_TAKEN`, `ROOM_FULL`, `ROOM_HAS_PEOPLE`,
    `BEDS_BELOW_PEOPLE`.
- `backend/app/modules/homes/schemas.py`: `RoomIn`, `RoomPatch`, `RoomOut`,
  `RoomAssignIn`, `HomeRulesIn`, `HomeRulesOut`.
  `backend/app/modules/accounts/schemas.py`: `MemberIn` gains `room_id`;
  `MemberOut` and `MeOut.membership` gain `room`.
- `backend/app/modules/homes/router.py`: `/rooms`, `/rooms/{id}`,
  `/home/rules`; `backend/app/modules/accounts/router.py`:
  `PUT /members/{id}/room`. Owner-only `PUT /home/rules` on `OwnerDep`.
- Tests: `backend/tests/homes/{test_service,test_api}.py`,
  `backend/tests/accounts/{test_service,test_api}.py` (room on add, deactivate);
  `backend/tests/conftest.py` gains a home with two rooms.

### Contract

- `make api-export` → `api/openapi.json`; `make api-types`. Commit
  `chore(api): add rooms and home rules`.

### Web

- `web/app/data/builders/{rooms,home-rules}.ts`; `web/app/services/{rooms,home-settings}.ts`.
- Routes and templates under `authenticated/settings/`: `web/app/router.ts`
  (`settings` with `index`, `rooms`), `web/app/routes/authenticated/settings.ts`
  (owner and managers only; members go home),
  `web/app/templates/authenticated/settings/{index,rooms}.gts`.
- `web/app/components/settings/`: `settings-page.gts` (the hub with
  Sections, as in [Screens](requirements.md#screens)),
  `home-rules-form.gts` (segmented choices; read-only for a manager),
  `rooms-page.gts`, `room-form.gts` (with Remove room and its dialog).
- `web/app/components/members/`: Room select on `add-member-form.gts`, Room
  with a move date on `edit-member-form.gts`, Room column on
  `member-list.gts`; `profile/profile-page.gts` subtitle gains the room;
  `auth/first-log-in-check.gts` shows the room.
- `web/app/components/home/setup-checklist.gts`: steps link to their pages;
  `layout/app-shell.gts`: Home settings link for the owner and managers.
- `web/app/utils/money.ts` if not there yet: `formatTaka` (৳, Bangladeshi
  grouping, 2 decimals).
- Tests: `web/tests/unit/utils/money-test.ts`,
  `web/tests/integration/components/settings/{home-rules-form,rooms-page,room-form}-test.gts`,
  `web/tests/integration/components/members/*`, `web/tests/acceptance/rooms-test.ts`,
  `web/tests/acceptance/home-rules-test.ts`; MSW handlers and factories in
  `web/tests/helpers/` typed from the generated API types.

## 3. Home & landlord, and contacts (slice 2)

- **Behaviours:** B17–B29.
- **Acceptance:**
  - Backend: `backend/tests/contacts/test_api.py::test_manager_adds_a_cook_and_a_member_sees_only_name_and_phone`.
  - Web: `web/tests/acceptance/contacts-test.ts` › manager adds a cook and a
    member sees only the name and phone.
- **Tables:** `home` (`address`, `lease_started_on`), `home_rent`,
  `contact`, `contact_method`; `change_log` entity values `home`,
  `contact`; migration `backend/alembic/versions/<rev>_contacts.py`.

### Backend

- `backend/app/modules/homes/models.py`: `Home` columns, `HomeRent`.
  `backend/app/modules/contacts/models.py`: `Contact`, `ContactMethod`,
  `ContactKind`, `MethodKind`; imports in `backend/alembic/env.py`; the
  group's migration.
- `backend/app/modules/homes/service.py`: `get_home_details`,
  `update_home_details` (rent corrects the current `home_rent` row),
  `rent_gap` (rooms' total − landlord rent, from current rows), used by
  `list_rooms` too.
- `backend/app/modules/contacts/service.py`: `add_contact` (not the
  landlord), `update_contact` (methods replace the list; history keeps the
  old list), `end_contact`, `set_landlord`, `list_contacts(viewer, status)`
  (the member view drops the landlord, emails, account ID, note); phone and
  email checks reused from `accounts/contact.py` (moved to
  `backend/app/utils/contact.py` on green if both modules need it).
- `backend/app/modules/contacts/schemas.py`: `ContactIn`, `ContactPatch`,
  `ContactMethodIn`, `ContactOut`, `ContactPublicOut`, `ContactEndIn`,
  `LandlordIn`. `homes/schemas.py`: `HomeDetailsOut`, `HomeDetailsPatch`.
- Routers: `contacts/router.py` (`/contacts…`), `homes/router.py`
  (`/home`, `/home/landlord`).
- Tests: `backend/tests/contacts/{test_service,test_api}.py`,
  `backend/tests/homes/{test_service,test_api}.py`.

### Contract

- `make api-export`, `make api-types`. Commit
  `chore(api): add home details and contacts`.

### Web

- `web/app/data/builders/{home,contacts}.ts`; `web/app/services/contacts.ts`.
- Routes: `settings/home`, `contacts` (every member;
  `web/app/routes/authenticated/contacts.ts`), templates to match.
- `web/app/components/settings/home-page.gts` (the home card and the
  landlord card; read-only for a manager),
  `web/app/components/contacts/{contacts-page,contact-form,contact-methods-editor,end-contact-dialog}.gts`
  (`contact-methods-editor` is shared by the landlord card and Contacts),
  `rooms-page.gts` gains the total line; `layout/app-shell.gts` gains the
  Contacts card.
- Tests: `web/tests/integration/components/contacts/*`,
  `web/tests/integration/components/settings/home-page-test.gts`,
  `web/tests/acceptance/{contacts,home-landlord}-test.ts`.

## 4. Bill categories (slice 3)

- **Behaviours:** B30–B36, and B16's "Add bills" step.
- **Acceptance:**
  - Backend: `backend/tests/bills/test_api.py::test_manager_adds_a_bill_with_an_estimate_paid_to_the_cook`.
  - Web: `web/tests/acceptance/bills-test.ts` › manager adds a bill with an
    estimate paid to the cook.
- **Tables:** `bill_category` (with Household and Landlord rent inserted
  for every existing home); `change_log` entity value `bill_category`;
  migration `backend/alembic/versions/<rev>_bill_categories.py`.

### Backend

- `backend/app/modules/bills/models.py`: `BillCategory`, `BillClass`;
  import in `backend/alembic/env.py`; the migration (table, then the two
  rows per home).
- `backend/app/modules/bills/service.py`: `add_starting_bills(home)`
  (called by sign-up in `accounts/service.py`), `add_bill`, `update_bill`,
  `remove_bill` (400 for the starting two), `list_bills` (split from the
  class, Paid to with "left"); Paid to checked against current contacts of
  the home; `homes/service.py` `get_setup` "bills" step.
- `backend/app/modules/bills/schemas.py`: `BillCategoryIn`,
  `BillCategoryPatch`, `BillCategoryOut`.
- `backend/app/modules/bills/router.py`: `/bill-categories…`.
- Tests: `backend/tests/bills/{test_service,test_api}.py`; the migration's
  data step in `backend/tests/bills/test_migration.py` (Phase 1c home → two
  bills).

### Contract

- `make api-export`, `make api-types`. Commit `chore(api): add bill categories`.

### Web

- `web/app/data/builders/bills.ts`; `web/app/services/bills.ts`.
- Route `settings/bills`; `web/app/components/bills/{bills-page,bill-form}.gts`
  (Remove bill with its dialog; none for the starting two); the hub's
  Sections row "7 bills".
- Tests: `web/tests/integration/components/bills/*`,
  `web/tests/acceptance/bills-test.ts`.

## 5. Files, ID documents and profile photos (slice 4)

Split from the planned group 5 at its sketch (25 Nov 2026): the file core,
ID documents and profile photos here; contact, home and room files in
group 6.

- **Behaviours:** B37–B44, B48.
- **Acceptance:**
  - Backend: `backend/tests/accounts/test_api.py::test_manager_adds_an_id_document_and_only_staff_and_the_member_can_view_it`.
  - Web: `web/tests/acceptance/id-document-test.ts` › manager adds a
    member's ID document and the list shows it.
- **Tables:** `attachment`, `id_document`, `membership.photo_id`;
  migration `backend/alembic/versions/<rev>_files.py`.

### Backend

- `backend/app/modules/files/models.py`: `Attachment`,
  `AttachmentPurpose`, `AttachmentStatus`; `accounts/models.py`:
  `IdDocument`, `IdDocType`, `Membership.photo_id`; imports in
  `backend/alembic/env.py`; the migration.
- `backend/app/modules/files/storage.py`: `presigned_upload` (a POST
  policy with the exact `content-length-range` and `Content-Type`, and
  SSE-KMS for ID and contact documents; 10 minutes), `presigned_view`
  (about 5 minutes), `object_info`. Tests use the real MinIO test bucket,
  emptied after each test; CI's backend job starts MinIO.
- `backend/app/modules/files/service.py`: `start_upload`, `finish_upload`,
  `view_link` (each purpose's visibility rule), `ready_attachment`,
  `clean_up_pending`; `files/cli.py`: `python -m app.modules.files.cli
clean-up` (B48).
- `accounts/service.py`: `set_id_document` (replaces the current one),
  `get_id_document`, `set_photo`; `MemberOut` gains `id_document_type` and
  `photo_url`, `MeOut.membership` gains `photo_url` (5-minute links,
  signed without a request); `POST /members` takes an optional ID document.
- Routers: `/attachments…`, `/members/{id}/id-document`,
  `/me/id-document`, `/members/{id}/photo`, `/me/photo`.
- Tests: `backend/tests/files/{test_service,test_api,test_storage,test_models}.py`,
  `backend/tests/accounts/{test_service,test_api}.py`.

### Contract

- `make api-export`, `make api-types`. Commit
  `chore(api): update contract for files, ID documents and photos`.

### Web

- `web/app/data/builders/files.ts` (start, finish, link) and
  `web/app/data/storage.ts` (the browser's POST to the presigned URL);
  `web/app/services/uploads.ts` (`upload(purpose, file)`).
- `web/app/components/ui/file-picker.gts` (type and size checked before
  upload, progress, error), `web/app/components/ui/photo.gts`; `avatar.gts`
  shows `photo_url` when there is one.
- `web/app/components/members/id-document-fields.gts` (Add a member, Edit
  tab), `members/id-document-dialog.gts` (View); the members list's ID
  column; photo on the Edit tab, My profile and the first log-in check.
- Tests: `web/tests/integration/components/{ui,members,profile,auth}/…`,
  `web/tests/acceptance/id-document-test.ts`; MSW mocks the storage POST.

## 6. Contact, home and room files (slice 5)

- **Behaviours:** B45–B47.
- **Acceptance:**
  - Backend: `backend/tests/contacts/test_api.py::test_owner_adds_the_lease_and_only_staff_can_view_it`.
  - Web: `web/tests/acceptance/contact-documents-test.ts` › owner adds the
    lease to the landlord.
- **Tables:** `contact_document`, `home_photo`, `contact.photo_id`,
  `room.photo_id`; migration `backend/alembic/versions/<rev>_contact_files.py`.

### Backend

- `contacts/models.py`: `ContactDocument`, `Contact.photo_id`;
  `files/models.py`: `HomePhoto`; `homes/models.py`: `Room.photo_id`.
- `contacts/service.py`: `set_contact_photo`, `add_contact_document`,
  `remove_contact_document`; `homes/service.py`: `add_home_photo`,
  `remove_home_photo`, `set_room_photo`; each with `record_change`;
  `files/service.py` gains the three purposes' rules.
- Routers: `/contacts/{id}/photo`, `/contacts/{id}/documents…`,
  `/home/photos…`, `/rooms/{id}/photo`.

### Contract

- `make api-export`, `make api-types`. Commit
  `chore(api): update contract for contact, home and room files`.

### Web

- Contacts and Home & landlord: photo and document buttons; Rooms: room
  photo; Home & landlord: home photos.

### End-to-end (phase)

- `web/e2e/home-setup.spec.ts`, beside `accounts.spec.ts`,
  `several-homes.spec.ts` and `change-contact.spec.ts` (all must keep
  passing): against `docker compose up` (MinIO included) with no mocks, an
  owner signs up, sets the landlord rent, adds Room A and Room B, adds a
  member to Room B with an ID front and back uploaded from a fixture image,
  saves the home rules, adds a cook and a Cook bill paid to her; the
  checklist shows every step done; the member logs in and sees their room,
  their ID document and the cook's phone, and not the landlord.

## 7. How rent is shared (slice 6)

Added on 25 Nov 2026 at the user's request, after group 6.

- **Behaviours:** B49–B53.
- **Acceptance:**
  - Backend: `backend/tests/homes/test_api.py::test_owner_shares_rent_equally_from_next_month`.
  - Web: `web/tests/acceptance/rent-basis-test.ts` › owner shares rent
    equally and sees each share on Rooms.
- **Tables:** `home_rules_version.rent_basis`; migration
  `backend/alembic/versions/<rev>_rent_basis.py` (adds the column with a
  `by_room` server default for existing rows, then drops the default).

### Backend

- `homes/models.py`: `RentBasis` `StrEnum` (`by_room`, `equal`);
  `HomeRulesVersion.rent_basis` with its CHECK.
- `homes/service.py`:
  - `rent_basis_for(session, home_id, month_start)`: the basis in the
    version in force on that 1st, else the home's first version, else
    `by_room`;
  - `rent_basis_change(session, home_id, today)`: the latest version's
    basis and the next 1st, when it differs from this month's;
  - `list_rooms`: under Equal, `share` = landlord rent ÷ members with an open stay
    (`each_pays` rounding), each room's `each_pays` the share for a room
    with people, `rent_gap` None.
- `homes/schemas.py`: `HomeRulesIn` and `HomeRulesOut` gain `rent_basis`;
  `RoomsOut` gains `rent_basis`, `members`, `share` and
  `rent_basis_change`; `RoomIn.rent` defaults to `0.00`.

### Contract

- `make api-export`, `make api-types`. Commit
  `chore(api): update contract for how rent is shared`.

### Web

- `settings/home-rules-form.gts`: "How rent is shared" first; the two
  rent-change rules hidden under Equal, their values kept.
- `settings/rooms-page.gts`: under Equal, the share line, no Rent column or
  total and gap; the "From 1 Dec 2026" notice. `settings/room-form.gts`:
  `@rentBasis` hides the rent field.

## 8. Log-in codes (slice 7)

Added on 26 Nov 2026 at the user's request, after group 7.

- **Behaviours:** B54–B56.
- **Acceptance:**
  - Backend: `backend/tests/accounts/test_api.py::test_a_second_code_can_be_sent_at_once_and_replaces_the_first`.
  - Web: `web/tests/acceptance/log-in-codes-test.ts` › member sends a code,
    resends it at once and logs in with the new one.
- **Tables:** none.

### Backend

- `accounts/constants.py`: `CODE_RESEND_AFTER` removed; `CODE_MAX_PER_HOUR`
  kept. `accounts/codes.py`: `record_send` keeps only the hourly limit; the
  `TOO_SOON` message goes. `accounts/schemas.py`: `CodeErrorReason.TOO_SOON`
  and `CodeSentOut.resend_in_seconds` go.

### Contract

- `make api-export`, `make api-types`. Commit
  `chore(api): update contract for log-in codes`.

### Web

- `auth/code-step.gts` (new, shared): "Sent to … · Change", the code box,
  Resend code and the "New code sent" notice.
- `auth/log-in-form.gts`: Phone or email and Send code first; then the code
  step and Log in; no resend countdown. `auth/sign-up-form.gts`: its fields
  and Send code, then the code step and Create home; Change keeps the fields.
- `utils/code-error.ts`: `too_soon` goes.

## 9. Fixes from the manual check (slice 8)

Added on 28 Nov 2026 from the user's manual check of groups 1–8.

- **Behaviours:** B57–B69.
- **Acceptance:**
  - Backend: `backend/tests/homes/test_api.py::test_adding_a_room_answers_with_the_whole_rooms_table`.
  - Web: `web/tests/acceptance/setup-fixes-test.ts` › owner adds the
    landlord's rent from the checklist and a room, and sees Beds.
- **Tables:** none.

### Backend

- `homes`: `POST /rooms` and `PATCH /rooms/{id}` answer `RoomsOut`; the
  setup checklist gains `landlord`; `MeOut` gains `setup_done`.
- `contacts`: `GET /contacts/summary` (`ContactsSummaryOut`).
- `files`: attaching a file (ID document, photos, documents) checks the
  stored file itself; `POST /uploads/{id}/finish` goes.

### Contract

- `make api-export`, `make api-types`. Commit
  `chore(api): update contract for the manual-check fixes`.

### Web

- Members: the Add form clears after adding; the move date's earliest day;
  ID View on the Edit tab.
- Forms: Save off until changed; only changed fields on Home & landlord;
  required and number checks before sending.
- Rooms: Beds column; Contacts: Current and Past tabs; Home: the landlord
  step; the sidebar card from the summary.

## 10. WarpDrive cache (slice 9)

Added on 28 Nov 2026 at the user's request: use WarpDrive's cache properly
and keep requests to a minimum, for every phase. Behaviours agreed at their
own Gate 1 on 1 Dec 2026.

- **Behaviours:** B70–B76.
- **Acceptance:**
  - Web only: `web/tests/acceptance/cache-test.ts` (named at the sketch).
- **Tables:** none. No backend or contract change.

### Web

- A handler reshapes the API's answers into records; a schema per record
  type; a cache policy (fresh 1 minute, kept 10 minutes).
- Services read and save through the cache; components stop reading lists
  again after a save.
- The cache is emptied on switching home, log out, session end and the
  403s that mean the person's access changed.

## 11. Home settings in the sidebar (slice 10)

Added on 2 Dec 2026 from the user's manual check of groups 1–10. The user
chose links in the sidebar over tabs: every item is a page of its own.

- **Behaviours:** B77–B82.
- **Acceptance:**
  - Backend: `backend/tests/homes/test_api.py::test_member_reads_the_home_settings_without_private_details`.
  - Web: `web/tests/acceptance/settings-nav-test.ts` › member opens every
    Home settings page from the sidebar, read-only.
- **Tables:** none.

### Backend

- `GET /home`, `/home/rules`, `/rooms`, `/members` and `/bill-categories`
  open to every member. Members get their own shapes, as contacts already do
  (`ContactPublicOut`): the private fields are never in the answer, not only
  hidden on the page.
- `contacts`: `GET /contacts/summary` goes.

### Contract

- `make api-export`, `make api-types`. Commit
  `chore(api): update contract for members reading the home settings`.

### Web

- `layout/app-shell.gts`: the Home settings heading and its six links; no
  Contacts card; a chosen link closes the phone menu; the sidebar scrolls.
- `router.ts`: Home rules moves to `/settings/rules`, and `/settings` opens
  it. The setup checklist's "Set home rules" links there.
- `settings/settings-sections.gts` goes; the pages take the full width.
- Each page takes `canChange` from the role; the routes no longer send
  members home.

## 12. Rent changes, rent sharing and rooms (slice 11)

Added on 2 Dec 2026 from the same manual check.

- **Behaviours:** B83–B90, B101.
- **Acceptance:**
  - Backend: `backend/tests/homes/test_api.py::test_owner_raises_the_landlord_rent_from_next_month`.
  - Web: `web/tests/acceptance/rent-change-test.ts` › owner raises the
    landlord's rent from next month and sees it in the rent history.
- **Tables:** `home_rent.reason`, `home_rent_basis`,
  `home_rules_version.rent_basis` and `home.area` dropped (Gate 0 approved on
  2 Dec 2026); migration `backend/alembic/versions/<rev>_rent_changes.py`,
  which moves the existing values.

### Backend

- `homes/service.py`: the landlord's rent in force for a month, instead of
  the latest row; change the rent from a month; the rent history; how rent is
  shared as its own dated rows.
- `move_to_room`: any day from the start of the current stay or room; an
  owner who doesn't live there is refused.
- Sign-up takes `address`; `area` goes from the home, `me` and the home
  choices.

### Contract

- `make api-export`, `make api-types`. Commit
  `chore(api): update contract for rent changes and addresses`.

### Web

- `settings/home-page.gts`: **Change rent** and the rent history.
- `settings/home-rules-form.gts`: "From this month" or "From next month",
  shown when the way of sharing changes.
- `members/room-editor.gts`: the earliest day comes from the API.
- `auth/sign-up-form.gts`, `homes/home-picker.gts`: Address.

## 13. Fewer requests, code timers and returning contacts (slice 12)

Added on 2 Dec 2026 from the same manual check. After a save, pages asked for
their list again; the cache answered only when the list was under a minute
old, and filling a form usually takes longer.

- **Behaviours:** B91–B100.
- **Acceptance:**
  - Backend: `backend/tests/contacts/test_api.py::test_contact_is_added_with_its_photo_and_documents_in_one_request`.
  - Web: `web/tests/acceptance/one-request-test.ts` › owner adds a contact
    with a photo and a document two minutes after opening Contacts, in one
    save and no read.
- **Tables:** none.

### Backend

- `contacts`: `POST /contacts` takes the photo and documents;
  `POST /contacts/{id}/reactivate`.
- `accounts`: saving an ID document answers the member; reading one gives
  both image links; `me` gains the ID's type and `other_homes`; log-in
  answers `me` or the homes, not both.
- `homes`: `DELETE /rooms/{id}` answers the rooms table.

### Contract

- `make api-export`, `make api-types`. Commit
  `chore(api): update contract for one-request saves`.

### Web

- The pages show the cached records and the save's answer; no `reload()` that
  reads a list. Every request-count test of a save runs with a list read two
  minutes ago, which is what group 10's tests missed.
- `ui/countdown.gts` counts to a clock time, not by ticks; used by
  `auth/code-step.gts` and `contact/contact-editor.gts`.
- `services/store.ts`: cached reads are kept 4 minutes instead of 10.

## 14. Home & landlord as text, and only real changes saved (slice 13)

Added on 3 Dec 2026 from the user's check after group 13: the page opened as
a form, changing the home and the landlord together sent two requests, and
adding only a space to a name sent one.

- **Behaviours:** B102–B106; B107–B113 (photos and the landlord's documents on
  the cards, several at once, at most 5 photos, seen full size) added the same day, from the user's next check.
- **Acceptance:** web: `web/tests/acceptance/home-landlord-test.ts` › owner
  changes the home, then adds the landlord, with one request each. Backend:
  none of its own; one rule (T105.1).
- **Tables:** none. **Contract:** only for the photos, below.

### Backend

- `contacts`: `follow_lease_start`, called by `homes` when the lease start is
  saved.

### Web

- `utils/changes.ts` compares values without extra spaces; `utils/money.ts`
  `amountToType` replaces three copies. Every edit form uses them.
- `settings/home-card.gts` and `settings/landlord-card.gts` (text),
  `settings/home-form.gts` and `settings/landlord-form.gts`; `home-page.gts`
  shows one or the other. Members' `home-facts.gts` uses `home-card.gts` too,
  with the landlord's name in it.
- `services/home-details.ts`: a saved home updates the sidebar and the
  landlord on Contacts; a saved landlord joins the cached contacts.

### Photos and documents (B107–B113)

- Backend: `POST /home/photos` takes `attachment_ids` and locks the home while
  it counts; `HomeDetailsOut` gains `photos_max`. Contract: `make api-export`,
  `make api-types`.
- Web: `settings/home-photos.gts` is the photos block of the owner's card;
  `settings/landlord-photo.gts` and `settings/landlord-documents.gts` are on the
  landlord's card; `files/photo-dialog.gts` shows a photo full size.
- Documents: `POST /contacts/{id}/documents` takes `attachment_ids`.
  `files/files-picker.gts` takes several files at once, for home photos and
  documents; `ui/confirm-dialog.gts` asks before a file is removed.

## 15. Room photos, a room's page and people (slice 14)

Added on 3 Dec 2026 from the user's check of Rooms: photos when adding a room
and several per room, a details view from the row, and adding members from the
room itself.

- **Behaviours:** B114–B122.
- **Acceptance:** backend:
  `backend/tests/homes/test_api.py::test_a_room_is_added_with_its_photos_and_people`.
  Web: `web/tests/acceptance/room-page-test.ts` › owner adds a room with photos
  and a member, then opens its page.
- **Tables:** new `room_photo`; `room` drops `photo_id`, its photo moved
  (agreed 3 Dec 2026, [data-model.md](../data-model.md)).

### Backend

- `homes`: `RoomPhoto` and its migration; `add_room_photos`,
  `remove_room_photo`, `add_room_person`; `add_room` takes photos and people;
  `RoomOut` has `photos` instead of `photo_url`, and each person's `since` and
  `photo_url`. `set_room_photo` goes.
- `files`: a room's photos are found through `room_photo`; one shared check for
  a photo already in use (B122).

### Contract

- `make api-export`, `make api-types`.

### Web

- Route `settings/rooms/:room_id`, found in the cached Rooms list.
- `settings/room-page.gts` (the room's page), with `settings/room-photos.gts` and
  `settings/room-people.gts`, which Rooms' Edit uses too. `settings/room-form.gts`
  keeps the photos and people picked for a new room until it is saved.
- What home photos and room photos share (tiles, ×, "+", full size) becomes
  `files/photo-tiles.gts`; the home's tests use its selector names
  (`data-test-photo` instead of `data-test-home-photo`, and so on).
- `settings/room-person-picker.gts`: "+ Add a member" with the day they move in,
  for a new room, Edit and the room's page.
- `services/rooms.ts`: `addPhotos`, `removePhoto`, `addPerson`; someone who moved
  is updated in the cached members and in My profile.

## 16. Rooms by month, leaving a room, and who shares (slice 15)

Added on 3 Dec 2026 from the user's check: a member can't be removed from a room
on the room itself, a room could be joined in an earlier month, and a member
with no room still counted in an equal share.

- **Behaviours:** B123–B128.
- **Acceptance:** backend:
  `backend/tests/homes/test_api.py::test_leaving_a_room_changes_who_shares_the_rent`.
  Web: `web/tests/acceptance/room-month-test.ts` › owner removes a member from a
  room, then includes them in the rent.
- **Tables:** new `expense_share` (agreed 3 Dec 2026). `room_assignment` keeps
  its shape; new rows start on a month's 1st.

### Backend

- `homes`: one function changes a member's room from a month
  (`set_room`), for Members, Add a room, the room's page and a new member; who
  is in a room is asked for a day. `remove_room_person`, `set_rent_share`.

### Contract

- `on` becomes `starts_on` (a month's 1st) wherever a room is chosen;
  `make api-export`, `make api-types`.

### Web

- A From select (two months) instead of a date; Remove, Keep and plans in
  `settings/room-people.gts`; Shares the rent on Members → Edit.

## 17. A member's own page (slice 16)

Added on 3 Dec 2026 from the user's check: the add form was always open, and a
member had no details view.

- **Behaviours:** B129–B131.
- **Acceptance:** web: `web/tests/acceptance/member-page-test.ts` › owner opens a
  member from the list, edits them, and is back on their details. No backend, no
  contract, no tables.

### Web

- Routes under `members`: `index`, `member` (`:member_id`) and `edit`
  (`:member_id/edit`). They share the list `members` read, so moving between them
  reads nothing.
- `members/member-page.gts`, `members/member-card.gts` (the owner and managers)
  and `members/member-public-page.gts` (members). `members-page.gts` keeps the
  list and the add form.

## 18. Changing a member where it is shown (slice 17)

Added on 3 Dec 2026 from the user's check of a member's page.

- **Behaviours:** B132–B135.
- **Acceptance:** backend:
  `backend/tests/accounts/test_api.py::test_owner_changes_a_members_log_in_without_a_code`.
  Web: `web/tests/acceptance/member-page-test.ts` › owner changes a member's name,
  phone and email in one save.
- **Tables:** none.

### Backend

- `accounts`: `MemberUpdateIn` gains `phone` and `email`; `update_member` saves all
  or nothing. `request_member_contact_code`, `set_member_contact` and
  `remove_member_contact` go, with their three endpoints; `/me/contact` stays.

### Contract

- `make api-export`, `make api-types`.

### Web

- `members/member-page.gts` switches its card to the form; the `edit` route goes.
- `members/edit-member-form.gts`: four fields, one Save. `members/member-photo.gts`,
  and popups around `room-editor.gts` and `id-document-editor.gts`.
- `contact/contact-editor.gts` is My profile's only.

## 19. Rooms read only when needed (slice 18)

Added on 3 Dec 2026: Members read the rooms each time, for two forms that now open
from buttons.

- **Behaviours:** B136. **Acceptance:** web:
  `web/tests/acceptance/cache-test.ts` › Members reads the rooms only for Change
  room and Add a member. No backend, no tables.
- The `members` route reads the members alone; `member-card.gts` and
  `members-page.gts` read the rooms when their button is pressed.
  `roomsWithMembers` goes: a change to who lives where marks the rooms stale.

## 20. Contacts read only for a bill's form (slice 19)

Added on 4 Dec 2026: Bills read the contacts each time, for the form's Paid to.

- **Behaviours:** B137. **Acceptance:** web: `web/tests/acceptance/bills-test.ts` ›
  Bills reads the contacts only for a form. No backend, no tables.

## 21. A contact's own page (slice 20)

Added on 4 Dec 2026 from the user's check: like a member's page, for contacts.

- **Behaviours:** B138–B140. No backend, no contract, no tables.
- **Acceptance:** web: `web/tests/acceptance/contact-page-test.ts` › owner opens a
  contact from the list and edits them in place.

### Web

- Routes under `contacts`: `index` and `contact` (`:contact_id`), sharing the list
  that `contacts` read.
- `contacts/contact-page.gts`; `contacts/contact-form.gts` has files only when
  adding. `contacts/contact-documents.gts` and `contacts/contact-methods.gts` are
  shared with the landlord's card, `files/person-photo.gts` with a member's page.
- `ui/form-dialog.gts`: a form in a popup, for adding a contact or a member and for
  a member's room and ID.

## 22. Popups (slice 21)

Added on 5 Dec 2026: a × on every popup, and adding a bill or a room in one.

- **Behaviours:** B141–B142. Web only: `ui/dialog.gts` has the ×; `bills-page.gts`
  and `rooms-page.gts` use `ui/form-dialog.gts`.

## 24. My profile as a page (slice 22)

Added on 6 Dec 2026, after group 23, from the user's check: My profile shows
your details as text, like a member's page.

- **Behaviours:** B143–B145. Web only: `profile/profile-page.gts` shows facts
  (`ui/fact.gts`) with **Edit** for the name in place, the photo through
  `files/person-photo.gts`, and **Change phone or email** opening
  `contact/contact-editor.gts` in `ui/form-dialog.gts`. `setMyPhoto` takes
  null to remove. No API change.
- Then the group 23 checks again (fast tests, lint, format, the end-to-end
  journeys) and the screenshots.

## 23. Verify and document

- Run [validation.md](validation.md) in full, including `/security-review`
  of the branch. Look there at how often an owner can send an SMS to a number of
  their choice: adding a member and changing a phone have no limit. Findings the user accepts as fixes become behaviours under
  **Security review follow-ups**, built test-first.
- `specs/data-model.md`: this phase's tables from _planned_ to _built_,
  matching the migrations; a Change log row.
- `specs/tech-stack.md`: the WarpDrive cache rule replaces Phase 0's "skip the cache"; **Decided in Phase 2** (rent rows by month,
  the landlord's rent changes, Each pays by people, rules versions, what
  members see, the edit rights, file storage as
  built, the upload purposes and limits, MinIO locally); file storage
  marked built; **Known limitations**: no map picker, room rent edits
  correct in place until Phase 6, the clean-up command isn't scheduled, no landlord
  replacement.
- `colivo-design/requirements.md`: BR-3 gains the Equal case (done with
  group 7's spec).
- `specs/roadmap.md`: mark Phase 2 `✅ Complete`; move starting balances and
  custom deals into Phase 6's list.
- `colivo-design/requirements.md`: a Phase 2 change line on FR-57 (address
  text until a later phase) and FR-60 (back image optional for a passport).
- `README.md`: MinIO in the local setup and its console.
- `CHANGELOG.md`: run `/changelog` before merging.
