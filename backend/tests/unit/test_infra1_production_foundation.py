"""INFRA-1 host/bootstrap and production Compose safety contract."""

from __future__ import annotations

import copy
import json
import runpy
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, cast

import pytest

ROOT = Path(__file__).resolve().parents[3]
PREFLIGHT = ROOT / "scripts" / "infra1_compose_preflight.py"
PRODUCTION = ROOT / "infra" / "production"


def _functions() -> dict[str, Any]:
    return runpy.run_path(str(PREFLIGHT), run_name="infra1_compose_preflight")


@pytest.mark.skipif(shutil.which("docker") is None, reason="Docker CLI is required")
def test_current_production_compose_graph_is_fail_closed_and_private() -> None:
    functions = _functions()
    with tempfile.TemporaryDirectory(prefix="infra1-test-") as directory:
        environment_file = functions["_write_synthetic_environment"](Path(directory))
        configuration = functions["_compose_configuration"](environment_file)
        result = functions["validate_configuration"](configuration)

    assert result["status"] == "pass"
    assert result["feature_enabled"] is False
    services = configuration["services"]
    assert services["backend"]["environment"]["SMC_DB_POOL_TIMEOUT_SECONDS"] == "10"
    assert "SMC_DB_POOL_TIMEOUT_SECONDS" not in services["worker"]["environment"]
    assert result["public_bindings_when_activated"] == [
        "edge:443->8443/tcp",
        "edge:80->8080/tcp",
    ]


@pytest.mark.skipif(shutil.which("docker") is None, reason="Docker CLI is required")
def test_preflight_rejects_internal_publish_and_unsafe_feature_enablement() -> None:
    functions = _functions()
    with tempfile.TemporaryDirectory(prefix="infra1-test-") as directory:
        environment_file = functions["_write_synthetic_environment"](Path(directory))
        configuration = functions["_compose_configuration"](environment_file)

    error = cast(type[Exception], functions["PreflightError"])
    public_backend = copy.deepcopy(configuration)
    public_backend["services"]["backend"]["ports"] = [
        {"protocol": "tcp", "published": "8000", "target": 8000}
    ]
    with pytest.raises(error, match="internal service publishes"):
        functions["validate_configuration"](public_backend)

    enabled = copy.deepcopy(configuration)
    enabled["services"]["backend"]["environment"]["SMC_MESSAGING_EXCHANGE_ENABLED"] = "true"
    with pytest.raises(error, match="must change together"):
        functions["validate_configuration"](enabled)

    missing_contact = copy.deepcopy(configuration)
    for name in ("backend", "worker"):
        missing_contact["services"][name]["environment"]["SMC_MESSAGING_EXCHANGE_ENABLED"] = "true"
        missing_contact["services"][name]["environment"]["SMC_COMMUNITY_NETWORK_ENABLED"] = "true"
    with pytest.raises(error, match="requires a privacy contact"):
        functions["validate_configuration"](missing_contact)

    safe_activation = copy.deepcopy(missing_contact)
    for name in ("backend", "worker"):
        safe_activation["services"][name]["environment"]["SMC_PRIVACY_CONTACT_EMAIL"] = (
            "privacy@omaverstas.com"
        )
    assert functions["validate_configuration"](safe_activation)["feature_enabled"] is True

    bucket_management = copy.deepcopy(configuration)
    bucket_management["services"]["worker"]["environment"]["SMC_S3_MANAGE_BUCKET"] = "true"
    with pytest.raises(error, match="bucket management must remain false"):
        functions["validate_configuration"](bucket_management)

    wildcard_proxy = copy.deepcopy(configuration)
    wildcard_proxy["services"]["backend"]["environment"]["SMC_TRUSTED_PROXY_IP"] = "*"
    with pytest.raises(error, match="trusted proxy must be one exact IP"):
        functions["validate_configuration"](wildcard_proxy)

    mismatched_proxy = copy.deepcopy(configuration)
    mismatched_proxy["services"]["edge"]["networks"]["application"]["ipv4_address"] = "172.29.77.3"
    with pytest.raises(error, match="edge private IP must exactly match"):
        functions["validate_configuration"](mismatched_proxy)

    edge_collision = copy.deepcopy(configuration)
    edge_collision["services"]["backend"]["networks"]["application"]["ipv4_address"] = "172.29.77.2"
    with pytest.raises(error, match="backend must reserve its exact private application IP"):
        functions["validate_configuration"](edge_collision)

    dynamic_worker_ip = copy.deepcopy(configuration)
    del dynamic_worker_ip["services"]["worker"]["networks"]["application"]["ipv4_address"]
    with pytest.raises(error, match="worker must reserve its exact private application IP"):
        functions["validate_configuration"](dynamic_worker_ip)

    unsafe_launcher = copy.deepcopy(configuration)
    unsafe_launcher["services"]["backend"]["command"] = ["uvicorn", "app:app"]
    with pytest.raises(error, match="trusted-proxy launcher"):
        functions["validate_configuration"](unsafe_launcher)

    missing_provider_egress = copy.deepcopy(configuration)
    del missing_provider_egress["services"]["worker"]["networks"]["provider-egress"]
    with pytest.raises(error, match="unexpected networks for worker"):
        functions["validate_configuration"](missing_provider_egress)

    internal_provider_egress = copy.deepcopy(configuration)
    internal_provider_egress["networks"]["provider-egress"]["internal"] = True
    with pytest.raises(error, match="provider egress network must reach"):
        functions["validate_configuration"](internal_provider_egress)

    missing_recovery_locale = copy.deepcopy(configuration)
    del missing_recovery_locale["services"]["privacy-recovery"]["environment"][
        "SMC_PUBLIC_APP_LOCALE_PATH_RU"
    ]
    with pytest.raises(error, match="privacy recovery must receive both production locale paths"):
        functions["validate_configuration"](missing_recovery_locale)


