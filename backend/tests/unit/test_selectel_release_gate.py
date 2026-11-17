from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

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


def _test_gate(tmp_path: Path) -> gate.Gate:
    return gate.Gate(
        repository=tmp_path / "repository",
        release="a" * 40,
        evidence_root=tmp_path / "evidence",
        components=set(),
        publish=False,
    )


def test_storage_preflight_requires_reserve_on_actual_docker_volume(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    release = _test_gate(tmp_path)
    release.env["DOCKER_HOST"] = "unix:///run/user/1234/docker.sock"
    release.env.pop("DOCKER_CONTEXT", None)
    docker_root = tmp_path / "rootless-storage"
    docker_root.mkdir()
    maximum = gate.MIN_AVAILABLE_DISK_BYTES + gate.START_DISK_RESERVE_BYTES
    free_at = {docker_root: maximum - 1}
    monkeypatch.setattr(
        gate.shutil, "disk_usage", lambda path: SimpleNamespace(free=free_at.get(path, maximum))
    )
    monkeypatch.setattr(
        release,
        "_run",
        lambda *_args, **_kwargs: json.dumps(str(docker_root)) + "\n" + '["name=rootless"]',
    )
    with pytest.raises(gate.GateError, match="Docker data:"):
        release._storage_preflight()
    free_at[docker_root] = maximum
    release._storage_preflight()


def test_storage_preflight_refuses_remote_endpoint_before_docker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    release = _test_gate(tmp_path)
    release.env["DOCKER_HOST"] = "ssh://builder.invalid"
    monkeypatch.setattr(release, "_run", lambda *_args, **_kw: pytest.fail("Docker queried"))
    with pytest.raises(gate.GateError, match="explicit local rootless Docker socket"):
        release._storage_preflight()


def test_selectel_playwright_uses_exact_real_r1b_fixture_after_readiness(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    release = _test_gate(tmp_path)
    calls: list[tuple[str, list[str]]] = []

    def record(name: str, command: list[str]) -> None:
        calls.append((name, command))

    monkeypatch.setattr(release, "_run", record)
    release._backend_and_frontend()

    readiness, seed, frontend, cleanup = [command for _, command in calls[-4:]]
    assert readiness[-5:] == ["up", "--detach", "--wait", "backend", "worker"]
    assert seed == release._compose(
        "run",
        "--rm",
        "--no-deps",
        "--env",
        "SMC_RUN_DATABASE_TESTS=1",
        "--env",
        "SMC_R1B_REAL_CATALOGUE=1",
        "backend",
        "uv",
        "run",
        "python",
        "scripts/r1b_guest_catalogue_fixture.py",
        "seed",
    )
    assert cleanup == [*seed[:-1], "cleanup"]
    assert frontend[:-1] == release._compose(
        "run", "--rm", "--env", "SMC_R1B_REAL_CATALOGUE=1", "frontend-gate", "bash", "-ceu"
    )
    assert "npm run test:e2e -- --workers=1" in frontend[-1]


@pytest.mark.parametrize("first_failure", ["seed", "frontend", "cleanup"])
def test_selectel_r1b_cleanup_preserves_first_failure(
    first_failure: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    release = _test_gate(tmp_path)
    original_error = gate.GateError(first_failure)
    commands = []

    def fail(name: str, command: list[str]) -> None:
        if "scripts/r1b_guest_catalogue_fixture.py" in command:
            phase = command[-1]
        elif "frontend-gate" in command and "run" in command:
            phase = "frontend"
        else:
            return
        commands.append(phase)
        if phase == first_failure:
            raise original_error
        if phase == "cleanup":
            raise gate.GateError("also failed cleanup")

    monkeypatch.setattr(release, "_run", fail)

    with pytest.raises(gate.GateError) as caught:
        release._backend_and_frontend()

    assert caught.value is original_error
    assert commands == (
        ["seed", "cleanup"] if first_failure == "seed" else ["seed", "frontend", "cleanup"]
    )


def test_failed_release_evidence_retains_first_failed_step(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    release = _test_gate(tmp_path)
    original_error = gate.GateError("frontend failed")

    def fail() -> None:
        release.steps.extend(
            [
                gate.StepResult("frontend", 1, "fail"),
                gate.StepResult("cleanup", 1, "fail"),
            ]
        )
        raise original_error

    monkeypatch.setattr(release, "_prepare", lambda: None)
    monkeypatch.setattr(release, "_validate_compose", lambda: None)
    monkeypatch.setattr(release, "_backend_and_frontend", fail)
    monkeypatch.setattr(release, "cleanup", lambda: None)
    with pytest.raises(gate.GateError) as caught:
        release.run()

    assert caught.value is original_error
    receipt = json.loads((release.evidence_dir / "gate.json").read_bytes())
    assert receipt["status"] == "failed"
    assert receipt["failure"] == "frontend"
    assert [step["name"] for step in receipt["steps"]] == ["frontend", "cleanup"]
