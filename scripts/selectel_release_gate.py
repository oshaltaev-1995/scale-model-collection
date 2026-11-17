#!/usr/bin/env python3
"""Run the production release gates in an isolated rootless Docker daemon."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

RELEASE_PATTERN = re.compile(r"^[0-9a-f]{40}$")
TRIVY_IMAGE = (
    "aquasec/trivy:0.76.0@sha256:2416d1f74045b57274df1a340eee6b510cacd73c66a6ccb8da092b117eb7d222"
)
TRIVY_SCAN_TIMEOUT = "30m"

HERMETIC_TEST_ENV = (
    "SMC_PUBLIC_APP_LOCALE_PATH_EN",
    "SMC_PUBLIC_APP_LOCALE_PATH_RU",
    "SMC_SESSION_COOKIE_NAME",
    "SMC_CSRF_SIGNING_SECRET",
    "SMC_EMAIL_PROVIDER",
    "SMC_EMAIL_PAYLOAD_KEY",
    "SMC_EMAIL_SENDER_ADDRESS",
    "SMC_EMAIL_SENDER_NAME",
    "SMC_EMAIL_SMTP_HOST",
    "SMC_EMAIL_SMTP_PORT",
    "SMC_EMAIL_SMTP_TIMEOUT_SECONDS",
    "SMC_S3_MANAGE_BUCKET",
    "SMC_MESSAGING_EXCHANGE_ENABLED",
    "SMC_COMMUNITY_NETWORK_ENABLED",
    "SMC_REGISTRATION_INVITE_ONLY",
)
GHCR_ROOT = "ghcr.io/oshaltaev-1995"
MIN_AVAILABLE_MEMORY_BYTES = 4 * 1024**3
MIN_AVAILABLE_DISK_BYTES = 20 * 1024**3
START_DISK_RESERVE_BYTES = 12 * 1024**3
MAX_LOAD_PER_CPU = 1.5

SCRIPT_CHECK_PATHS = (
    "/scripts/p7_6_postgres_smoke.py",
    "/scripts/p7_9_secret_file.py",
    "/scripts/p7_9_secrets_smoke.py",
    "/scripts/p7_11_health_smoke.py",
    "/scripts/p7_12_host_status.py",
    "/scripts/p7_12_observability_smoke.py",
    "/scripts/p7_13_backup_restore_smoke.py",
    "/scripts/p7_14_deploy_safety_smoke.py",
    "/scripts/p7_18_bounded_smoke.py",
    "/scripts/p7_18_deployment_rollback_smoke.py",
    "/scripts/infra2_install_storage_credentials.py",
    "/scripts/infra2_storage_migration.py",
    "/scripts/infra2_freshness_checkpoint.py",
    "/scripts/infra2b_install_backup_credentials.py",
    "/scripts/infra2b_backup_destination.py",
    "/scripts/infra2b_cloud_restore_drill.py",
    "/scripts/install_cloudflare_dns_credentials.py",
    "/scripts/install_mailganer_credentials.py",
    "/scripts/install_erasure_journal_credentials.py",
    "/scripts/install_release_closure_monitoring.py",
    "/scripts/install_release_closure_production_config.py",
    "/scripts/release_closure_catalogue_import.py",
    "/scripts/release_closure_erasure_restore_drill.py",
    "/scripts/release_closure_host_monitor.py",
    "/scripts/selectel_release_gate.py",
    "/infra/backup/backup_tool.py",
)
FOUNDATION_SMOKES = (
    "scripts/p7_5_edge_smoke.py",
    "scripts/p7_6_postgres_smoke.py",
    "scripts/p7_9_secrets_smoke.py",
    "scripts/p7_11_health_smoke.py",
    "scripts/p7_12_observability_smoke.py",
    "scripts/p7_13_backup_restore_smoke.py",
    "scripts/p7_14_deploy_safety_smoke.py",
    "scripts/p7_18_deployment_rollback_smoke.py",
)


class GateError(RuntimeError):
    """A release gate refused or failed."""


GATE_EXCEPTIONS = (GateError, OSError, json.JSONDecodeError)


@dataclass(frozen=True)
class StepResult:
    name: str
    duration_seconds: float
    status: str


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


def _read_mem_available() -> int:
    for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise GateError("MemAvailable is unavailable")


def hermetic_pytest_command(*paths: str) -> list[str]:
    """Build a pytest argv that cannot inherit mutable application settings."""

    return [
        "env",
        *(argument for name in HERMETIC_TEST_ENV for argument in ("-u", name)),
        "uv",
        "run",
        "pytest",
        *paths,
    ]


def validate_release(value: str) -> str:
    if not RELEASE_PATTERN.fullmatch(value):
        raise GateError("release must be one lowercase 40-character Git SHA")
    return value


def count_critical_high(report: dict[str, Any]) -> int:
    return sum(
        1
        for result in report.get("Results") or []
        for vulnerability in result.get("Vulnerabilities") or []
        if vulnerability.get("Severity") in {"CRITICAL", "HIGH"}
    )


def validate_compose_contract(configuration: dict[str, Any], checkout: Path) -> None:
    checkout = checkout.resolve()
    services = configuration.get("services")
    if not isinstance(services, dict) or not services:
        raise GateError("gate Compose configuration has no services")
    for name, service in services.items():
        if service.get("privileged"):
            raise GateError(f"{name}: privileged containers are forbidden")
        for key in ("pid", "ipc", "network_mode"):
            if service.get(key) == "host":
                raise GateError(f"{name}: host {key} is forbidden")
        if service.get("devices") or service.get("cap_add"):
            raise GateError(f"{name}: devices/cap_add are forbidden")
        for volume in service.get("volumes") or []:
            if volume.get("type") != "bind":
                continue
            source = Path(volume["source"]).resolve()
            if source != checkout and checkout not in source.parents:
                raise GateError(f"{name}: bind mount escapes the release checkout")
            if not volume.get("read_only"):
                raise GateError(f"{name}: release bind mounts must be read-only")
        for port in service.get("ports") or []:
            host_ip = port.get("host_ip")
            if host_ip not in {"127.0.0.1", "::1"}:
                raise GateError(f"{name}: published ports must bind loopback only")


class Gate:
    def __init__(
        self,
        *,
        repository: Path,
        release: str,
        evidence_root: Path,
        components: set[str],
        publish: bool,
    ) -> None:
        self.repository = repository.resolve()
        self.release = validate_release(release)
        self.evidence_dir = evidence_root.resolve() / self.release
        self.checkout = self.repository.parent / "worktrees" / self.release
        self.components = components
        self.publish = publish
        self.project = f"omaverstas-gate-{release[:12]}"
        self.steps: list[StepResult] = []
        self.disk_paths = {
            "checkout": self.repository.parent,
            "evidence": self.evidence_dir,
        }
        self.compose_validated = False
        self.images: dict[str, str] = {}
        self.started_at = _utc_now()
        self.env = os.environ.copy()
        self.env.update(
            {
                "CI": "1",
                "COMPOSE_PROJECT_NAME": self.project,
                "DOCKER_BUILDKIT": "1",
            }
        )

    def _run(
        self,
        name: str,
        command: Sequence[str],
        *,
        cwd: Path | None = None,
        capture: bool = False,
    ) -> str:
        self._resource_guard()
        started = time.monotonic()
        print(f"\n=== {name} ===", flush=True)
        try:
            completed = subprocess.run(  # noqa: S603 - argv is assembled from allowlisted commands
                list(command),
                cwd=cwd or self.checkout,
                env=self.env,
                check=True,
                text=True,
                stdout=subprocess.PIPE if capture else None,
            )
        except subprocess.CalledProcessError as exc:
            self.steps.append(
                StepResult(
                    name=name,
                    duration_seconds=round(time.monotonic() - started, 3),
                    status="fail",
                )
            )
            self._write_evidence("failed", failure=name)
            raise GateError(f"gate step failed: {name}") from exc
        finally:
            print(f"[timing] {name}: {time.monotonic() - started:.3f}s", flush=True)
        self.steps.append(
            StepResult(
                name=name,
                duration_seconds=round(time.monotonic() - started, 3),
                status="pass",
            )
        )
        return completed.stdout or ""

    def _resource_guard(self) -> None:
        memory = _read_mem_available()
        cpus = os.cpu_count() or 1
        load = os.getloadavg()[0]
        if memory < MIN_AVAILABLE_MEMORY_BYTES:
            raise GateError(f"available memory gate failed: {memory} bytes")
        self._check_storage(MIN_AVAILABLE_DISK_BYTES)
        if load > cpus * MAX_LOAD_PER_CPU:
            raise GateError(f"host load gate failed: load1={load:.2f}, cpus={cpus}")

    def _check_storage(self, minimum: int, *, report: bool = False) -> None:
        for name, path in self.disk_paths.items():
            free = shutil.disk_usage(path).free
            if report:
                print(f"[disk] {name}: {free // 1024**2} MiB free", flush=True)
            if free < minimum:
                raise GateError(
                    f"{name}: {free // 1024**2} MiB free; requires {minimum // 1024**2} MiB"
                )

    def _storage_preflight(self) -> None:
        endpoint = self.env.get("DOCKER_HOST", "")
        if not endpoint.startswith("unix:///") or self.env.get("DOCKER_CONTEXT"):
            raise GateError("release gate requires an explicit local rootless Docker socket")
        reply = self._run(
            "inspect rootless Docker storage",
            [
                "docker",
                "info",
                "--format",
                "{{json .DockerRootDir}}\n{{json .SecurityOptions}}",
            ],
            cwd=self.repository,
            capture=True,
        ).strip()
        storage, separator, options = reply.partition("\n")
        root = json.loads(storage) if separator else None
        if not isinstance(root, str):
            raise GateError("Docker did not provide its storage root and security options")
        docker_root = Path(root)
        security_options = json.loads(options)
        if (
            not docker_root.is_absolute()
            or not docker_root.is_dir()
            or not isinstance(security_options, list)
            or "name=rootless" not in security_options
        ):
            raise GateError("Docker storage preflight requires a local rootless daemon")
        self.disk_paths["Docker data"] = docker_root
        self._check_storage(MIN_AVAILABLE_DISK_BYTES + START_DISK_RESERVE_BYTES, report=True)

    def _compose(self, *arguments: str) -> list[str]:
        return [
            "docker",
            "compose",
            "--project-name",
            self.project,
            "--file",
            "compose.automation.yaml",
            "--file",
            "compose.selectel-gate.yaml",
            *arguments,
        ]

    def _prepare(self) -> None:
        if os.geteuid() == 0:
            raise GateError("release gate must not run as root")
        for command in ("docker", "git", "make", "python3"):
            if shutil.which(command) is None:
                raise GateError(f"required command is unavailable: {command}")
        self.evidence_dir.mkdir(parents=True, mode=0o700, exist_ok=True)
        os.chmod(self.evidence_dir, 0o700)
        started = time.monotonic()
        try:
            self._storage_preflight()
        except GATE_EXCEPTIONS:
            self.steps.append(StepResult("storage preflight", time.monotonic() - started, "fail"))
            raise
        self.steps.append(StepResult("storage preflight", time.monotonic() - started, "pass"))
        self._run(
            "fetch origin/main",
            ["git", "fetch", "--prune", "origin", "main"],
            cwd=self.repository,
        )
        resolved = self._run(
            "resolve release",
            ["git", "rev-parse", "origin/main"],
            cwd=self.repository,
            capture=True,
        ).strip()
        if resolved != self.release:
            raise GateError(f"release is not current origin/main: expected {resolved}")
        self._run(
            "verify release object",
            ["git", "cat-file", "-e", f"{self.release}^{{commit}}"],
            cwd=self.repository,
        )
        if self.checkout.exists():
            self._run(
                "remove previous detached worktree",
                ["git", "worktree", "remove", "--force", str(self.checkout)],
                cwd=self.repository,
            )
        self._run(
            "prune detached worktrees",
            ["git", "worktree", "prune"],
            cwd=self.repository,
        )
        self.checkout.parent.mkdir(parents=True, exist_ok=True)
        self._run(
            "create detached worktree",
            ["git", "worktree", "add", "--detach", str(self.checkout), self.release],
            cwd=self.repository,
        )
        dirty = self._run("verify clean worktree", ["git", "status", "--porcelain"], capture=True)
        if dirty.strip():
            raise GateError("release worktree is dirty")

    def _validate_compose(self) -> None:
        raw = self._run(
            "render gate Compose",
            self._compose("config", "--format", "json"),
            capture=True,
        )
        try:
            configuration = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise GateError("Compose did not return valid JSON") from exc
        validate_compose_contract(configuration, self.checkout)
        self.compose_validated = True

    def _backend_and_frontend(self) -> None:
        self._run("secret hygiene", ["python3", "scripts/check_secret_hygiene.py"])
        self._run("documentation links", ["python3", "scripts/check_markdown_links.py"])
        self._run(
            "builder installer shell syntax",
            ["bash", "-n", "infra/production/install-selectel-release-builder.sh"],
        )
        self._run(
            "build isolated test images",
            self._compose("build", "--pull", "backend", "frontend-gate"),
        )
        self._run(
            "start isolated dependencies",
            self._compose("up", "--detach", "--wait", "postgres", "garage", "mailpit"),
        )
        self._run(
            "apply test migrations",
            self._compose("run", "--rm", "backend", "uv", "run", "alembic", "upgrade", "head"),
        )
        self._run(
            "backend format",
            self._compose("run", "--rm", "backend", "uv", "run", "ruff", "format", "--check", "."),
        )
        self._run(
            "backend lint",
            self._compose("run", "--rm", "backend", "uv", "run", "ruff", "check", "."),
        )
        self._run(
            "backend types",
            self._compose("run", "--rm", "backend", "uv", "run", "mypy"),
        )
        # Keep production-like integration settings out of the unit-settings
        # process. A single combined pytest process lets integration imports
        # and caches leak environment-derived Settings into later unit tests.
        # Both suites remain mandatory; this is isolation, not reduced scope.
        self._run(
            "backend integration tests",
            self._compose(
                "run",
                "--rm",
                "--env",
                "SMC_RUN_DATABASE_TESTS=1",
                "--env",
                "SMC_RUN_S3_TESTS=1",
                "--env",
                "SMC_S3_PUBLIC_ENDPOINT_URL=http://garage:3900",
                "backend",
                *hermetic_pytest_command(
                    "--durations=25", "--durations-min=0.1", "tests/integration"
                ),
            ),
        )
        self._run(
            "backend unit tests",
            self._compose(
                "run",
                "--rm",
                "backend",
                *hermetic_pytest_command("tests/unit"),
            ),
        )
        scripts = [*SCRIPT_CHECK_PATHS]
        for action in (("format", "--check"), ("check",)):
            self._run(
                f"deployment scripts ruff {' '.join(action)}",
                self._compose("run", "--rm", "backend", "uv", "run", "ruff", *action, *scripts),
            )
        self._run(
            "Alembic drift check",
            self._compose("run", "--rm", "backend", "uv", "run", "alembic", "check"),
        )
        self._run(
            "Python dependency audit",
            self._compose("run", "--rm", "backend", "uv", "run", "pip-audit"),
        )
        self._run(
            "start isolated application",
            self._compose("up", "--detach", "--wait", "backend", "worker"),
        )
        frontend_command = (
            "npm run format:check && npm run i18n:check && npm run lint && "
            "npm test && npm run build && npm run test:e2e -- --workers=1 && "
            "npm audit --omit=dev --audit-level=high"
        )
        fixture = self._compose(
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
        )
        frontend_failed = False
        try:
            self._run("seed isolated R1B Catalogue fixture", [*fixture, "seed"])
            self._run(
                "frontend checks, build, and Playwright",
                self._compose(
                    "run",
                    "--rm",
                    "--env",
                    "SMC_R1B_REAL_CATALOGUE=1",
                    "frontend-gate",
                    "bash",
                    "-ceu",
                    frontend_command,
                ),
            )
        except BaseException:
            frontend_failed = True
            raise
        finally:
            try:
                self._run("remove isolated R1B Catalogue fixture", [*fixture, "cleanup"])
            except GATE_EXCEPTIONS as cleanup_error:
                if not frontend_failed:
                    raise
                print(f"R1B fixture cleanup also failed: {cleanup_error}", file=sys.stderr)

    def _foundation(self) -> None:
        self._run(
            "stop main isolated stack",
            self._compose("down", "--volumes", "--remove-orphans"),
        )
        env = self.env.copy()
        # The rollback rehearsal uses the current backend/worker source at 0079.
        # The older bootstrap predates the legal configuration and signup contract.
        env["SMC_P718_PREVIOUS_RELEASE"] = "487a1844369e9a122a0a660b8ab49a3fceacddea"
        previous = self.env
        self.env = env
        try:
            for smoke in FOUNDATION_SMOKES:
                self._run(f"foundation {Path(smoke).stem}", ["python3", smoke])
        finally:
            self.env = previous

    def _ensure_registry_auth(self) -> None:
        configuration = Path.home() / ".docker" / "config.json"
        if not configuration.is_file() or configuration.stat().st_mode & 0o077:
            raise GateError("builder Docker credential file is missing or not mode 0600")
        payload = json.loads(configuration.read_text(encoding="utf-8"))
        if "ghcr.io" not in (payload.get("auths") or {}):
            raise GateError("builder has no GHCR credential")

    def _builder(self) -> str:
        output = self._run("inspect release builder", ["docker", "buildx", "ls"], capture=True)
        if "omaverstas-release" not in output:
            self._run(
                "create release builder",
                [
                    "docker",
                    "buildx",
                    "create",
                    "--name",
                    "omaverstas-release",
                    "--driver",
                    "docker-container",
                    "--use",
                ],
            )
        else:
            self._run(
                "select release builder",
                ["docker", "buildx", "use", "omaverstas-release"],
            )
        self._run("bootstrap release builder", ["docker", "buildx", "inspect", "--bootstrap"])
        return "omaverstas-release"

    def _build_scan_publish(self) -> None:
        if not self.components:
            return
        if not self.publish:
            raise GateError("image components require --publish so the scanned digest is immutable")
        self._ensure_registry_auth()
        builder = self._builder()
        for component in sorted(self.components):
            metadata = self.evidence_dir / f"build-{component}.json"
            dockerfile = f"infra/docker/{component}.Dockerfile"
            tag = f"{GHCR_ROOT}/oma-verstas-{component}:release-{self.release}"
            self._run(
                f"build and publish {component}",
                [
                    "docker",
                    "buildx",
                    "build",
                    "--builder",
                    builder,
                    "--platform",
                    "linux/amd64",
                    "--pull",
                    "--no-cache",
                    "--provenance=mode=max",
                    "--sbom=true",
                    "--push",
                    "--file",
                    dockerfile,
                    "--tag",
                    tag,
                    "--label",
                    f"org.opencontainers.image.revision={self.release}",
                    "--metadata-file",
                    str(metadata),
                    ".",
                ],
            )
            build_metadata = json.loads(metadata.read_text(encoding="utf-8"))
            digest = build_metadata.get("containerimage.digest")
            if not isinstance(digest, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
                raise GateError(f"{component}: build did not return an immutable digest")
            reference = f"{GHCR_ROOT}/oma-verstas-{component}@{digest}"
            manifest = self._run(
                f"read immutable {component} manifest",
                ["docker", "buildx", "imagetools", "inspect", "--raw", reference],
                capture=True,
            )
            (self.evidence_dir / f"manifest-{component}.json").write_text(
                manifest, encoding="utf-8"
            )
            parsed_manifest = json.loads(manifest)
            attestations = [
                descriptor
                for descriptor in parsed_manifest.get("manifests") or []
                if (descriptor.get("annotations") or {}).get("vnd.docker.reference.type")
                == "attestation-manifest"
            ]
            if not attestations:
                raise GateError(f"{component}: SBOM/provenance attestation manifest is missing")
            report_name = f"trivy-{component}.json"
            self._run(
                f"scan immutable {component}",
                [
                    "docker",
                    "run",
                    "--rm",
                    "--security-opt",
                    "no-new-privileges:true",
                    "--volume",
                    f"{Path.home() / '.docker'}:/root/.docker:ro",
                    "--volume",
                    f"{self.evidence_dir}:/evidence",
                    TRIVY_IMAGE,
                    "image",
                    "--timeout",
                    TRIVY_SCAN_TIMEOUT,
                    "--scanners",
                    "vuln",
                    "--pkg-types",
                    "os,library",
                    "--severity",
                    "CRITICAL,HIGH",
                    "--ignore-unfixed=false",
                    "--format",
                    "json",
                    "--output",
                    f"/evidence/{report_name}",
                    reference,
                ],
            )
            report = json.loads((self.evidence_dir / report_name).read_text(encoding="utf-8"))
            findings = count_critical_high(report)
            if findings:
                raise GateError(
                    f"{component}: immutable image has {findings} Critical/High findings"
                )
            self.images[component] = reference

    def _write_evidence(self, status: str, *, failure: str | None = None) -> None:
        self.evidence_dir.mkdir(parents=True, mode=0o700, exist_ok=True)
        payload = {
            "schema": "omaverstas-selectel-release-gate-v1",
            "release": self.release,
            "origin": "origin/main",
            "runner": "selectel-rootless-v1",
            "started_at": self.started_at,
            "finished_at": _utc_now(),
            "status": status,
            "failure": failure,
            "components": sorted(self.components),
            "images": self.images,
            "critical_high": 0 if status == "pass" else None,
            "steps": [asdict(step) for step in self.steps],
        }
        destination = self.evidence_dir / "gate.json"
        temporary = destination.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(payload, sort_keys=True) + "\n", encoding="utf-8")
        os.chmod(temporary, 0o600)
        temporary.replace(destination)

    def cleanup(self) -> None:
        if not self.compose_validated:
            return
        subprocess.run(  # noqa: S603 - fixed Compose cleanup argv
            self._compose("down", "--volumes", "--remove-orphans"),
            cwd=self.checkout if self.checkout.exists() else self.repository,
            env=self.env,
            check=False,
        )

    def run(self) -> None:
        try:
            self._prepare()
            self._validate_compose()
            self._backend_and_frontend()
            self._foundation()
            self._build_scan_publish()
            self._write_evidence("pass")
        except GATE_EXCEPTIONS:
            failure = next(
                (step.name for step in self.steps if step.status == "fail"),
                "release_gate",
            )
            self._write_evidence("failed", failure=failure)
            raise
        finally:
            self.cleanup()


def _components(value: str) -> set[str]:
    if value == "none":
        return set()
    components = set(value.split(","))
    if not components or not components <= {"backend", "edge"}:
        raise argparse.ArgumentTypeError("components must be none, backend, edge, or backend,edge")
    return components


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--release", required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--components", type=_components, default=set())
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    lock_path = args.evidence_root.parent / "gate.lock"
    lock_path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    try:
        with lock_path.open("w", encoding="utf-8") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            gate = Gate(
                repository=args.repository,
                release=args.release,
                evidence_root=args.evidence_root,
                components=args.components,
                publish=args.publish,
            )
            gate.run()
    except BlockingIOError:
        print("another Selectel release gate holds the lock", file=sys.stderr)
        return 2
    except (GateError, OSError, json.JSONDecodeError) as exc:
        print(f"Selectel release gate failed: {exc}", file=sys.stderr)
        return 1
    print(f"Selectel release gate passed for {args.release}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
