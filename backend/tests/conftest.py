"""Shared test setup (specs/testing.md → Backend).

The test database is rebuilt once per run with ``alembic upgrade head``, so
every run also checks the migrations. Each test then runs in a transaction
that is rolled back, so tests never see each other's data.

``make backend-test-fast`` runs the tests in parallel (pytest-xdist): each
worker has its own database and Redis database, and the tests that use the
shared file bucket all run on one worker.
"""

import os
import re
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx2
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from redis import Redis
from sqlalchemy import Engine, event, make_url, text
from sqlmodel import Session, create_engine

from app.core.clock import get_clock
from app.core.config import settings
from app.core.database import get_session
from app.core.notifier import Channel, get_notifier
from app.core.redis import create_redis_client, get_redis
from app.main import app
from app.modules.accounts.models import Membership, MembershipPeriod, Person, Role
from app.modules.files.models import Attachment, AttachmentPurpose, AttachmentStatus
from app.modules.files.storage import storage_client
from app.modules.homes.models import Home

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"
# The test Redis database when TEST_REDIS_URL is unset.
DEFAULT_TEST_REDIS_DB = 15
# Every test starts at this moment unless it moves the clock:
# 21 Nov 2026, 16:00 in Dhaka.
TEST_NOW = datetime(2026, 11, 21, 10, 0, tzinfo=UTC)
CODE_PATTERN = re.compile(r"\b(\d{6})\b")


def worker_number() -> int | None:
    """This pytest-xdist worker's number (``gw3`` is 3), or None when run alone."""
    worker = os.environ.get("PYTEST_XDIST_WORKER")
    return int(worker.removeprefix("gw")) if worker else None


def resolve_test_database_url() -> str:
    """Return TEST_DATABASE_URL, refusing to run against the app's own database.

    A parallel run's worker 3 uses ``<test database>_gw3`` instead, made on
    first use, so workers never share a database.
    """
    url = settings.test_database_url
    if not url:
        pytest.exit("TEST_DATABASE_URL is not set (see .env.example).", returncode=2)
    if make_url(url).database == make_url(settings.database_url).database:
        pytest.exit("TEST_DATABASE_URL must not be the app's database.", returncode=2)
    worker = worker_number()
    if worker is None:
        return url
    worker_url = make_url(url).set(database=f"{make_url(url).database}_gw{worker}")
    create_database(url, f"{worker_url.database}")
    return worker_url.render_as_string(hide_password=False)


def create_database(url: str, name: str) -> None:
    """Create database ``name`` on ``url``'s server unless it exists."""
    server = create_engine(url, isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        found = connection.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": name}
        ).first()
        if not found:
            connection.execute(text(f'CREATE DATABASE "{name}"'))
    server.dispose()


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """An engine on a test database freshly built with ``alembic upgrade head``."""
    test_engine = create_engine(resolve_test_database_url(), pool_pre_ping=True)
    with test_engine.begin() as connection:
        # Start from an empty schema so edited migrations on a branch run again.
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
        alembic_config = Config(str(ALEMBIC_INI))
        alembic_config.attributes["connection"] = connection
        command.upgrade(alembic_config, "head")
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    """A session whose work, commits included, is rolled back after the test."""
    connection = engine.connect()
    outer = connection.begin()
    test_session = Session(bind=connection, join_transaction_mode="create_savepoint")
    yield test_session
    test_session.close()
    outer.rollback()
    connection.close()


def resolve_test_redis_url() -> str:
    """Return TEST_REDIS_URL, or database 15 of REDIS_URL's server.

    A parallel run's worker 3 uses the database 3 below it (12 for 15).
    Refuses to run against the app's own Redis database, whose sessions and
    codes the tests would otherwise wipe.
    """
    url = settings.test_redis_url
    if not url:
        base = settings.redis_url.rsplit("/", 1)[0]
        url = f"{base}/{DEFAULT_TEST_REDIS_DB}"
    if worker := worker_number():
        base, database = url.rstrip("/").rsplit("/", 1)
        url = f"{base}/{int(database) - worker}"
    if url.rstrip("/") == settings.redis_url.rstrip("/"):
        pytest.exit("TEST_REDIS_URL must not be the app's Redis.", returncode=2)
    return url


