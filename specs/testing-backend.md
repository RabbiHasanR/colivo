# Colivo — Testing: backend

Backend settings and test levels. The rules every task follows are in
[testing.md](testing.md).

## Backend

| Setting                 | Value                                                                                                                                                                                                                    |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| System type             | REST API (FastAPI)                                                                                                                                                                                                       |
| Language and framework  | Python 3.14, FastAPI, SQLModel, Pydantic v2                                                                                                                                                                              |
| Test framework          | pytest; FastAPI `TestClient` for API tests (endpoints are sync)                                                                                                                                                          |
| Fast tests              | `make backend-test-fast` → `cd backend && uv run pytest -m "not slow" -n 4 --dist loadgroup` (4 workers, pytest-xdist) |
| Coverage                | `cd backend && uv run pytest --cov=app --cov-report=term-missing`                                                                                                                                                        |
| Fast-test time budget   | Under 60 seconds                                                                                                                                                                                                         |
| Where tests live        | `backend/tests/<module>/test_service.py` (unit), `test_api.py` (integration), `test_e2e.py` (end-to-end); shared setup in `backend/tests/conftest.py`                                                                    |
| Slow marker             | `@pytest.mark.slow`                                                                                                                                                                                                      |
| Expected-failure marker | `@pytest.mark.xfail(strict=True, reason="acceptance: <requirement>")`                                                                                                                                                    |
| Test database           | Real PostgreSQL 16 from Docker Compose, a separate test database built with `alembic upgrade head` once per test session (so every run also checks the migrations). Each test runs in a transaction that is rolled back. In a parallel run each worker has its own copy (`colivo_test_gw0`, …, made on first use) and its own Redis database (15, 14, …); tests using `clean_storage` share the file bucket, so they all run on one worker. |
| May be mocked           | SMS provider, email provider, any third-party API. PostgreSQL and Redis are ours, so tests use the real ones from Compose.                                                                                               |

Why `strict=True`: when the acceptance test starts passing, pytest fails the
run (XPASS), which forces the mark to be removed. Without it, a forgotten
xfail hides the test forever.

Why no SQLite: `numeric(12,2)`, constraints and transactions behave
differently there, and exact money is Colivo's core risk.

| Level       | Checks                                                                 | Where                 |
| ----------- | ---------------------------------------------------------------------- | --------------------- |
| Unit        | One business rule in `service.py` or a pure calculation; no HTTP       | `test_service.py`     |
| Integration | One endpoint in-process via `TestClient`, test DB rolled back per test | `test_api.py`         |
| End-to-end  | A full journey over real HTTP against `docker compose up`              | `test_e2e.py`, `slow` |

- **Unit:** business rules and calculations, e.g. cost per meal, split
  funding, lock after 5 wrong codes, money matching the October 2026
  spreadsheet to the paisa.
- **Integration:** what only the router can show: wrong role → 403, another
  home's data → 404 and never leaked, invalid input → 422, the
  `StandardResponse` shape, status codes.
