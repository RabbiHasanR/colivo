from datetime import timedelta

import pytest
from sqlmodel import Session

from app.modules.accounts.models import Membership
from app.modules.files import cli
from app.modules.files.models import AttachmentStatus
from tests.conftest import TEST_NOW, a_file


def test_the_clean_up_command_reports_how_many_it_removed(
    session: Session,
    owner: Membership,
    clean_storage: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """
    GIVEN two uploads left unfinished for 25 hours
    WHEN  `python -m app.modules.files.cli clean-up` runs
    THEN  it says it removed 2, and ends with success
    """
    for _ in range(2):
        a_file(
            session,
            owner,
            status=AttachmentStatus.PENDING,
            created_at=TEST_NOW - timedelta(hours=25),
        )

    code = cli.main(["clean-up"], session=session, now=TEST_NOW)

    assert (code, capsys.readouterr().out) == (0, "Removed 2 unfinished uploads.\n")
