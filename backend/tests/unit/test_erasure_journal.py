"""Release-closure erasure journal and privacy quarantine contracts."""

from __future__ import annotations

import base64
import json
import os
import runpy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from tests.conftest import StubDatabase

from scale_model_collection import worker
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.erasure_journal import (
    ErasureJournalError,
    build_mandate,
    verify_mandate,
)
from scale_model_collection.factory import create_app
from scale_model_collection.privacy_quarantine import (
    PrivacyQuarantineError,
    enter_privacy_quarantine,
    read_privacy_quarantine,
    release_privacy_quarantine,
)

ROOT = Path(__file__).resolve().parents[3]
INSTALLER = ROOT / "scripts" / "install_erasure_journal_credentials.py"
KEY = b"k" * 32
OPERATION_ID = UUID("11111111-1111-4111-8111-111111111111")
USER_ID = UUID("22222222-2222-4222-8222-222222222222")
MANDATED_AT = datetime(2026, 10, 10, 12, 0, tzinfo=UTC)


def test_journal_entry_is_minimal_canonical_and_integrity_authenticated() -> None:
    mandate, body = build_mandate(
        operation_id=OPERATION_ID,
        user_id=USER_ID,
        mandated_at=MANDATED_AT,
        integrity_key=KEY,
        integrity_key_id="v1",
    )

    value = json.loads(body)
    assert set(value) == {
        "format",
        "version",
        "operation_id",
        "user_id",
        "mandated_at",
        "integrity",
    }
    assert set(value["integrity"]) == {"algorithm", "key_id", "signature"}
    assert mandate == verify_mandate(body, integrity_key=KEY, expected_key=mandate.object_key)
    serialized = body.decode("utf-8")
    for forbidden in ("email", "name", "handle", "collection", "message", "reason"):
        assert forbidden not in serialized.casefold()


def test_journal_rejects_tamper_wrong_key_extra_data_and_key_mismatch() -> None:
    mandate, body = build_mandate(
        operation_id=OPERATION_ID,
        user_id=USER_ID,
        mandated_at=MANDATED_AT,
        integrity_key=KEY,
        integrity_key_id="v1",
    )
    tampered = json.loads(body)
    tampered["user_id"] = str(uuid4())

    with pytest.raises(ErasureJournalError, match="integrity verification"):
        verify_mandate(json.dumps(tampered).encode(), integrity_key=KEY)
    with pytest.raises(ErasureJournalError, match="integrity verification"):
        verify_mandate(body, integrity_key=b"w" * 32)
    key_tampered = json.loads(body)
    key_tampered["integrity"]["key_id"] = "v2"
    with pytest.raises(ErasureJournalError, match="integrity verification"):
        verify_mandate(json.dumps(key_tampered).encode(), integrity_key=KEY)
    tampered["unexpected"] = "private"
    with pytest.raises(ErasureJournalError, match="shape"):
        verify_mandate(json.dumps(tampered).encode(), integrity_key=KEY)
    with pytest.raises(ErasureJournalError, match="object key"):
        verify_mandate(
            body,
            integrity_key=KEY,
            expected_key=f"mandates/v1/{uuid4()}.json",
        )
    assert mandate.object_key.endswith(f"{OPERATION_ID}.json")


async def test_privacy_quarantine_blocks_everything_except_liveness(tmp_path: Path) -> None:
    marker = tmp_path / "active"
    marker.write_text("active", encoding="utf-8")
    marker.chmod(0o600)
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url="postgresql+psycopg://test:test@localhost/test",  # type: ignore[arg-type]
        privacy_quarantine_marker=str(marker),
        log_json=False,
    )
    app = create_app(settings=settings, database=StubDatabase())
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        live = await client.get("/health/live")
        ready = await client.get("/health/ready")
        api = await client.get("/api/v1/collections")

    assert live.status_code == 200
    assert ready.status_code == api.status_code == 503
    assert ready.json() == {"detail": {"code": "SERVICE_PRIVACY_QUARANTINED"}}
    assert ready.headers["cache-control"] == "no-store"


async def test_privacy_quarantine_prevents_worker_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    marker = tmp_path / "active"
    marker.write_text("active", encoding="utf-8")
    marker.chmod(0o600)
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url="postgresql+psycopg://test:test@localhost/test",  # type: ignore[arg-type]
        process_role="worker",
        privacy_quarantine_marker=str(marker),
        log_json=False,
    )
    monkeypatch.setattr(worker, "get_settings", lambda: settings)

    with pytest.raises(RuntimeError, match="disabled by privacy quarantine"):
        await worker.main()


def test_quarantine_marker_is_atomic_idempotent_and_requires_safe_mode(tmp_path: Path) -> None:
    marker = tmp_path / "state" / "active"
    first = enter_privacy_quarantine(marker, entered_at=MANDATED_AT)
    second = enter_privacy_quarantine(marker, entered_at=MANDATED_AT + timedelta(days=1))

    assert first == second == read_privacy_quarantine(marker)
    assert marker.stat().st_mode & 0o777 == 0o600
    release_privacy_quarantine(marker)
    assert not marker.exists()
    with pytest.raises(PrivacyQuarantineError, match="not active"):
        release_privacy_quarantine(marker)


def test_installer_separates_credentials_and_generates_recovery_copy(tmp_path: Path) -> None:
    functions = runpy.run_path(str(INSTALLER), run_name="journal_installer_test")
    secret_root = tmp_path / "etc" / "secrets"
    config_root = tmp_path / "etc"
    journal_state = tmp_path / "journal"
    privacy_state = tmp_path / "privacy"
    recovery = journal_state / "recovery" / "integrity-key-v1.txt"
    secret_root.mkdir(mode=0o700, parents=True)
    config_root.chmod(0o750)
    globals_ = functions["_install"].__globals__
    globals_["SECRET_ROOT"] = secret_root
    globals_["CONFIG_ROOT"] = config_root
    globals_["CONFIG_PATH"] = config_root / "erasure-journal.env"
    globals_["JOURNAL_STATE"] = journal_state
    globals_["RECOVERY_PATH"] = recovery
    globals_["PRIVACY_STATE"] = privacy_state
    globals_["FILES"] = {
        "access": secret_root / "erasure_journal_s3_access_key",
        "secret": secret_root / "erasure_journal_s3_secret_key",
        "integrity": secret_root / "erasure_journal_integrity_key_v1",
    }
    gid = os.getegid()

    functions["_install"](
        access_key=b"tenant:key-id",
        secret_key=b"provider-secret",
        operator_gid=gid,
        root_uid=os.geteuid(),
        root_gid=gid,
    )

    for path in globals_["FILES"].values():
        assert path.stat().st_mode & 0o777 == 0o600
    assert recovery.stat().st_mode & 0o777 == 0o400
    active_key = globals_["FILES"]["integrity"].read_text(encoding="utf-8")
    assert recovery.read_text(encoding="utf-8") == active_key
    assert len(base64.urlsafe_b64decode(active_key + "===")) == 32
    config = globals_["CONFIG_PATH"].read_text(encoding="utf-8")
    assert "omaverstas-production-erasure-journal" in config
    assert "tenant:key-id" not in config
    assert "provider-secret" not in config
    assert privacy_state.stat().st_mode & 0o777 == 0o750

    with pytest.raises(FileExistsError, match="rotation"):
        functions["_install"](
            access_key=b"tenant:other",
            secret_key=b"other-secret",
            operator_gid=gid,
            root_uid=os.geteuid(),
            root_gid=gid,
        )
