"""Supported database-schema revision derived from the Alembic source of truth."""

from functools import lru_cache
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory


@lru_cache(maxsize=1)
def supported_schema_revision() -> str:
    """Return the repository's sole Alembic head without duplicating its revision."""

    backend_root = Path(__file__).resolve().parents[2]
    configuration = Config(str(backend_root / "alembic.ini"))
    head = ScriptDirectory.from_config(configuration).get_current_head()
    if head is None:
        raise RuntimeError("database migration source has no supported head")
    return head
