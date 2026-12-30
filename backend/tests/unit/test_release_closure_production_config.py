"""RELEASE-CLOSURE-2 production configuration installer contracts."""

from __future__ import annotations

import ast
import runpy
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
INSTALLER = ROOT / "scripts" / "install_release_closure_production_config.py"


def _load() -> dict[str, Any]:
    scripts = str(INSTALLER.parent)
    sys.path.insert(0, scripts)
    try:
        return runpy.run_path(str(INSTALLER), run_name="production_config_test")
    finally:
        sys.path.remove(scripts)


def test_environment_is_exact_digest_pinned_and_fail_closed() -> None:
    functions = _load()
    backup = {name: f"backup-{name}" for name in functions["BACKUP_KEYS"]}
    journal = {name: f"journal-{name}" for name in functions["JOURNAL_KEYS"]}
    commit = "a" * 40

    rendered = functions["_render_environment"](commit, backup, journal).decode()
    values = dict(line.split("=", 1) for line in rendered.splitlines())

    assert values["SMC_APPLICATION_COMMIT"] == commit
    assert values["SMC_BACKEND_IMAGE"].endswith(
        "@sha256:85b2e28d80c7c4d9e7208a885c6aa701ff7a95ea6a8b4605c3969cbced78644d"
    )
    assert values["SMC_EDGE_IMAGE"].endswith(
        "@sha256:8875bdf20db85ff8ce2fc850b4524c37022bff27439a56657561062d84289847"
    )
    assert values["SMC_MESSAGING_EXCHANGE_ENABLED"] == "false"
    assert values["SMC_COMMUNITY_NETWORK_ENABLED"] == "false"
    assert values["SMC_CLOSED_ALPHA_ENFORCED"] == "true"
    assert values["SMC_REGISTRATION_INVITE_ONLY"] == "true"
    assert values["SMC_TRUSTED_PROXY_IP"] == "172.29.77.2"
    assert values["SMC_DB_HOST"] == "postgres"
    assert values["SMC_EMAIL_PROVIDER"] == "mailganer"
    assert values["SMC_S3_MANAGE_BUCKET"] == "false"
    assert set(backup.items()) <= set(values.items())
    assert set(journal.items()) <= set(values.items())


def test_provider_credentials_are_required_but_not_written_to_environment() -> None:
    functions = _load()
    source = INSTALLER.read_text(encoding="utf-8")
    backup = {name: f"backup-{name}" for name in functions["BACKUP_KEYS"]}
    journal = {name: f"journal-{name}" for name in functions["JOURNAL_KEYS"]}
    rendered = functions["_render_environment"]("b" * 40, backup, journal).decode()

    for name in functions["PROVIDER_SECRETS"]:
        assert name in source
        assert f"{name}=" not in rendered
    assert "getpass" not in source
    assert "docker compose" not in source


def test_social_activation_is_explicit_and_requires_a_verified_contact() -> None:
    functions = _load()
    backup = {name: f"backup-{name}" for name in functions["BACKUP_KEYS"]}
    journal = {name: f"journal-{name}" for name in functions["JOURNAL_KEYS"]}

    rendered = functions["_render_environment"](
        "c" * 40,
        backup,
        journal,
        social_enabled=True,
        privacy_contact_email="privacy@omaverstas.com",
    ).decode()
    values = dict(line.split("=", 1) for line in rendered.splitlines())

    assert values["SMC_COMMUNITY_NETWORK_ENABLED"] == "true"
    assert values["SMC_MESSAGING_EXCHANGE_ENABLED"] == "true"
    assert values["SMC_CLOSED_ALPHA_ENFORCED"] == "true"
    assert values["SMC_REGISTRATION_INVITE_ONLY"] == "true"
    assert values["SMC_PRIVACY_CONTACT_EMAIL"] == "privacy@omaverstas.com"


def test_installer_parses_on_ubuntu_python_3_12() -> None:
    ast.parse(
        INSTALLER.read_text(encoding="utf-8"),
        filename=str(INSTALLER),
        feature_version=(3, 12),
    )
