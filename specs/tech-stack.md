# Colivo — Tech Stack

> Decided: **FastAPI** + **PostgreSQL** REST API, **Ember.js** web,
> **Flutter** mobile. Items marked _(to confirm)_ are recommendations that
> fit those choices and still need approval.

## Principles

- **One repo, three apps** — backend, web and mobile change together, so one
  pull request carries a whole feature (Rabbi's requirement: one part at a
  time, spec-driven).
- **API contract first** — FastAPI publishes an OpenAPI file; the Ember and
  Flutter clients are built against it, so they can't drift from the API.
- **Money is exact** — amounts are `Decimal` / `numeric(12,2)`, never floats;
  every calculation has a test against the October 2026 spreadsheet.
- **Nothing is erased** — edits and deletes keep history (soft delete).
- **Popular, well-supported, reliable tools** the builder already knows well:
  FastAPI, PostgreSQL and Ember.js (Rabbi's requirement).
- **Mobile-first UI** that also works well on a desktop browser.

## Recommended framework: FastAPI

We commit to **FastAPI** for a REST API under `/api/v1/`, running on
**Python 3.14** with **PostgreSQL 16**. The web app is **Ember.js**; the
mobile app is **Flutter**.

Why FastAPI:

- **Builder's own stack** — already used in production (Rabbi's choice).
- **OpenAPI out of the box** — every endpoint and Pydantic schema lands in the
  contract that the Ember and Flutter clients use.
- **Typed requests and responses** — Pydantic v2 validates every input, which
  matters for money and role checks.
- **Fast enough, simple first** — endpoints are sync and use SQLModel
  sessions, which FastAPI runs in its threadpool; slow work (OTP,
  notifications) goes to background jobs, and an endpoint can be made async
  later if it needs to be.

Why Ember.js for the web:

- **Builder's own experience** (Rabbi's choice); strong conventions keep
  routes, components and services in predictable places, which suits
  spec-driven, one-phase-at-a-time work.

Why Flutter for mobile:

