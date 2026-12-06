"""File jobs, run outside the API: ``python -m app.modules.files.cli clean-up``.

Run the clean-up at least daily (B48), e.g. from cron or a scheduled task.
"""

import argparse
import sys
from collections.abc import Sequence
from contextlib import AbstractContextManager, nullcontext
from datetime import datetime

from sqlmodel import Session

from app.core.clock import utc_now
from app.core.database import engine
from app.modules.files import service


def parser() -> argparse.ArgumentParser:
    """The command line: one subcommand per job.

    Returns:
        The parser.
    """
    jobs = argparse.ArgumentParser(
        prog="python -m app.modules.files.cli", description="Colivo's file jobs."
    )
    commands = jobs.add_subparsers(dest="command", required=True)
    commands.add_parser("clean-up", help="Remove uploads left unfinished for 24 hours.")
    return jobs


def main(
    argv: Sequence[str] | None = None,
    *,
    session: Session | None = None,
    now: datetime | None = None,
) -> int:
    """Run a file job and say what it did.

    Args:
        argv: The arguments; the process's own when None.
        session: A database session to use; a new one when None.
        now: The current time; the app's clock when None.

    Returns:
        The exit code: 0 on success.
    """
    parser().parse_args(argv)
    opened: AbstractContextManager[Session] = (
        nullcontext(session) if session is not None else Session(engine)
    )
    with opened as job_session:
        removed = service.clean_up_pending(job_session, now or utc_now())
    print(f"Removed {removed} unfinished upload{'' if removed == 1 else 's'}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
