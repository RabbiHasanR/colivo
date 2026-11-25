import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]

# Runs `import app.main` with every type-stub package hidden, as in the image,
# which installs only the runtime dependencies (`uv sync --no-dev`).
IMPORT_WITHOUT_STUBS = """
import importlib.abc
import sys

STUBS = ("mypy_boto3", "boto3_stubs", "botocore_stubs", "types_")


class HideStubs(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name.startswith(STUBS):
            raise ModuleNotFoundError(f"No module named {name!r}", name=name)
        return None


sys.meta_path.insert(0, HideStubs())
import app.main
"""


def test_the_app_starts_without_the_dev_only_type_stubs() -> None:
    """
    GIVEN a Python without the type-stub packages (dev-only, not in the image)
    WHEN  the app is imported
    THEN  it imports: stubs are used only when type checking
    """
    result = subprocess.run(
        [sys.executable, "-c", IMPORT_WITHOUT_STUBS],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
