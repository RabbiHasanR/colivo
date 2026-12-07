# Colivo — Testing (TDD)

Every behaviour in Colivo is built test-first. Specs say **what** to build
(`specs/<date>-<slug>/`); this file has the rules every task follows. The
details live in:

- [testing-workflow.md](testing-workflow.md): gates, the build order of a
  `plan.md` group, the `tests.md` format and reporting (`/tdd`,
  `/feature-spec`).
- [testing-backend.md](testing-backend.md): backend settings and test levels.
- [testing-web.md](testing-web.md): web settings, test levels and screens.

## Commands

| Command             | Runs                                                                      |
| ------------------- | ------------------------------------------------------------------------- |
| `make test-fast`    | `backend-test-fast` + `web-test-fast` (no end-to-end)                     |
| `make test`         | Every suite, end-to-end included                                          |
| `make lint`         | Ruff + pyright (backend); ESLint, template lint, Glint (web)              |
| `make format-check` | Ruff format (backend); Prettier (web)                                     |
| `make api-types`    | Regenerates `web/app/data/types/api.generated.ts` from `api/openapi.json` |

Before every commit: `make test-fast`, `make lint`, `make format-check`.

## Core rules

1. **Test first.** No behaviour is added or changed unless a failing test
   requires it. Refactoring, configuration and scaffolding are not behaviour.
2. **See it fail.** Run each new test before writing code; it must fail for
   the expected reason (not an import error or a broken setup).
3. **Minimum code.** Write only enough to pass the failing test.
4. **Refactor on green.** Clean up only while every test passes, then rerun.
   The current acceptance test (xfail or `test.todo`) is the only test
   allowed to stay red, and only one is red at a time.
5. **One test at a time.** One behaviour, one test, one cycle.
6. **Test behaviour, not implementation.** Tests use public entry points
   (service functions, endpoints, rendered components, routes) and survive
   internal refactors.
7. **One behaviour, one test.** Don't test the same behaviour twice, in one
   layer or across layers.
8. **Independent tests.** Each test sets up its own data and passes alone or
   in any order.
9. **Never weaken a test to get green.** Don't delete, skip or loosen a
   failing test. If a test is wrong, say why and ask first.
10. **Logic out of the edges.** Business rules live in `service.py`; routers
    and models stay thin. On the web, routes and templates stay thin and
    logic lives in `utils/` and services (see
    [tech-stack.md → Project conventions](tech-stack.md#project-conventions)).
11. **Fast tests stay fast.** Inside each part's time budget; slow tests are
    tagged or live in `web/e2e/`.
12. **Pin legacy code first.** Before changing untested code, write
    characterisation tests that record what it does now.

Many unit tests, fewer integration tests, one end-to-end test per phase.
Business calculations are tested only in the backend; the web tests that it
shows what the API returns and handles 400, 403, 404, 409 and 422.

## Test format

Name each test after the behaviour. Structure it as GIVEN / WHEN / THEN, with
one action per test:

```python
def test_cost_per_meal_divides_grocery_spend_by_total_meals(session):
    """
    GIVEN grocery spend of 3000.00 and 60 meals in the month
    WHEN  cost per meal is calculated
    THEN  it is 50.00
    """
```

Several bad inputs for one rule go in one parameterised test
(`@pytest.mark.parametrize`, or a loop over cases in QUnit). Web tests select
elements by `data-test-*`, never by CSS class. Acceptance marks:
`@pytest.mark.xfail(strict=True, reason="acceptance: …")` and
`test.todo('acceptance: …', …)`.

## Mocks, data and coverage

- **Mock only external services.** Backend: SMS, email, third-party APIs;
  PostgreSQL and Redis are real (from Compose, never SQLite). Web: the
  Colivo API, through MSW only. Never mock Colivo's own modules.
- **Fresh state per test:** each backend test runs in a rolled-back
  transaction; web MSW handlers are reset after every test.
- **Readable data:** small, obvious values that make the expected result
  easy to check.
- **Schema validation:** trust Pydantic; one 422 test per endpoint is enough.
- **Coverage is a guide:** below about 70%, look for untested behaviour.
  Never write tests only to raise the number.

Ask before adding a dependency, changing an existing test, or when a
requirement is unclear.

## Done means

- Every selected test in `tests.md` was seen failing first and is now ✅.
- Every acceptance test passes with no xfail or `test.todo` mark.
- Error, permission and home-scoping cases are tested.
- Fast tests are inside each part's time budget; slow tests are tagged.
- `make lint` and `make format-check` pass.
- `make test` passes with no skipped or weakened tests.