def test_host_scripts_are_valid_and_do_not_grant_docker_group_access() -> None:
    scripts = (
        PRODUCTION / "bootstrap-host.sh",
        PRODUCTION / "compose.sh",
        PRODUCTION / "host-preflight.sh",
    )
    for script in scripts:
        subprocess.run(["/bin/bash", "-n", str(script)], check=True)  # noqa: S603
        assert script.stat().st_mode & 0o111

    bootstrap = (PRODUCTION / "bootstrap-host.sh").read_text(encoding="utf-8")
    preflight = (PRODUCTION / "host-preflight.sh").read_text(encoding="utf-8")
    assert "usermod -aG docker" not in bootstrap
    assert '"iptables": false' not in bootstrap
    assert "awk '/Candidate:/ && !found {print $2; found=1}'" in bootstrap
    assert "awk '/Candidate:/ {print $2; exit}'" not in bootstrap
    assert "sudo -v" in preflight
    assert "sudo -n sshd -T" in preflight
    daemon = json.loads((PRODUCTION / "docker-daemon.json").read_text(encoding="utf-8"))
    assert daemon == {
        "log-driver": "json-file",
        "log-opts": {"max-file": "5", "max-size": "10m"},
    }
    assert (PRODUCTION / "omaverstas-tmpfiles.conf").read_text(encoding="utf-8") == (
        "d /run/lock/omaverstas 0750 root omaverstas -\n"
    )


def test_automation_image_includes_checks_without_changing_runtime_default() -> None:
    dockerfile = (ROOT / "infra" / "docker" / "backend.Dockerfile").read_text(encoding="utf-8")
    automation = (ROOT / "compose.automation.yaml").read_text(encoding="utf-8")

    assert "ARG SMC_BACKEND_INCLUDE_DEV=false" in dockerfile
    assert 'SMC_BACKEND_INCLUDE_DEV: "true"' in automation


def test_postgres_healthcheck_runs_as_database_owner() -> None:
    compose = (ROOT / "compose.postgres.contract.yaml").read_text(encoding="utf-8")

    assert '"gosu",\n          "postgres",\n          "pg_isready"' in compose
    assert '"setpriv"' not in compose


