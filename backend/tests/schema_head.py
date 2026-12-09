"""One expected release head for tests that migrate to the current schema."""

from pathlib import Path
from runpy import run_path

_SCHEMA = run_path(
    str(Path(__file__).resolve().parents[2] / "scripts" / "operational_schema_head.py")
)
EXPECTED_RELEASE_SCHEMA_HEAD: str = _SCHEMA["EXPECTED_RELEASE_SCHEMA_HEAD"]
EXPECTED_ALEMBIC_HEAD_OUTPUT = f"{EXPECTED_RELEASE_SCHEMA_HEAD} (head)"
