"""Operator helper must write protected secrets without disclosure/overwrite."""

import base64
import stat
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "p7_9_secret_file.py"


def _invoke(
    root: Path, action: str, name: str, *, supplied: str | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed local Python helper, no shell
        (sys.executable, str(SCRIPT), action, name, "--root", str(root)),
        input=supplied,
        text=True,
        capture_output=True,
        check=False,
    )


def test_generated_secrets_are_owner_only_and_not_printed(tmp_path: Path) -> None:
    root = tmp_path / "secrets"
    generated = _invoke(root, "generate", "email_payload_key")
    assert generated.returncode == 0
    value = (root / "email_payload_key").read_text()
    assert len(base64.urlsafe_b64decode(value)) == 32
    assert value not in generated.stdout + generated.stderr
    assert stat.S_IMODE(root.stat().st_mode) == 0o700
    assert stat.S_IMODE((root / "email_payload_key").stat().st_mode) == 0o600
    repeated = _invoke(root, "generate", "email_payload_key")
    assert repeated.returncode != 0
    assert (root / "email_payload_key").read_text() == value


def test_provider_secret_uses_stdin_not_argv_or_logs(tmp_path: Path) -> None:
    root = tmp_path / "secrets"
    synthetic = "synthetic-provider-credential-for-test"
    installed = _invoke(
        root, "install", "yandex_postbox_secret_access_key", supplied=synthetic + "\n"
    )
    assert installed.returncode == 0
    assert (root / "yandex_postbox_secret_access_key").read_text() == synthetic
    assert synthetic not in installed.stdout + installed.stderr
    assert synthetic not in " ".join(installed.args)
    assert _invoke(root, "generate", "yandex_postbox_secret_access_key").returncode != 0
