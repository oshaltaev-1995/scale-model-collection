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