@pytest.fixture(scope="session")
def redis_server() -> Iterator[Redis]:
    """One client on the test Redis database for the whole run."""
    test_client = create_redis_client(resolve_test_redis_url())
    yield test_client
    test_client.close()


@pytest.fixture
def redis_client(redis_server: Redis) -> Iterator[Redis]:
    """The test Redis database, emptied after each test."""
    yield redis_server
    redis_server.flushdb()


@dataclass
class SentMessage:
    """One message the app sent."""

    channel: Channel
    to: str
    text: str


@dataclass
class FakeNotifier:
    """Collects messages instead of sending them (SMS and email are external)."""

    sent: list[SentMessage] = field(default_factory=list)

    def send(self, channel: Channel, to: str, text: str) -> None:
        """Record the message."""
        self.sent.append(SentMessage(channel, to, text))

    def last_code_to(self, to: str) -> str:
        """Return the six-digit code in the last message sent to ``to``."""
        for message in reversed(self.sent):
            match = CODE_PATTERN.search(message.text)
            if message.to == to and match:
                return match.group(1)
        raise AssertionError(f"No code was sent to {to}")


@pytest.fixture
def notifier() -> FakeNotifier:
    """The notifier the app uses in this test."""
    return FakeNotifier()


@dataclass
class MovableClock:
    """A clock tests can move: ``clock.advance(timedelta(minutes=6))``."""

    now: datetime = TEST_NOW

    def __call__(self) -> datetime:
        """Return the current test time."""
        return self.now

    def advance(self, delta: timedelta) -> None:
        """Move the clock forward by ``delta``."""
        self.now += delta


@pytest.fixture
def clock() -> MovableClock:
    """The clock the app uses in this test, starting at ``TEST_NOW``."""
    return MovableClock()


@pytest.fixture
def client(
    session: Session,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
) -> Iterator[TestClient]:
    """A ``TestClient`` on the test's database, Redis, notifier and clock.

    HTTPS, so ``Secure`` cookies are sent back like in a browser.
    """
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_redis] = lambda: redis_client
    app.dependency_overrides[get_notifier] = lambda: notifier
    app.dependency_overrides[get_clock] = lambda: clock
    with TestClient(app, base_url="https://testserver") as test_client:
        yield test_client
    app.dependency_overrides.clear()


# The October sheet's home, as a new home in November 2026 (Phase 2).
OUR_FLAT_FIRST_MONTH = date(2026, 11, 1)


@pytest.fixture
def owner(session: Session) -> Membership:
    """Rabbi Hasan, owner of "Our Flat" (first month November 2026).

    He lives there from 1 Nov 2026. Made straight in the database, for
    service tests that don't need sign-up.
    """
    home = Home(code="OF-4827", name="Our Flat", first_month=OUR_FLAT_FIRST_MONTH)
    session.add(home)
    session.flush()
    return new_member(session, home.id, "Rabbi Hasan", "+8801712345678", Role.OWNER)


def new_member(
    session: Session,
    home_id: uuid.UUID,
    name: str,
    phone: str,
    role: Role = Role.MEMBER,
    joined_on: date = OUR_FLAT_FIRST_MONTH,
) -> Membership:
    """Put a new person in a home as an active member, staying from ``joined_on``.

    Args:
        session: The test's session.
        home_id: The home.
        name: Their name there.
        phone: Their phone, in E.164.
        role: Their role.
        joined_on: The start of their stay.

    Returns:
        The membership, flushed.
    """
    person = Person(phone=phone)
    session.add(person)
    session.flush()
    member = Membership(home_id=home_id, person_id=person.id, name=name, role=role)
    session.add(member)
    session.flush()
    session.add(
        MembershipPeriod(home_id=home_id, membership_id=member.id, starts_on=joined_on)
    )
    session.flush()
    return member