@pytest.mark.skipif(shutil.which("docker") is None, reason="Docker CLI is required")
def test_registration_switch_reaches_both_production_services(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    functions = _functions()
    error = cast(type[Exception], functions["PreflightError"])
    environment_file = functions["_write_synthetic_environment"](tmp_path)
    template = environment_file.read_text(encoding="utf-8")
    for invite_only in (None, "false", "true"):
        if invite_only is not None:
            environment_file.write_text(
                template + f"SMC_REGISTRATION_INVITE_ONLY={invite_only}\n", encoding="utf-8"
            )
        monkeypatch.setenv(
            "SMC_REGISTRATION_INVITE_ONLY", "true" if invite_only == "false" else "false"
        )
        configuration = functions["_compose_configuration"](environment_file)
        result = functions["validate_configuration"](configuration)
        assert result["registration_invite_only"] is (invite_only != "false")
        assert result["feature_enabled"] is False
        for service in ("backend", "worker"):
            env = configuration["services"][service]["environment"]
            assert env["SMC_CLOSED_ALPHA_ENFORCED"] == "true"
            assert env["SMC_REGISTRATION_INVITE_ONLY"] == (invite_only or "true")
        if invite_only == "false":
            worker = configuration["services"]["worker"]["environment"]
            worker["SMC_REGISTRATION_INVITE_ONLY"] = "true"
            with pytest.raises(error, match="registration gates must match"):
                functions["validate_configuration"](configuration)
            del worker["SMC_REGISTRATION_INVITE_ONLY"]
            with pytest.raises(error, match="registration gate must be explicitly"):
                functions["validate_configuration"](configuration)
            worker["SMC_REGISTRATION_INVITE_ONLY"] = "false"
            worker["SMC_CLOSED_ALPHA_ENFORCED"] = "false"
            with pytest.raises(error, match="Closed Alpha enforcement"):
                functions["validate_configuration"](configuration)


@pytest.mark.parametrize(
    ("declarations", "expected"),
    [
        ("", "true"),
        ("SMC_REGISTRATION_INVITE_ONLY=true", "true"),
        ("SMC_REGISTRATION_INVITE_ONLY=false", "false"),
        ("SMC_REGISTRATION_INVITE_ONLY=", None),
        ("SMC_REGISTRATION_INVITE_ONLY=open", None),
        ("SMC_REGISTRATION_INVITE_ONLY=true\nSMC_REGISTRATION_INVITE_ONLY=false", None),
        ("SMC_REGISTRATION_INVITE_ONLY=false\nSMC_CLOSED_ALPHA_ENFORCED=false", None),
        ("SMC_COMMUNITY_NETWORK_ENABLED=true", None),
        ("SMC_MESSAGING_EXCHANGE_ENABLED=true", None),
    ],
)
def test_production_wrapper_uses_only_protected_admission_setting(
    tmp_path: Path, declarations: str, expected: str | None
) -> None:
    # Simulate the Linux file owners and report only the four fixture switches.
    # This never runs Docker or inspects a real server configuration.
    env_file = tmp_path / "synthetic.env"
    env_file.write_text(
        "SMC_CLOSED_ALPHA_ENFORCED=true\n"
        "SMC_COMMUNITY_NETWORK_ENABLED=false\n"
        "SMC_MESSAGING_EXCHANGE_ENABLED=false\n"
        f"{declarations}\n",
        encoding="utf-8",
    )
    secrets = tmp_path / "empty"
    secrets.mkdir(mode=0o700)
    stat = tmp_path / "stat"
    stat.write_text(
        """#!/bin/sh
if [ "$3" = "$SMC_PRODUCTION_ENV_FILE" ]; then
  if [ "$2" = "%a" ]; then echo 600; else echo root:omaverstas; fi
elif [ "$3" = "$SMC_PRODUCTION_SECRET_ROOT" ]; then
  if [ "$2" = "%a" ]; then echo 700; else echo root:root; fi
else exit 2
fi
""",
        encoding="utf-8",
    )
    docker = tmp_path / "docker"
    docker.write_text(
        """#!/bin/sh
echo "$SMC_CLOSED_ALPHA_ENFORCED $SMC_REGISTRATION_INVITE_ONLY" \
  "$SMC_COMMUNITY_NETWORK_ENABLED $SMC_MESSAGING_EXCHANGE_ENABLED"
""",
        encoding="utf-8",
    )
    for command in (docker, stat):
        command.chmod(0o700)
    result = subprocess.run(  # noqa: S603 - fixed repository wrapper and inert CLI
        ["/bin/bash", str(PRODUCTION / "compose.sh"), "config", "--quiet"],
        env={
            "PATH": f"{tmp_path}:/bin:/usr/bin",
            "SMC_PRODUCTION_ENV_FILE": str(env_file),
            "SMC_PRODUCTION_SECRET_ROOT": str(secrets),
            "SMC_CLOSED_ALPHA_ENFORCED": "false",
            "SMC_REGISTRATION_INVITE_ONLY": "true" if expected == "false" else "false",
            "SMC_COMMUNITY_NETWORK_ENABLED": "true",
            "SMC_MESSAGING_EXCHANGE_ENABLED": "true",
        },
        capture_output=True,
        text=True,
        check=False,
    )
    if expected is None:
        assert result.returncode == 2
        assert not result.stdout
    else:
        assert result.returncode == 0
        assert result.stdout.strip() == f"true {expected} false false"
