# Colivo — Testing: workflow

How a phase is specified and a `plan.md` group is built (`/feature-spec`,
`/tdd`). The rules every task follows are in [testing.md](testing.md).

## Workflow

### Spec time (`/feature-spec`)

**Gate 0:** when a phase changes tables, its data model is discussed and
approved with the user first, then recorded in [data-model.md](data-model.md).
Its database rules become behaviours.

`validation.md → ## Behaviours` lists every behaviour as a numbered plain
sentence (`B1`, `B2`, …), including error and permission cases. One list
covers backend and web. **Gate 1:** the user approves this list with the
spec. No test cases yet; they depend on the design and would go stale.

### Build time (`/tdd`, one `plan.md` group per run)

Groups are built one at a time, and inside a group the backend comes first,
then the API contract, then the web. Not the whole backend of a phase first:
API mistakes show up while the code is fresh, and every group is demoable.

```text
0. Design sketch (backend + web) ............................ user confirms
1. tests.md: the group's backend AND web test cases .......... GATE 2

── BACKEND ─────────────────────────────────────────────────
2. Acceptance test (integration) → run → red → xfail(strict=True)
3. Per behaviour, one test at a time:
     red → green → refactor → tick in tests.md
     behaviour done → test-fast, lint, format-check → commit → STOP for review
4. Acceptance passes → remove xfail → make test-fast

── CONTRACT ────────────────────────────────────────────────
5. Export api/openapi.json → make api-types → commit chore(api): …

── WEB ─────────────────────────────────────────────────────
6. Acceptance test (web acceptance, MSW) → run → red → test.todo
7. Per behaviour, one test at a time:
     red → green → refactor → tick in tests.md
     behaviour done → test-fast, lint, format-check → commit → STOP for review
8. Acceptance passes → remove test.todo → make test-fast

Last group of the phase → end-to-end test → validation.md in full
```

Details:

- **Red/green runs** use the part's fast tests (`make backend-test-fast` or
  `make web-test-fast`). Before each commit, run `make test-fast`,
  `make lint` and `make format-check`.
- **Commits:** one per behaviour per part, e.g. `feat(accounts): lock log-in
after 5 wrong codes` and `feat(web): show locked log-in message`. No
  Co-Authored-By or AI attribution lines.
- **A behaviour can have tests in both parts.** Its backend tests run in the
  backend half and its web tests in the web half.
- **If the web needs an API change,** go back to the backend: a red test,
  the fix, then the contract step. Never work around the API in the web.
- **Backend-only groups and phases** skip steps 5–8.
- **The schema follows the agreed data model**
  ([data-model.md](data-model.md), agreed at Gate 0). A test adds a column or
  table only in the agreed shape, in the group's one migration. If a test
  shows the model is wrong, stop and ask; never change the schema silently.
- **Database rules are behaviours.** A unique, check or foreign-key rule
  gets its own test, like any other rule.

For a bug fix: first a failing test that reproduces the bug, then the fix.
The test stays as a regression test.

### `tests.md` format

```markdown
## Group 3 — Log-in

Backend acceptance: `backend/tests/accounts/test_api.py::test_member_logs_in_with_one_time_code`
Web acceptance: `web/tests/acceptance/log-in-test.ts` › member logs in with a one-time code

### B3 — Log-in locks after 5 wrong codes

- [x] T3.1 unit — `test_sixth_attempt_rejected_after_five_wrong_codes`
- [x] T3.2 integration — `POST /api/v1/auth/verify` returns 429 when locked
- [ ] T3.3 unit — `test_lock_expires_after_15_minutes` _(skipped: out of scope)_
- [x] T3.4 web integration — log-in form shows "Too many tries, wait 15 minutes" on 429
```

Levels: `unit`, `integration`, `web unit`, `web integration`,
`web acceptance`, `e2e`. `[x]` = selected at Gate 2. Done tests get ✅ after
the name. An unticked test keeps its line with the reason, so the decision is
recorded.

## Reporting

Each cycle is reported in this order, so the test-first sequence is visible:

1. The behaviour, in one sentence.
2. The new test, and the output showing it fails.
3. The code change, and the output showing all fast tests pass.
4. Any refactor, and confirmation that tests still pass.
