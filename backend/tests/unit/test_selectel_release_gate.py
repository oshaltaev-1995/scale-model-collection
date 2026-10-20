from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location(
    "selectel_release_gate", ROOT / "scripts" / "selectel_release_gate.py"
)
assert SPEC is not None and SPEC.loader is not None
gate = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = gate
SPEC.loader.exec_module(gate)


def test_release_requires_exact_lowercase_sha() -> None:
    release = "a" * 40
    assert gate.validate_release(release) == release
    for invalid in ("a" * 39, "A" * 40, "main", "../" + release):
        with pytest.raises(gate.GateError):
            gate.validate_release(invalid)


def test_critical_high_count_is_not_waived() -> None:
    report = {
        "Results": [
            {
                "Vulnerabilities": [
                    {"Severity": "CRITICAL"},
                    {"Severity": "HIGH"},
                    {"Severity": "MEDIUM"},
                ]
            }
        ]
    }
    assert gate.count_critical_high(report) == 2
    assert gate.count_critical_high({"Results": None}) == 0


def test_immutable_image_scan_has_bounded_extended_timeout() -> None:
    source = (ROOT / "scripts" / "selectel_release_gate.py").read_text(encoding="utf-8")

    assert gate.TRIVY_SCAN_TIMEOUT == "30m"
    assert '"--timeout",\n                    TRIVY_SCAN_TIMEOUT,' in source
    assert '"--severity",\n                    "CRITICAL,HIGH",' in source
    assert '"--pkg-types",\n                    "os,library",' in source


def test_compose_contract_accepts_readonly_checkout_mounts(tmp_path: Path) -> None:
    source = tmp_path / "release" / "scripts"
    source.mkdir(parents=True)
    configuration = {
        "services": {
            "backend": {
                "privileged": False,
                "security_opt": ["no-new-privileges:true"],
                "volumes": [{"type": "bind", "source": str(source), "read_only": True}],
                "ports": [{"host_ip": "127.0.0.1", "published": "18100", "target": 8000}],
            }
        }
    }
    gate.validate_compose_contract(configuration, tmp_path / "release")


@pytest.mark.parametrize(
    "service",
    [
        {"privileged": True},
        {"network_mode": "host"},
        {"devices": ["/dev/kvm"]},
        {"cap_add": ["SYS_ADMIN"]},
        {
            "ports": [
                {"host_ip": "0.0.0.0", "published": "18100", "target": 8000}  # noqa: S104
            ]
        },
    ],
)
def test_compose_contract_rejects_host_escape(service: dict[str, object], tmp_path: Path) -> None:
    with pytest.raises(gate.GateError):
        gate.validate_compose_contract({"services": {"candidate": service}}, tmp_path)


def test_compose_contract_rejects_writable_or_external_bind(tmp_path: Path) -> None:
    release = tmp_path / "release"
    release.mkdir()
    for volume in (
        {"type": "bind", "source": str(release / "scripts"), "read_only": False},
        {"type": "bind", "source": "/etc/omaverstas", "read_only": True},
    ):
        with pytest.raises(gate.GateError):
            gate.validate_compose_contract(
                {"services": {"candidate": {"volumes": [volume]}}}, release
            )


def test_frontend_gate_bundles_production_csp_source() -> None:
    dockerfile = (ROOT / "infra/docker/frontend-gate.Dockerfile").read_text(encoding="utf-8")

    assert (
        "COPY infra/proxy/security-headers.conf "
        "/workspace/infra/proxy/security-headers.conf" in dockerfile
    )


def test_backend_test_suites_use_separate_hermetic_processes() -> None:
    integration = gate.hermetic_pytest_command("tests/integration")
    unit = gate.hermetic_pytest_command("tests/unit")

    assert integration[-4:] == ["uv", "run", "pytest", "tests/integration"]
    assert unit[-4:] == ["uv", "run", "pytest", "tests/unit"]
    for name in gate.HERMETIC_TEST_ENV:
        assert integration.count(name) == 1
        assert unit.count(name) == 1
