"""The Mailganer installer never exposes or overwrites the API key."""

import importlib.util
import stat
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
SPEC = importlib.util.spec_from_file_location(
    "install_mailganer_credentials", SCRIPTS / "install_mailganer_credentials.py"
)
assert SPEC is not None and SPEC.loader is not None
installer = importlib.util.module_from_spec(SPEC)
assert isinstance(installer, ModuleType)
sys.path.insert(0, str(SCRIPTS))
try:
    SPEC.loader.exec_module(installer)
finally:
    sys.path.pop(0)

API_KEY = "synthetic-mailganer-api-key-" + "A" * 32
PROVIDER_ISSUED_KEY = "A1b2C3d4E5f6G7h8I9"


def test_installer_writes_one_owner_only_credential(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    supplied = iter((API_KEY, API_KEY))
    monkeypatch.setattr(installer, "SECRET_ROOT", tmp_path)
    monkeypatch.setattr(installer.os, "geteuid", lambda: 0)
    monkeypatch.setattr(installer.getpass, "getpass", lambda _prompt: next(supplied))

    assert installer.main() == 0
    target = tmp_path / installer.SECRET_NAME
    assert target.read_text() == API_KEY
    assert stat.S_IMODE(target.stat().st_mode) == 0o600
    assert installer.main() == 1


def test_installer_accepts_current_provider_key_length(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    supplied = iter((PROVIDER_ISSUED_KEY, PROVIDER_ISSUED_KEY))
    monkeypatch.setattr(installer, "SECRET_ROOT", tmp_path)
    monkeypatch.setattr(installer.os, "geteuid", lambda: 0)
    monkeypatch.setattr(installer.getpass, "getpass", lambda _prompt: next(supplied))

    assert installer.main() == 0
    assert (tmp_path / installer.SECRET_NAME).read_text() == PROVIDER_ISSUED_KEY


def test_installer_rejects_mismatch_before_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    supplied = iter((API_KEY, "different-mailganer-api-key-" + "B" * 32))
    monkeypatch.setattr(installer, "SECRET_ROOT", tmp_path)
    monkeypatch.setattr(installer.os, "geteuid", lambda: 0)
    monkeypatch.setattr(installer.getpass, "getpass", lambda _prompt: next(supplied))

    assert installer.main() == 1
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("key", ["x" * 15, "change-me-" + "x" * 32, "x" * 4097])
def test_installer_rejects_unsafe_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: str
) -> None:
    monkeypatch.setattr(installer, "SECRET_ROOT", tmp_path)
    monkeypatch.setattr(installer.os, "geteuid", lambda: 0)
    monkeypatch.setattr(installer.getpass, "getpass", lambda _prompt: key)
    assert installer.main() == 1
    assert list(tmp_path.iterdir()) == []
