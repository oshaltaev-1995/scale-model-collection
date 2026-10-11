"""The Postbox installer never exposes or overwrites provider credentials."""

import importlib.util
import stat
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
SPEC = importlib.util.spec_from_file_location(
    "install_yandex_postbox_credentials", SCRIPTS / "install_yandex_postbox_credentials.py"
)
assert SPEC is not None and SPEC.loader is not None
installer = importlib.util.module_from_spec(SPEC)
assert isinstance(installer, ModuleType)
sys.path.insert(0, str(SCRIPTS))
try:
    SPEC.loader.exec_module(installer)
finally:
    sys.path.pop(0)

ACCESS_KEY_ID = "YC" + "A" * 23
SECRET_ACCESS_KEY = "YC" + "S" * 38


def test_postbox_installer_writes_both_credentials_owner_only(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    supplied = iter((ACCESS_KEY_ID, SECRET_ACCESS_KEY, SECRET_ACCESS_KEY))
    monkeypatch.setattr(installer, "SECRET_ROOT", tmp_path)
    monkeypatch.setattr(installer.os, "geteuid", lambda: 0)
    monkeypatch.setattr(installer.getpass, "getpass", lambda _prompt: next(supplied))

    assert installer.main() == 0
    assert (tmp_path / installer.ACCESS_KEY_NAME).read_text() == ACCESS_KEY_ID
    assert (tmp_path / installer.SECRET_KEY_NAME).read_text() == SECRET_ACCESS_KEY
    assert stat.S_IMODE((tmp_path / installer.ACCESS_KEY_NAME).stat().st_mode) == 0o600
    assert stat.S_IMODE((tmp_path / installer.SECRET_KEY_NAME).stat().st_mode) == 0o600
    assert installer.main() == 1


def test_postbox_installer_rejects_mismatch_before_writing(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    supplied = iter((ACCESS_KEY_ID, SECRET_ACCESS_KEY, "YC" + "D" * 38))
    monkeypatch.setattr(installer, "SECRET_ROOT", tmp_path)
    monkeypatch.setattr(installer.os, "geteuid", lambda: 0)
    monkeypatch.setattr(installer.getpass, "getpass", lambda _prompt: next(supplied))

    assert installer.main() == 1
    assert list(tmp_path.iterdir()) == []


def test_postbox_installer_rejects_swapped_static_key_values(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    supplied = iter((SECRET_ACCESS_KEY, ACCESS_KEY_ID, ACCESS_KEY_ID))
    monkeypatch.setattr(installer, "SECRET_ROOT", tmp_path)
    monkeypatch.setattr(installer.os, "geteuid", lambda: 0)
    monkeypatch.setattr(installer.getpass, "getpass", lambda _prompt: next(supplied))

    assert installer.main() == 1
    assert list(tmp_path.iterdir()) == []