- **One codebase** for Android and iOS (Rabbi's choice); Android ships first.

## Stack summary

| Layer             | Choice                                                                                                                  |
| ----------------- | ----------------------------------------------------------------------------------------------------------------------- |
| Language          | Python 3.14 (backend), TypeScript (web), Dart (mobile)                                                                  |
| Framework         | FastAPI (backend), Ember.js Octane (web), Flutter (mobile)                                                              |
| UI (web)          | Ember `.gts` components + Tailwind CSS v4; `ember-scaffold` layout                                                      |
| UI (mobile)       | Flutter Material 3 widgets                                                                                              |
| Backend           | REST API under `/api/v1/`, JSON, OpenAPI from FastAPI                                                                   |
| Validation        | Pydantic v2                                                                                                             |
| Data access       | SQLModel (on SQLAlchemy 2.0) + Alembic; `fastapi-orm-scaffold` layout                                                   |
| Database          | PostgreSQL 16                                                                                                           |
| Background jobs   | Celery + Redis for OTP, notifications, month close _(to confirm)_                                                       |
| File storage      | Private S3 bucket, uploads by presigned POST and reads by presigned GET; MinIO locally, Chainguard's image (decided Phase 1, built Phase 2) |
| Auth              | Phone/email one-time code; server session: random token in an httpOnly cookie, its hash in Redis (decided Phase 1)      |
| Web data layer    | WarpDrive (EmberData) request builders + handlers; types generated from `api/openapi.json` with `openapi-typescript`    |
| Mobile data layer | Dart client from OpenAPI _(to confirm)_                                                                                 |
| Python tooling    | uv (`pyproject.toml` + `uv.lock`), Ruff (lint + format), pyright (types)                                                |
| Web tooling       | pnpm, Vite; ESLint (+ `eslint-plugin-boundaries`), ember-template-lint, Prettier (+ Tailwind plugin), Glint (types)     |
| Mobile lint       | `flutter analyze`, `dart format`                                                                                        |
| Tests             | pytest + `TestClient` (backend); QUnit + MSW (web); Playwright (end-to-end); `flutter test`                             |
| CI                | GitHub Actions: one `ci.yml`, change detection, a `CI OK` gate                                                          |
| Local run         | Docker Compose                                                                                                          |

## Decided in Phase 0

_Filled in as Phase 0 is planned and built. Record each decision as:_
**<Topic>:** <decision> — <why>.

- **Backend layout:** follow the `fastapi-orm-scaffold` structure
  (`app/core/`, `app/api/api_v1.py`, `app/modules/<module>/`, `alembic/`) —
  the builder's own proven template, so every module looks the same.
- **ORM:** SQLModel + Alembic — one class serves as table and schema base,
  built on SQLAlchemy 2.0, and it is what the scaffold uses.
- **Packages:** uv with `pyproject.toml` and `uv.lock` instead of the
  scaffold's `pip` + `requirements.txt` — faster installs and a lockfile.
- **API response envelope:** keep the scaffold's `StandardResponse` and
  publish it in OpenAPI — see [API response format](#api-response-format).
- **Sync endpoints:** sync SQLModel sessions, as in the scaffold — simpler
  to write and test; slow work goes to background jobs.
- **Type checker:** pyright instead of mypy — faster, and better inference
  for Pydantic v2 and SQLModel.
- **Testing process:** outside-in TDD as described in [testing.md](testing.md);
  real PostgreSQL with per-test rollback, not SQLite, because exact money
  depends on `numeric` behaviour.
- **Phase 0 scope:** backend, web skeleton and infra — the web is scaffolded
  in Phase 0 so Phase 1 starts on behaviours with a proven red/green setup.
  The mobile structure is still deferred.
- **Web layout:** follow the `ember-scaffold` skill (official blueprint,
  TypeScript, `.gts`, Glint, Vite) — the builder's own template, the web
  counterpart of `fastapi-orm-scaffold`.
- **Web packages:** pnpm — the blueprint default; faster, strict installs.
- **Web data layer:** WarpDrive Model classes + `store.request` with request
  builders and handlers, no adapters or serializers (the legacy path). Only
  `web/app/data/` talks HTTP; only `data/handlers/api-envelope.ts` knows the
  `StandardResponse` envelope and only `data/handlers/errors.ts` knows the
  error body.
- **Web errors:** keep the scaffold's string `errors` list
  (`"body.name: Field required"`); `errors.ts` parses `<loc>: <msg>` into
  field errors and maps 400 → business rule, 409 → conflict. One file knows
  the format, and the backend stays on its scaffold.
- **Web CSS:** Tailwind CSS v4 through its Vite plugin; tokens from
  `colivo-design/README.md` in `@theme` in `web/app/styles/app.css`; utility
  classes live in `components/ui/`.
- **Web tests:** QUnit + MSW (only the HTTP boundary is mocked, typed from
  the generated API types) and Playwright for end-to-end — see
  [testing-web.md → Web](testing-web.md#web).
- **Build order:** one `plan.md` group at a time — the group's backend with
  full TDD, then its API contract, then its web with full TDD — not the whole
  backend of a phase first. API mistakes show up while the code is fresh, and
  every group is demoable.
- **Data model:** designed with the user before each phase's spec is
  written (`/feature-spec` Gate 0) and recorded in the living
  [data-model.md](data-model.md); a one-time domain sketch for all phases is
  agreed before Phase 1 — data is far costlier to change than code, and
  Colivo's money lives in the database.
- **Python 3.14** instead of 3.12 — 3.12 only gets security fixes now; 3.14
  is mature (3.14.10), fully supported, faster, and every backend dependency
  installs from a ready-made wheel. It also has `uuid.uuid7()` in the standard
  library, so UUIDv7 keys need no extra package. 3.15 was checked and rejected
  for now: `pyyaml` (through `uvicorn[standard]`) had no 3.15 wheel yet;
  revisit in Phase 9. Set in `backend/.python-version`, `pyproject.toml`
  (`requires-python`, Ruff, pyright) and `infra/backend.Dockerfile`.
- **Migrations:** one Alembic migration per `plan.md` group, edited on the
  phase branch until the group is done — a clean history of one migration
  per slice instead of one per behaviour.
- **CI:** GitHub Actions, one `.github/workflows/ci.yml`. A `changes` job
  (`dorny/paths-filter`) runs the Backend and Web jobs only when their
  inputs change (their folder, `api/`, the `Makefile`, the workflow; never
  `*.md`); `main` runs everything. An always-running **`CI OK`** job is the
  one required check, so a skipped part never blocks a merge. Branches are
  checked through their pull request, `main` on push. Actions are pinned to
  commit SHAs — a moved tag can't change what runs.
- **Branches:** one `phase-<N>-<slug>` branch per phase, pushed early with a
  draft pull request; merged with a merge commit (keeps the per-behaviour
  test-first history). `main` is protected by the `protect-main` ruleset;
  `.github/CODEOWNERS` makes the owner's review required.
- **Health check:** `GET /api/v1/health` reports `database` and `redis` as
  `ok`/`down`: 200 when both are ok, 503 (same data) when either is down.
  Every PostgreSQL and Redis connection gives up after
  `CONNECT_TIMEOUT_SECONDS` (2 s), so health answers fast when one is down.
- **Envelope in OpenAPI:** `StandardResponse[T]` is generic and `CoreRouter`
  declares it for each route's success status; `success` follows the status
  code (`< 400`). Errors use the same envelope; a 500 never carries internals.
- **Database driver:** psycopg 3 (`psycopg[binary]`).
- **Local stack:** `compose.yaml` at the repo root (PostgreSQL 16, Redis 7,
  the backend); the web dev server runs on the host. Tests use a separate
  `colivo_test` database (`infra/postgres/init/01-create-test-db.sql`
  locally, a `psql` step in CI), rebuilt with `alembic upgrade head` on every
  run.
- **Backend images:** one multi-stage `infra/backend.Dockerfile` with a `dev`
  target (Compose, auto-reload) and a `prod` target (runtime dependencies
  only, non-root, precompiled). 439 MB → 213 MB, no loss of speed.
- **Contract:** `make api-export` writes `api/openapi.json`; `make api-types`
  regenerates the web types from it. CI fails if either is out of date.
- **Deprecations fail the tests:** pytest turns `DeprecationWarning` into an
  error, and Ember's deprecation workflow throws (`throwOnUnhandled`), so an
  outdated pattern shows up the day a dependency is upgraded.
- **Web data layer details:** MSW v3 (`onUnhandledFrame`); the handlers use
  small local types and join WarpDrive's once in `services/store.ts`;
  `errors.ts` treats WarpDrive's non-HTTP statuses (0 network, 20 aborted)
  as "no response". The Phase 0 session has no token (`readToken()` → null).
- **Fonts:** Inter and Space Grotesk self-hosted (`@fontsource`), no
  third-party requests.
- **Docs per group:** each `/tdd` group looks up current docs (`find-docs` /
  `ctx7`) for every library and language version it uses for the first time,
  at the installed version; the installed package wins when they disagree.

## Decided in Phase 1

- **Sessions:** a random token (`secrets.token_urlsafe(32)`) in an httpOnly,
  `SameSite=Lax` cookie, `Secure` outside development; Redis keeps only its
  SHA-256 hash and the person, 30 days from the last use. Every request reads
  the active membership from PostgreSQL, so deactivation logs out at once.
  Chosen over JWTs (no instant revocation) and a `localStorage` token (XSS).
  Mobile will send the same token as a bearer header (Phase 10).
- **CSRF:** `SameSite=Lax`, JSON-only bodies and the CORS allow-list with
  credentials (explicit methods and headers, never `*`).
- **One-time codes:** 6 digits from `secrets`, stored hashed with their end
  time; 5 minutes, 5 wrong tries then a 15-minute lock (an atomic `INCR`),
  5 an hour (a Redis sorted set; the one-a-minute wait was dropped in
  Phase 2 group 8), a replaced code answers
  "expired". Times are checked against an injectable clock
  (`app/core/clock.py`), so tests move time.
- **Account enumeration:** asking for a code answers the same for anyone;
  "Not added yet" and "already in a home" only after the right code.
- **Notifier:** `app/core/notifier.py`, a `Notifier` protocol. Only the
  development `LogNotifier` exists (log line plus the Redis list
  `dev:outbox`, read by the end-to-end test); production refuses to start
  with it (B40).
- **Errors with data:** `AppError` puts a `data` model in the error envelope
  (a refused code's reason, tries left, seconds to wait); 429 is "too many
  tries".
- **Contacts:** phones in E.164 with `phonenumbers` (Bangladesh by
  default), emails checked with `email-validator` and stored lower case.
- **History:** `app/modules/history/` and one `record_change` call, in the
  same transaction as the change.
- **Roles in code:** `require_role(...)`, `OwnerDep` and `OwnerOrManagerDep`
  in `app/api/deps.py` decide who may call an endpoint; rules that depend on
  the target (a manager and another manager, the owner's row) are in the
  service.
- **Web data:** no WarpDrive models yet; every request is plain data with
  `SkipCache`, lists are read again after a change. `ApiError` lives in
  `utils/` so components can check it; services re-export API types for
  components; a `session-end` request handler sends a page whose session
  ended to log-in. _Replaced in Phase 2 by the WarpDrive cache rule._
- **Dates on the web:** `formatDate` uses fixed month names (newer Chrome
  writes "Sept" in `en-GB`); the home's "today" comes from its time zone.
- **Dialogs:** the native `<dialog>` with `showModal()` (focus trap,
  Escape, focus return) through an `ember-modifier` function modifier.

## Decided in Phase 1b

- **Several homes per person:** a person can be an active member of any
  number of homes; each home has its own membership (name, role, status,
  stays, first log-in check). Sign-up, adding a member and reactivating no
  longer refuse someone active elsewhere; adding an active member of the
  same home is a 409.
- **Current home per request:** the client names the home in the
  `X-Colivo-Home` header (a home id); the session stays "who you are"
  (`person_id` in Redis). Chosen over the home in the session (one home for
  every tab sharing the cookie, so a form could save into the wrong home)
  and `/homes/{id}/…` paths (rewrites every endpoint). The mobile app will
  send the same header.
- **Dependencies:** `current_person` (cookie → session → a person with at
  least one active home, else 401) for endpoints that need no home
  (`/auth/log-out`, `/me/homes`); `current_membership` (person + header) for
  everything else, so `require_role` reads the role in the chosen home.
- **Header rules:** no header with one active home uses it; with several,
  409 `choose_home`; a home the person isn't active in, or one that doesn't
  exist, the same 403 `not_in_home`; a malformed id, 422. The refusal's
  shape, `HomeRefusalOut`, is declared once in OpenAPI, on `GET /me`.
- **Log-in answer:** `LogInOut` (`homes`, and `me` only for one home);
  `MeOut.homes` feeds the home switcher.
- **Per-tab home on the web:** `services/current-home.ts` keeps the tab's
  home in `sessionStorage` and the last home chosen in `localStorage` (where
  a new tab starts), every access in `try/catch`; the auth handler sends it
  through a getter, so `data/` never imports a service. Log-out forgets
  both. After being removed from the open home, the tab always goes to
  "Choose a home" with a notice.
- **CORS:** `X-Colivo-Home` is in the explicit `allow_headers` list.

## Decided in Phase 1c

- **A phone and an email per person:** either one logs in. The existing
  `person` CHECK (`phone IS NOT NULL OR email IS NOT NULL`) keeps the last
  one; a removal it refuses (two at once) answers the same 400 as the early
  check.
- **Every added or changed phone or email is proven with a code** sent to
  the new one, by the owner or a manager (`/members/{id}/contact…`) or by
  the person on My profile (`/me/contact…`). _Phase 2 dropped the code for
  the owner or a manager (below); My profile still needs one._ "Someone else logs in with
  that" is answered only after the right code, so the code request answers
  the same either way; the unique index catches two saves at once (409).
- **The other-home rule:** the owner or a manager can't change the log-in of
  a member who is in another home, active or past (403); only the person
  can, from My profile. Checked again on save and on remove, not only when
  the code is sent. Served by `ix_membership_person_id`.
- **Scoped code keys:** change codes live under
  `otp:change:{person_id}:{contact}` with their own wrong count and lock, so
  a change code can't log in and a log-in code can't confirm a change. The
  once-a-minute, 5-an-hour send limit (`otp:sent:{contact}`) is shared.
- **Ending sessions:** each session is listed in
  `person_sessions:{person_id}`. A change or removal ends all the person's
  sessions (owner or manager) or all but this browser's (My profile);
  adding one ends none. A session refresh writes only while the session
  still exists (`SET … XX`), so a request in flight can't bring an ended
  session back (B25, security review).
- **Notices:** an addition or change is sent to the existing phone or email
  (the new one partly hidden) and to the new one; a removal to the one
  removed. Every change is a `change_log` row in each of the person's homes.

## Decided in Phase 2

- **WarpDrive cache rule** (replaces Phase 1's `SkipCache` on every
  request, user's choice 28 Nov 2026): records live in the store with the
  default cache policy. Under 1 minute old a list is used with no request;
  1 to 4 minutes, it is shown at once and read again in the background;
  after 4 minutes, the page waits for a new read (`FRESH_FOR_MS`,
  `KEPT_FOR_MS` in `services/store.ts`). A save's answer updates the cache
  (`addToList`, `updateIfRead`) instead of reading the list again; other
  lists it changes are marked stale (`markStale`). The cache key includes
  the home and the person, and log-out clears it. A page reads only what it
  shows; a popup or form reads its own data when it opens. Nested routes
  share the parent's model (`modelFor`), so moving between a list and a
  record's page reads nothing.
- **Rent as rows from a month:** `room_rent` and `home_rent` (the
  landlord's rent, with a reason for each change), so a month always uses
  its own rent (FR-51). A rent change is this month or the next; next
  month's is "still to come" and can be removed.
- **Each pays = the room's rent ÷ the people in it now** (BR-3); beds are
  only a cap. Under **Everyone equally** (`home_rent_basis`, from a month)
  the landlord's rent is divided by everyone who shares it.
- **Rooms by month:** `room_assignment` rows start and end on a month's 1st;
  next month's is a plan. A member with no room shares nothing unless the
  owner includes them (`expense_share`, from a month); the others who share
  cover the rest.
- **Rules versions from a date:** `home_rules_version`, no row until the
  first save; a joiner gets the version in force on their join date.
- **What members see:** all six Home settings pages read-only. The API
  sends members no phones, emails or ID documents of others, the landlord's
  name only, and the phones of current contacts other than the landlord.
- **Edit rights:** the owner alone changes Home & landlord, Home rules, how
  rent is shared, roles and who shares without a room; the owner or a
  manager changes rooms and who lives in them, contacts, bills and members.
  The owner or a manager changes a member's phone or email with no code
  (agreed 4 Dec 2026); changing your own always needs a code, and is 403
  from Members.
- **File storage, as built:** a private bucket; the API makes an
  `attachment` row and a presigned POST whose policy fixes the key
  (`homes/<home_id>/<attachment_id>`), the content type and the size range.
  The browser uploads straight to storage, then the record that uses the
  file checks it arrived with that type and size (`ready`). Views are
  presigned GETs for 5 minutes, after a per-purpose rule on who may see the
  file. Upload links last 10 minutes; unfinished uploads older than 24 hours
  are removed by `python -m app.modules.files.cli clean-up`.
- **Upload purposes and limits:**

  | Purpose            | Types                 | Most  | Who uploads             | Encrypted (SSE-KMS) |
  | ------------------ | --------------------- | ----- | ----------------------- | ------------------- |
  | `profile_photo`    | JPEG, PNG, WebP       | 5 MB  | Anyone for themselves   | No                  |
  | `id_document`      | JPEG, PNG, WebP       | 5 MB  | Owner or manager        | Yes                 |
  | `contact_photo`    | JPEG, PNG, WebP       | 5 MB  | Owner or manager        | No                  |
  | `contact_document` | PDF, JPEG, PNG, WebP  | 10 MB | Owner or manager        | Yes                 |
  | `home_photo`       | JPEG, PNG, WebP       | 5 MB  | Owner                   | No                  |
  | `room_photo`       | JPEG, PNG, WebP       | 5 MB  | Owner or manager        | No                  |

  A member sees their own ID on My profile but can't change it. A home and
  a room have at most 5 photos each.
- **MinIO locally:** Chainguard's MinIO image in Compose, with its built-in
  KMS key (`MINIO_KMS_SECRET_KEY`, named by `S3_KMS_KEY_ID`) and a console on
  `MINIO_CONSOLE_PORT`. Buckets have no anonymous access and are encrypted
  by default. Tests use their own bucket, `S3_TEST_BUCKET`, emptied after
  each test.

## Decided in Phase 3

- **Sessions are the home's own:** rows with a name, an order, on or off,
  a closing time and a weight by month (`meal_session_weight`, like rent:
  a month uses the latest row started). The owner or a manager changes
  them on Home rules; at least one stays on; a removed session keeps its
  past meals.
- **The lock:** a member changes only today's own meals directly, until
  the session's closing time or its confirmation, whichever comes first;
  later days through Plan days, up to the end of this month; earlier days
  and locked sessions through a change request. The API keeps every one of
  these rules, not only the web. The closing time locks members only: the
  owner and managers change any day of any month offered.
- **Confirming:** the owner or a manager confirms a session of today or an
  earlier day (the web per session, a range only through the API), and can
  undo it before the session's closing time. Only confirmed sessions count
  as billable meals: (own + guests) × the month's weight; home guests are
  cooked for, never billed. Cook for = own + guests + home guests.
- **Change requests:** one open per meal; approving changes the meal in the
  same transaction; after any answer the member can ask again. The list is
  read fresh on every visit (others change it), shown as Change requests on
  Meals and Needs you on Home.
- **Defaults read live, written at confirm:** a member's own default beats
  the home's (1 per session from the start); a default counts on today and
  earlier days where nothing was set, never on a later day; confirming
  writes it as entries, so a later default change never moves a confirmed
  day.
- **Eating or not eating** is `sure_at` plus the count; **Plan days**
  writes one entry per date and session (for me, everyone or chosen
  members, for the owner and managers), skipping confirmed and locked
  sessions; **undo** deletes the entry so the default counts again.
- **Small answers, nothing read again:** a save, a plan, an undo, a
  confirm and an approval answer what changed (the cell, today's meals,
  the grid's changed cells and totals), and the web applies it to the
  cached data. The API groups planned runs (`GET /meal-entries/planned`);
  the owner and managers get everyone's.
- **Totals from PostgreSQL:** day, column and month totals and billable
  meals are summed in the database and sent as decimals; the web never
  adds meals up. Cost per meal waits for groceries (Phase 4).
- **gzip:** the API compresses answers over about 1 KB
  (`GZipMiddleware`, `GZIP_MINIMUM_SIZE`); a month's grid goes from about
  41 KB to under 2 KB.
- **The meals module** has more than the four usual files: `eating.py`
  (plan, undo, planned runs), `requests.py` (change requests) and
  `defaults.py` beside `service.py`.

## Decided in Phase 3b

- **Phones and emails for current members:** every member sees the other
  current members' phone and email (Members and a member's page); past
  members and ID documents stay with the owner and managers.
- **Stays are corrected in place** (`accounts/stays.py`): a stay's start
  and last day are changed, kept in `change_log`; stays never overlap (one
  may end the day the next starts); the first stay's start is the join
  date, one rule for the Stays card and the Edit form.
- **Undo a leaving joins two stays into one row** (the later deleted, kept
  in `change_log`); on the last stay it reopens it, the member active
  again with the room stay and shares that ended that day; refused when
  that room is full now or an active member has their name.
- **Meals follow a corrected stay:** the days added take the own and guest
  meals the owner or manager enters, an entry for every day before today
  and session that is on, 0 included; today and later count usual meals;
  the days removed lose their meals and pending requests. Deactivate from
  a past day removes later meals too. Totals are sent as decimals.
- **A stay change answers with the member,** so the web sets their row
  with no second read; the stays read is marked stale.
- **A save that replaces a cached read** (rooms, home rules, meal
  sessions, default meals) is sent under a key of its own; only a success
  is copied to the read (`Store.request`), because WarpDrive keeps a
  refusal under the request's key and it emptied the page.

## Decided in Phase 3c

- **Away days are `absence` rows** (`meals/away.py`), `first_day` to
  `last_day`, both counted, at most 92 days. Only approved rows make
  someone away. They are changed in place, and cancelling keeps the row
  (`cancelled`); every change is in `change_log`. Overlap is checked in the
  service under the member's row lock (no `btree_gist`).
- **Meals follow as entries:** on each away day every session that is on
  becomes own 0 with the Not eating mark (✗), guest meals kept; today's
  closed or confirmed sessions are left for a member and listed. One guard
  where defaults are read means a default never counts on an approved
  away day (the live count, confirming, a session turned on). Billing
  still reads only `meal_entry`.
- **Back to the usual meals:** days that stop being away are put back with
  Undo on unconfirmed days, and get the default written on confirmed ones.
- **Who may change them:** a member their own, from today on (the past part
  stays); on an away day a member's own change, ✓ and ✗ are refused and
  Plan days skips the day (`away`). The owner and every manager manage
  anyone's, past days included, the owner's too.
- **Past days are a request:** a member's away days that start before
  today are one `pending` row, answered on Needs you and Change requests;
  approving writes the meals as an owner's add does. Requests carry no
  guest meals.
- **Guest meals over the range:** a count per session is written on every
  away day (for a member, today and later); left empty, saved ones stay.
- **Everyone sees it with no extra read:** `GET /meals/today` gives `away`
  (today to the end of this month, of those living here today) and
  `my_planned_until`; `GET /members` gives `away_until`; the grid's members
  give `away`. Every away, plan and undo answer carries what Home and the
  cached grid need (`todayWithAway`, `gridWithAway` in `utils/away.ts`); a
  grid save of my own later day marks today's meals stale.
- **Home's I'm away… and Plan days… show their state in words and a
  tint** ("· until 9 Dec"), not `aria-pressed`: they open a dialog, they
  don't toggle.

## Decided in Phase 4

- **One `ledger` module** holds every money entry (groceries, money put in,
  money given, handovers), the funds and their keepers. It replaces the
  planned `groceries` and `payments` modules; Phases 5 to 8 read and add to
  the same entries. The cost per meal stays in `meals`, which reads the
  month's groceries from `ledger`.
- **The client makes an entry's id** (UUIDv7): a save sent twice is saved
  once and answered with the saved entry; the same id with other values is
  refused (409). The form keeps its id until the save succeeds.
- **Cash is never stored.** Each holder's and shopper's cash is summed from
  entries. Waiting money is locked with whoever sent it and is nobody
  else's until confirmed.
- **Nobody spends more than they hold:** every spend, give and handover sums
  the spender's cash under a lock on their `membership` row, so two saves at
  once can't both pass.
- **Whose turn it is** comes from one function, `waits_for`: the shopper for
  money given; for money put in that someone else recorded, the member, then
  the holder; the receiver for a handover. The owner or a manager confirms
  groceries.
- **Entries are edited only while they wait.** An edit updates the row and
  replaces its priced items, with the old values in `change_log`. A
  confirmed entry's values never change; groceries can be deleted with a
  reason, which marks the row `deleted` and keeps it.
- **Confirming names the version seen:** Confirm sends the entry's
  `updated_at`; one edited since is refused (409) and shown again, so nobody
  confirms an amount they didn't see (security review, 22 Dec 2026). An
  edit always sets `updated_at`, as items aren't on the entry's row.
- **Money is worked out in the backend only:** `Decimal`, `numeric(12,2)`,
  sent as text. The web formats it. The one agreed exception is the running
  sum shown while typing priced items; the backend's sum is the one saved.
- **A save answers with what it changed** (`SavedEntryOut`: the entry, the
  changed funds, what each member can spend, the month's total), so the page
  doesn't read them again.
- **Each page asks only for what it shows:** Expenses' pages each read their
  own data, a form's lists are read when it opens, and Home's cards load by
  themselves, with a placeholder and **Try again**.
- **After a log-out or an ended session** the log-in page that opens doesn't
  ask `/me`: it could only answer 401.
- **Backend tests run on 8 workers** (`pytest-xdist`; 4 until Phase 6), each
  with its own test database.

## Decided in Phase 5

The shapes are in
[data-model.md → Bills, payments, returns and corrections](data-model.md#bills-payments-returns-and-corrections-agreed-22-dec-2026);
these are the choices later phases build on.

- **A payment in is money put into the home fund** (`fund_in`) with a
  purpose (rent, prepaid, postpaid, general) and a method. It keeps Phase
  4's confirmations; there is no separate payment kind.
- **A bill owed is a `bill` row; a bill paid on the spot is only an entry.**
  What is left of a bill is summed from its payments, never stored, and a
  payment is capped by it under a lock on the bill's row.
- **Bills to pay works out what nobody has entered:** Landlord rent and
  bills with a default estimate show until the month has a bill, or a bill
  paid, of that kind. Nothing is stored until someone enters or pays it.
- **A correction is a new version** of its entry (`original_id` names the
  first). Confirming it marks the old version `replaced` in the same
  transaction, and two unique indexes allow one counting version and one
  waiting correction.
- **What counts is one expression, `COUNTED`,** in `ledger/service.py`:
  confirmed entries, and waiting ones except corrections. Every sum of cash
  uses it.
- **A return mirrors what it returns:** its amount is the money back, which
  lowers the pocket part first; the rest goes back to the cash it came from.
  Totals subtract it.
- **A refund works as money given does:** locked in the payer's cash until
  the member confirms it. One not received stays rejected; the payer records
  a new one.
- **A rejected entry is sent again in place,** with a new receipt. It never
  counted, so nothing confirmed is overwritten.
- **An edit's body is tagged by kind,** so a refusal names its fields
  `body.<kind>.<field>`; the web's entry forms read them with
  `entryRefusal`.
- **Money has two places on the web, with one form each.** Expenses is money
  that left the home (Add expense); Funds is money still in someone's hands
  (Move money). The open form is in the address (`/expenses?add=bill`,
  `/funds?move=give`), so any page can link straight to it.
- **A one-off bill is a Household bill with its name in `note`.** The API
  sends the name to show (`bill_name`, and `name` on a bill), so the web never
  works it out.
- **`new_bill` saves a bill to our bills with its entry,** in one request and
  one transaction: both or neither. The bill is added last, after every check,
  so a refused entry adds nothing.
- **A list sends rows; an entry's own page reads the whole entry.** History,
  receipts, returns and what can be spent come only from
  `GET /entries/{entry_id}`.
- **A long list comes in pages of 30 with a cursor,** made from the last
  row's day, time and id, so nothing is repeated or missed when a row is added
  meanwhile. The API filters and sums; the web never adds up a list to show a
  total, as it holds only a part of it.
- **A save answers with everything it changed** (the entry, its funds, the
  month's totals), and the web puts that in its cache. No list is read again
  after it, unless a filter is on: only the API knows whether the row fits.
- **What a form offers has its own small answers,** `GET /entries/choices` and
  `GET /entries/spendable`, kept in the web's cache and marked stale by our own
  changes. Contacts there have no phone or photo.
- **Any fund gives money for anything and pays for anything.** Money given is
  counted per fund, not per purpose. A fund the home made is closed, never
  deleted, and only with nothing left in it, given out or waiting.
- **An expense paid by several people is one entry per part,** joined by
  `split_id`, so every sum over entries stays as it was. `lock_expense` locks
  the first part before the others, and one decision covers them all; a return
  or a correction is of one part.
- **Rows are always locked in one order:** the entry, then the people by id,
  then the bill and the fund. Payments only share the fund's row; renaming or
  closing it locks it alone. A new money action follows the same order, so
  two saves never wait for each other forever.

## Project conventions

Every phase follows this layout. Update this section when a convention changes.

| Directory                                   | Holds                                                                                                                                                                                      |
| ------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `backend/app/main.py`                       | FastAPI app, middleware, exception handlers; `api_router` mounted at `/api/v1`                                                                                                             |
| `backend/app/api/api_v1.py`                 | Registers every module router; `deps.py` holds the log-in and role dependencies (`current_person`, `current_membership`, `require_role`, `OwnerDep`, `OwnerOrManagerDep`)                  |
| `backend/app/core/`                         | `config.py` (settings from env vars), `database.py` (engine, `get_session`), `router.py` (`CoreRouter`), `schemas.py` (`StandardResponse`), `exceptions.py` (error handlers), `utils.py`   |
| `backend/app/modules/<module>/`             | `models.py`, `schemas.py`, `service.py`, `router.py` per module: `accounts`, `homes`, `history`, `contacts`, `files`, `meals`, `ledger`, `bills`, `statements`, `deposits`, `inbox`, `messaging` |
| `backend/app/utils/`                        | Shared helpers used by several modules                                                                                                                                                     |
| `backend/alembic/`, `backend/alembic.ini`   | Alembic migrations (`alembic/versions/`) and config                                                                                                                                        |
| `backend/tests/<module>/`                   | That module's tests                                                                                                                                                                        |
| `backend/pyproject.toml`, `backend/uv.lock` | Python dependencies (uv)                                                                                                                                                                   |
| `web/app/data/`                             | The whole web data layer: `config.ts`, `handlers/` (errors, auth, envelope), `builders/<resource>.ts`, `lifetimes.ts`, `types/api.generated.ts` (never edited by hand)                     |
| `web/app/models/`                           | WarpDrive Model classes, one per resource                                                                                                                                                  |
| `web/app/services/`                         | Store, session, current home                                                                                                                                                               |
| `web/app/routes/`, `web/app/templates/`     | Thin: load data, guard access, compose components; everything behind login under `authenticated/`                                                                                          |
| `web/app/components/ui/`                    | Domain-free design system (button, field, card, modal); the only place with Tailwind class lists                                                                                           |
| `web/app/components/layout/`                | Page shell, sidebar, navbar                                                                                                                                                                |
| `web/app/components/<feature>/`             | One folder per feature (`meals`, `expenses`, `funds`, …)                                                                                                                               |
| `web/app/utils/`                            | Pure functions, no Ember imports (money formatting, dates)                                                                                                                                 |
| `web/app/styles/app.css`                    | Tailwind import and `@theme` tokens from `colivo-design/README.md`                                                                                                                         |
| `web/tests/`                                | `unit/`, `integration/components/`, `acceptance/` (MSW), `helpers/` (`msw.ts`, `login.ts`, factories)                                                                                      |
| `web/e2e/`                                  | Playwright end-to-end journeys against the real backend                                                                                                                                    |
| `mobile/lib/features/<feature>/`            | Flutter screens, state and widgets per feature                                                                                                                                             |
| `mobile/lib/core/`                          | API client, auth, theme                                                                                                                                                                    |
| `mobile/test/`                              | Flutter tests                                                                                                                                                                              |
| `api/openapi.json`                          | Exported API contract — never edited by hand                                                                                                                                               |
| `infra/`                                    | Dockerfiles (`backend.Dockerfile`: `dev` and `prod` targets), the Postgres init script, deploy scripts; `compose.yaml` is at the repo root                                                 |
| `colivo-design/`                            | Screen designs and `requirements.md`                                                                                                                                                       |
| `specs/`                                    | Mission, roadmap, tech stack, testing, data model (`data-model.md`, the living schema) and one folder per phase                                                                            |

Rules:

- A new endpoint goes in its module's `router.py`, with request and response
  models in `schemas.py` and tests in `backend/tests/<module>/`; a new module
  is registered in `app/api/api_v1.py`.
- Routers use `CoreRouter`, never plain `APIRouter`. Each endpoint calls
  `set_response_message(request, ...)`, sets the status code on the injected
  `Response`, and declares its response model as the return type.
- Business rules live in `service.py`; routers only parse input, check the
  role and call the service. Services raise `StarletteHTTPException` and
  commit explicitly.
- Only `models.py`, `service.py` and `app/core/database.py` touch SQLModel;
  the session comes from `Depends(get_session)`, and every money change runs
  inside one database transaction.
- New models are imported in `alembic/env.py` so autogenerate sees them.
- Tables, columns and constraints follow [data-model.md](data-model.md);
  a schema change not agreed there is agreed with the user first. One
  migration per `plan.md` group; a migration merged to `main` is never edited.
- Money columns are `Decimal` with `sa_type=Numeric(12, 2)`, never `float`;
  timestamps are timezone-aware (never `datetime.utcnow`).
- Config is read only through `app.core.config.settings`, never `os.environ`.
- Every query is scoped to the current **home**; a member never sees another
  home's data.
- After changing an endpoint, export `api/openapi.json` and regenerate the web
  types (`make api-types`) and the mobile client; CI fails if the contract is
  out of date.
- Ember pages and Flutter screens call the API only through their data layer
  (`web/app/data/` via `store.request`, `mobile/lib/core/`).
- Web dependencies point one way: routes → components → services → data →
  utils, enforced by `eslint-plugin-boundaries`. `components/ui/` never
  imports a feature folder. The full rules are in the `ember-scaffold` skill.
- Web: event handlers on classes are `@action` methods (from `@ember/object`),
  as in the Ember guides; not arrow-function fields.
- Web: no hex colours or one-off sizes in components (tokens only); tests
  select elements by `data-test-*`, never by CSS class.
- Names: Python `snake_case`; Ember files `kebab-case`, classes
  `PascalCase`; Dart files `snake_case`, classes `PascalCase`; URLs and JSON
  fields `snake_case`.
- Words follow the design: home, owner, fund keeper, grocery fund, home fund,
  cost per meal, deposit, credit.
- Config comes from environment variables (`.env`, with `.env.example`
  committed); never hardcode secrets.

## API response format

Every response, success or error, uses the scaffold's `StandardResponse`
envelope:

```json
{ "success": true, "message": "Home created", "data": { "id": "…" } }
{ "success": false, "message": "Validation Error", "errors": ["body.name: Field required"] }
```

- `CoreRouter` wraps each endpoint's return value in the envelope, and the
  handlers in `app/core/exceptions.py` give errors the same shape.
- `CoreRouter` also declares `StandardResponse[<model>]` as the response model,
  so `api/openapi.json` and the generated clients see the real wrapped shape.
- `message` is set with `set_response_message`; error details go in `errors`
  as a list of strings; empty fields are left out.

| Code | When                                         |
| ---- | -------------------------------------------- |
| 200  | GET, update or delete succeeded              |
| 201  | Create succeeded                             |
| 400  | Request breaks a business rule               |
| 401  | Not logged in                                |
| 403  | Logged in, but the role may not do this      |
| 404  | Not found, or belongs to another home        |
| 409  | Duplicate or conflicting change              |
| 422  | Input fails validation                       |
| 429  | Too many tries; `data` says how long to wait |
| 500  | Unexpected error                             |

## Validation

pytest, Ember QUnit and Flutter tests are how we validate every change. Work
isn't done until they pass.

- `make test` runs every suite once. Use it before committing and in CI.
  Per part: `cd backend && uv run pytest`, `cd web && pnpm test`,
  `cd mobile && flutter test`.
- Watch mode: `uv run ptw` (backend), `pnpm start` then `/tests` (web).
- Every behaviour is built test-first. The process, test levels, settings
  and rules are in [testing.md](testing.md); the `/tdd` skill runs it.
- Fast loop: `make test-fast` (unit + integration, no `slow` tests).
- Each phase's behaviours are listed in its `validation.md` and written as
  tests in the relevant `tests/` folders.
- Run `make lint` and `make format-check` alongside the tests: Ruff and
  pyright (backend); ESLint, ember-template-lint, Stylelint, Glint and the
  Playwright files' type check (web); Ruff format and Prettier;
  `make backend-migrations-check` runs `alembic check`. Mobile adds
  `flutter analyze` and `dart format --set-exit-if-changed`.
- CI (`.github/workflows/ci.yml`) runs the same `make` targets, only for the
  parts that changed (everything on `main`); a pull request merges only when
  the `CI OK` check is green.

## Responsive design

Every page's UI must be responsive. This section is the single standard that
all feature specs reference.

- **Mobile-first:** build for a 360px phone first; `colivo-design/mobile/`
  shows the phone layout.
- **Breakpoints:** 640px (large phone), 768px (tablet), 1024px (sidebar
  appears), 1280px (wide desktop); `colivo-design/web/` shows the desktop layout.
- **Supported widths:** 320px to wide desktop, no horizontal page scroll.
- **Fluid layout:** flex and grid with wrapping; side menus stack on top on
  small screens; wide tables scroll inside their own box.
- **Touch:** tap targets at least 44×44px; nothing depends on hover alone.
- **Viewport:** never disable zoom.
- **Verification:** every phase with UI is checked at 320px, 768px, and 1280px.
  The Flutter app is checked on a small phone (360×640) and a large phone.

## Known limitations

Add each one as it's discovered: **<Area>:** <limitation>.

- **End-to-end tests in CI:** not run there; they need the whole stack.
  `make test` runs them locally. Add to CI with the deploy work (Phase 9).
- **Base image:** `python:3.14-slim` carries Debian packages with known
  vulnerabilities. Rebuild on the latest base and scan images in CI
  (Phase 9).
- **Dev container:** has no test tools (`--no-dev`); run tests on the host
  (`make test-fast`), not with `docker compose exec backend pytest`.
- **Redis timeout:** the 2 s `socket_timeout` applies to every command; a
  future blocking command (e.g. a job queue) needs its own client.
- **OpenAPI wrapping:** `CoreRouter` relies on FastAPI merging a route's
  `responses` with its return model's schema; test T6.1 pins it.
- **Playwright on Fedora:** uses Playwright's fallback Ubuntu build of
  Chromium (Fedora isn't officially supported); fine for local runs.
- **Shell styling:** the app shell's Tailwind classes live in
  `components/layout/`, not only `components/ui/`.
- **No real SMS or email provider:** only the development notifier, so
  production can't start yet (B40); a provider is chosen by Phase 9.
- **Sessions in Redis:** flushing Redis logs everyone out (no data is lost).
- **Same site in production:** `SameSite=Lax` cookies need the web app and
  the API on one site (e.g. `app.` and `api.` of one domain), Phase 9.
- **Anyone can be added to a home:** an owner or manager can add any phone
  or email; the person then sees that home in their list and gets an SMS.
  Nothing about them is revealed (security review, 23 Nov 2026).
- **Picker after every log-in:** a person in several homes always chooses
  after logging in; the last home is only where a new tab starts.
- **An owner or manager can take over a member in no other home:** they
  can set a phone or email they control (with no code since Phase 2) and
  log in as that member. The member is told on their existing phone or email. Members in
  another home are protected by the other-home rule (Phase 1c).
- **The read-only Edit tab hints at another home:** it tells the owner or a
  manager that a member is in some other home, though never which one
  (Phase 1c).
- **Sessions from before Phase 1c:** sessions are listed in
  `person_sessions` only when created or used, so one left unused across
  the Phase 1c deploy wouldn't be ended by a log-in change. Nothing is
  deployed yet (B40), so no action; a deploy that keeps old sessions would
  need a one-off backfill (security review, 23 Nov 2026).
- **No map picker:** a home's address is text only (FR-57) until a later
  phase.
- **A room's rent edit corrects it in place** (kept in `change_log`) until
  Phase 6's dated rent revisions; the landlord's rent already changes by
  month.
- **The upload clean-up isn't scheduled:** `clean-up` is run by hand until
  background jobs are chosen.
- **No landlord replacement:** a home has one landlord, edited in place;
  marking them as left and adding a new one comes later.
- **No limit on texts for adding a member or changing a contact:** log-in
  codes are limited to 5 an hour per phone or email, but adding a member and
  the owner or a manager changing a phone or email send a text each time.
  Nothing is sent while only the development notifier exists; a per-home
  limit is added with the SMS provider (security review, 6 Dec 2026).
- **Not test-driven, checked by hand:** countdowns ticking, layout at each
  width, focus after "Create my own home", the dialog's keyboard behaviour.

- **Meals, no bulk day edit:** the owner and managers change a day cell
  by cell, or with Plan days for everyone (own meals only).
- **Plan days sets own meals, not guests:** a member adds a guest on the
  day.
- **Planning stops at the end of this month,** for everyone.
- **Past days are confirmed per session on the web;** a range only through
  the API.
- **No defaults by day of the week.**
- **No month close yet:** the owner and managers can change any month
  offered until Phase 6.
- **A member asks about an earlier day from the grid, not from Home.**
- **Requests update when a page opens:** a page left open doesn't show a
  new request or an answer until it is opened again; notifications come
  with the Inbox (Phase 8).
- **A day outside a stay can't hold a meal:** a stay entered by mistake
  is corrected on the Stays card (Phase 3b).
- **Stays (Phase 3b):** no stay can be added in the middle of the past (a
  member away for a while who was never deactivated): only existing stays
  are changed and joined. A member doesn't see their own stays. The member
  isn't told of a correction until the Inbox (Phase 8). Corrections to a
  closed month wait for month close (Phase 6). The Edit form's join date
  asks for no meals: days it adds are 0.
- **The Deactivate dialog doesn't say** that meals from a past day are
  removed.
- **Only groceries are deleted.** Money put in, money given, handovers,
  bills paid, returns and refunds aren't: each needs a check that nobody's
  cash goes below ৳0 (later).
- **Paying from a fund:** an entry has one shared source plus the pocket,
  and only cash the payer holds or was given. More sources or people are parts
  of one expense, 10 at most.
- **Going back below `a94e6d2c70f3` (new funds) stops** when a new fund paid
  for groceries with priced items, or for something later returned or
  corrected: those rows still name its entries. Nothing is lost, as the whole
  step is undone; delete them first.
- **Corrections (Phase 5):** money given, handovers, returns and refunds
  can't be corrected; a correction keeps the entry's kind, so groceries that
  should be a bill are deleted and entered again. A member can't ask for a
  confirmed entry to be removed; the owner or a manager deletes it.
- **Free to spend is all the home fund's cash** its holders have, until
  Phase 7 sets deposits aside.
- **Earlier months' unpaid bills are worked out live** until month close
  carries them over (Phase 6).
- **A refund above the member's balance gives no warning:** balances come
  in Phase 6.
- **Nobody is notified of money entries** until the Inbox (Phase 8); Home's
  Needs you and Your entries show them when Home is opened.
- **Who added an entry shows their role now,** not the role they had when
  they added it.
- **An uploaded file can be replaced for 10 minutes:** its upload form
  works until it expires, even after the file is checked, so a sender could
  swap a receipt just confirmed for another of the same type, no bigger. It
  has been so for every upload since Phase 2 (security review, 22 Dec 2026).
- **Away days (Phase 3c):** none without a last day (a member away for
  good is deactivated); no guest meals on a request; nobody is told of
  away days or a request's answer until the Inbox (Phase 8); away days
  reaching into a closed month wait for month close (Phase 6); away days
  aren't trimmed when a stay is shortened or a member deactivated (days
  outside a stay are never read); Home's away line looks to the end of
  this month only.

## Deferred decisions

- **Mobile project structure** (scaffold, layout and tooling for
  `mobile/`) — decide before the first phase tagged `[mobile]`.
- **Background jobs:** Celery + Redis recommended; FastAPI background tasks or
  ARQ are lighter alternatives.
- **Flutter state management** (Riverpod, Bloc, or other) — decide before
  Phase 10.
- **SMS provider** for one-time codes in Bangladesh, and the email provider.
- **Deployment target:** AWS (EC2 + RDS + S3) or another host — decide by
  Phase 9.
- **Error tracking and monitoring** — decide by Phase 9.
