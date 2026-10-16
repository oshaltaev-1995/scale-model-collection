"""P7.15 command-line status and privacy behavior."""

import logging
from pathlib import Path

import pytest
from pydantic import AnyHttpUrl, SecretStr

from scale_model_collection import admin_recovery
from scale_model_collection.admin_recovery import RecoveryRefusedError, RecoveryTargetError
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.factory import create_app


def _inspect_arguments() -> list[str]:
    return ["account", "inspect", "--user-id", "00000000-0000-0000-0000-000000000001"]


@pytest.mark.parametrize(
    ("failure", "expected_code", "expected_status"),
    [
        (RecoveryRefusedError("private detail"), 1, "refused"),
        (RecoveryTargetError("private detail"), 2, "target_error"),
        (RuntimeError("sensitive-sentinel"), 3, "system_failure"),
    ],
)
def test_cli_failures_use_stable_codes_without_exception_disclosure(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    failure: Exception,
    expected_code: int,
    expected_status: str,
) -> None:
    async def fail(*_args: object, **_kwargs: object) -> dict[str, object]:
        raise failure

    monkeypatch.setattr(admin_recovery, "Settings", lambda: object())
    monkeypatch.setattr(admin_recovery, "_run", fail)
    caplog.set_level(logging.INFO)
    with pytest.raises(SystemExit) as raised:
        admin_recovery.main(_inspect_arguments())
    captured = capsys.readouterr()
    assert raised.value.code == expected_code
    assert expected_status in captured.err
    assert "private detail" not in captured.err
    assert "sensitive-sentinel" not in captured.err
    assert "sensitive-sentinel" not in caplog.text


def test_cli_success_is_json_and_exit_zero(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    async def succeed(*_args: object, **_kwargs: object) -> dict[str, object]:
        return {"status": "ok", "active_sessions": 0}

    monkeypatch.setattr(admin_recovery, "Settings", lambda: object())
    monkeypatch.setattr(admin_recovery, "_run", succeed)
    admin_recovery.main(_inspect_arguments())
    captured = capsys.readouterr()
    assert '"status": "ok"' in captured.out
    assert captured.err == ""


def test_invitation_email_is_read_from_one_protected_input_file(tmp_path: Path) -> None:
    path = tmp_path / "invite-email"
    path.write_text("Controlled.User@Example.com\n", encoding="utf-8")
    arguments = admin_recovery._parser().parse_args(
        [
            "invitations",
            "grant",
            "--email-file",
            str(path),
            "--operator",
            "operator.alpha",
            "--reason",
            "bounded test",
            "--dry-run",
        ]
    )

    assert admin_recovery._invitation_email(arguments) == "Controlled.User@Example.com"


def test_recovery_has_no_public_admin_route() -> None:
    app = create_app(
        Settings(
            environment=RuntimeEnvironment.TEST,
            database_url=SecretStr("postgresql+psycopg://test:test@postgres/test_test"),
            public_app_url=AnyHttpUrl("https://example.invalid"),
        )
    )
    assert all(
        not path.startswith("/admin")
        for route in app.routes
        if (path := getattr(route, "path", None)) is not None
    )