@pytest.fixture(autouse=True)
def storage_bucket(monkeypatch: pytest.MonkeyPatch) -> str:
    """Every test stores files in the test bucket, never the app's (Phase 2).

    Signing upload and view links makes no request, so tests that only sign
    need no MinIO; tests that store files also use ``clean_storage``.
    """
    bucket = settings.s3_test_bucket
    if not bucket or bucket == settings.s3_bucket:
        pytest.exit(
            "S3_TEST_BUCKET must be set and differ from S3_BUCKET.", returncode=2
        )
    monkeypatch.setattr(settings, "s3_bucket", bucket)
    return bucket


@pytest.fixture
def clean_storage(storage_bucket: str) -> Iterator[str]:
    """The test bucket, emptied after the test (the real MinIO from Compose)."""
    yield storage_bucket
    client = storage_client()
    listed = client.list_objects_v2(Bucket=storage_bucket)
    for item in listed.get("Contents", []):
        if key := item.get("Key"):
            client.delete_object(Bucket=storage_bucket, Key=key)


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Group the tests that use the shared file bucket on one xdist worker.

    ``clean_storage`` empties the whole bucket, so two workers using it at
    once would delete each other's files (``--dist loadgroup``).
    """
    for item in items:
        if "clean_storage" in getattr(item, "fixturenames", ()):
            item.add_marker(pytest.mark.xdist_group("storage"))


def stored_keys(bucket: str) -> list[str]:
    """The keys in the test bucket, A to Z."""
    listed = storage_client().list_objects_v2(Bucket=bucket)
    return sorted(item.get("Key", "") for item in listed.get("Contents", []))


# A tiny real PNG (one pixel), for uploads.
PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
)


def attachment(uploader: Membership, **changes: Any) -> Attachment:
    """A ready PNG ID document image ``uploader`` uploaded, unless changed (unsaved)."""
    fields: dict[str, Any] = {
        "home_id": uploader.home_id,
        "purpose": AttachmentPurpose.ID_DOCUMENT,
        "status": AttachmentStatus.READY,
        "content_type": "image/png",
        "size_bytes": len(PNG),
        "filename": "front.png",
        "created_by": uploader.id,
    }
    return Attachment(**(fields | changes))


def queries_of(session: Session, read: Callable[[], object]) -> int:
    """How many queries ``read`` sends, with nothing kept from before it."""
    session.expire_all()
    sent: list[str] = []

    def note(_c: object, _cur: object, statement: str, *_: object) -> None:
        if statement.startswith("SELECT"):
            sent.append(statement)

    connection = session.connection()
    event.listen(connection, "before_cursor_execute", note)
    try:
        read()
    finally:
        event.remove(connection, "before_cursor_execute", note)
    return len(sent)


def a_file(session: Session, uploader: Membership, **changes: Any) -> Attachment:
    """``attachment``, saved straight in the database (no bytes stored)."""
    saved = attachment(uploader, **changes)
    session.add(saved)
    session.flush()
    return saved


def upload(
    client: TestClient,
    purpose: str,
    content: bytes = PNG,
    content_type: str = "image/png",
    filename: str = "photo.png",
) -> str:
    """Upload a file as the logged-in person: start, then POST to MinIO.

    A record checks the file when it first uses it (no finish step, B66).

    Returns:
        The attachment's id.
    """
    response = client.post(
        "/api/v1/attachments",
        json={
            "purpose": purpose,
            "content_type": content_type,
            "size_bytes": len(content),
            "filename": filename,
        },
    )
    assert response.status_code == 201, response.text
    started = response.json()["data"]
    posted = httpx2.post(
        started["url"],
        data=started["fields"],
        files={"file": (filename, content, content_type)},
    )
    assert posted.status_code == 204, posted.text
    return started["id"]
