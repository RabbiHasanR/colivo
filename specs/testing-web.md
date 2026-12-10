# Colivo — Testing: web

Web settings, test levels and screens. The rules every task follows are in
[testing.md](testing.md).

## Web

The web follows the `ember-scaffold` skill
([tech-stack.md → Decided in Phase 0](tech-stack.md#decided-in-phase-0)).

| Setting                 | Value                                                                                                                        |
| ----------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| System type             | Web SPA (Ember, Vite build) consuming the Colivo API                                                                         |
| Language and framework  | TypeScript, Ember, `.gts` components, Glint, WarpDrive, Tailwind CSS v4                                                      |
| Test framework          | QUnit + `@ember/test-helpers`; MSW for the network; Playwright for end-to-end                                                |
| Fast tests              | `make web-test-fast` → `cd web && pnpm test`                                                                                 |
| End-to-end              | `make web-e2e` → `cd web && pnpm exec playwright test` (backend running)                                                     |
| Fast-test time budget   | Under 90 seconds                                                                                                             |
| Where tests live        | `web/tests/unit/`, `web/tests/integration/components/`, `web/tests/acceptance/`, `web/e2e/`; helpers in `web/tests/helpers/` |
| Slow tests              | Everything in `web/e2e/`                                                                                                     |
| Expected-failure marker | `test.todo('acceptance: <requirement>', …)`                                                                                  |
| May be mocked           | The HTTP boundary only, with MSW. Never the app's own services, components or utils.                                         |

`test.todo` is the web's strict xfail: the run passes while the test fails,
and fails as soon as it passes, which forces the mark's removal.

| Level           | Checks                                                                                       | Where                               |
| --------------- | -------------------------------------------------------------------------------------------- | ----------------------------------- |
| Web unit        | Pure functions in `utils/` (money in ৳, dates), service logic, data handlers and builders    | `web/tests/unit/`                   |
| Web integration | One component: error message, disabled submit, role-based visibility, empty and error states | `web/tests/integration/components/` |
| Web acceptance  | The group's main requirement through real routes and templates, API mocked with MSW          | `web/tests/acceptance/`             |
| End-to-end      | The phase's main journey in a real browser against the real backend, no mocks                | `web/e2e/`                          |

- **Business calculations are tested only in the backend.** The web tests
  that it shows what the API returns and handles 400, 403, 404, 409 and 422.
  Testing a calculation in both would test one behaviour twice (rule 7).
- **Keeping mocks honest:** `make api-types` regenerates the API types from
  `api/openapi.json`; every MSW response is typed with them, so a changed
  contract fails `make lint`. The end-to-end test uses no mocks.
- **Layout is not test-driven, but it is not optional.** Build each screen
  from its design (`colivo-design/web/`, `colivo-design/mobile/` for
  Flutter); test what the user can do on it. A group's web (or mobile) half
  is not done until each of its screens matches its design, checked with a
  screenshot at a phone width and a desktop width, with every difference
  agreed with the user (`requirements.md → Screens`). Widths and colours are
  checked again by hand in `validation.md → Manual checks`.

## Test format examples

```python
def test_cost_per_meal_divides_grocery_spend_by_total_meals(session):
    """
    GIVEN grocery spend of 3000.00 and 60 meals in the month
    WHEN  cost per meal is calculated
    THEN  it is 50.00
    """
    assert cost_per_meal(session, home_id=1, month="2026-10") == Decimal("50.00")
```

```ts
test('member cannot see the close-month button', async function (assert) {
  // GIVEN a logged-in member (not the owner)
  // WHEN  the month summary is rendered
  // THEN  the close-month button is absent
  await render(<template><MonthSummary @role="member" @summary={{summary}} /></template>);
  assert.dom('[data-test-close-month]').doesNotExist();
});
```
