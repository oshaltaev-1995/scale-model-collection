import os
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
REPO = Path(os.environ.get("R", HERE.parents[3])).resolve()
LIVE = Path(os.environ.get("H", REPO / "work/saratov-local-2612/full28")).resolve()
COPY = REPO / "work/social52/playground"


def config(which):
    if which == "copy":
        root = COPY
        dsn = (root / ".testdb").read_text().strip()
        db = "playground_test"
    elif which == "local":
        root = LIVE
        dsn = os.environ["SMC_DATABASE_URL"]
        db = "smc_saratov_complete_2812_test"
    else:
        raise ValueError("copy or local")
    parts = urlparse(dsn)
    if not (
        parts.scheme in {"postgresql+psycopg", "postgresql"}
        and parts.hostname == "127.0.0.1"
        and parts.port
        and parts.path == "/" + db
        and not parts.params
        and not parts.query
        and not parts.fragment
        and (which == "copy" or parts.port == 55439)
    ):
        raise ValueError("Only approved loopback database allowed")
    if not (root / "fixture.sqlite").is_file():
        raise ValueError("No matching fixtures")
    return root, dsn.replace("postgresql+psycopg:", "postgresql:"), db
