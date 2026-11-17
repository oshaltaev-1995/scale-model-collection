#!/usr/bin/env python3
"""Operate two immutable releases and prove offline failure/rollback behavior."""

# ruff: noqa: S101, S310, S603, S607 - fixed local targets and fail-fast rehearsal assertions

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
from datetime import UTC, datetime
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener, urlopen

ROOT = Path(__file__).resolve().parents[1]
PROJECT = f"smc-p7-18-deploy-test-{os.getpid()}"
BACKEND_PORT = "28180"
HTTPS_PORT = "28480"
COMPOSE = [
    "docker",
    "compose",
    "-p",
    PROJECT,
    "-f",
    "compose.automation.yaml",
    "-f",
    "compose.health-test.yaml",
    "-f",
    "compose.deploy-test.yaml",
]


def command(
    arguments: list[str],
    *,
    cwd: Path = ROOT,
    env: dict[str, str] | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        arguments, cwd=cwd, env=env, text=True, capture_output=True, check=False
    )
    if check and result.returncode:
        detail = (result.stderr or result.stdout)[-2000:]
        raise AssertionError(f"command failed ({arguments[-1]}): {detail}")
    return result


def compose(
    *arguments: str, env: dict[str, str], check: bool = True
) -> subprocess.CompletedProcess[str]:
    return command([*COMPOSE, *arguments], env=env, check=check)


def evidence_container_user(
    security_options: list[str] | None = None,
) -> str:
    """Return the container user that owns files created through a bind mount."""
    if security_options is None:
        result = command(["docker", "info", "--format", "{{json .SecurityOptions}}"])
        security_options = json.loads(result.stdout)
    if "name=rootless" in security_options:
        # Container root maps to the unprivileged rootless-daemon owner on the host.
        return "0:0"
    return f"{os.getuid()}:{os.getgid()}"


def http_status(url: str) -> int:
    try:
        with urlopen(url, timeout=5) as response:
            return response.status
    except HTTPError as exc:
        return exc.code
    except OSError:
        return 0


def wait_status(url: str, expected: int = 200) -> None:
    for _ in range(60):
        if http_status(url) == expected:
            return
        time.sleep(0.5)
    raise AssertionError(f"timed out waiting for HTTP {expected}: {url}")


def request_json(opener: object, request: Request) -> tuple[int, dict[str, object]]:
    try:
        response = opener.open(request, timeout=5)  # type: ignore[attr-defined]
    except HTTPError as exc:
        return exc.code, json.loads(exc.read())
    with response:
        return response.status, json.loads(response.read())


def create_smoke_identity(base: str, *, env: dict[str, str]) -> object:
    cookies = CookieJar()
    opener = build_opener(HTTPCookieProcessor(cookies))
    assert request_json(opener, Request(f"{base}/api/v1/auth/csrf"))[0] == 200
    status, legal = request_json(opener, Request(f"{base}/api/v1/legal/configuration"))
    assert status == 200
    csrf = next(cookie.value for cookie in cookies if cookie.name == "XSRF-TOKEN")
    headers = {"Content-Type": "application/json", "Origin": base, "X-XSRF-TOKEN": csrf}
    register = Request(
        f"{base}/api/v1/auth/register",
        data=json.dumps(
            {
                "email": "p718-release-smoke@example.com",
                "password": "isolated p718 release smoke password",
                "preferred_locale": "en",
                "preferred_currency": "EUR",
                "terms_version": legal["terms_version"],
                "accept_terms": True,
                "privacy_policy_version": legal["privacy_policy_version"],
                "acknowledge_privacy_policy": True,
            }
        ).encode(),
        headers=headers,
        method="POST",
    )
    assert request_json(opener, register)[0] == 202
    compose(
        "exec",
        "-T",
        "postgres",
        "psql",
        "-U",
        "smc_test",
        "-d",
        "smc_p718_test",
        "-v",
        "ON_ERROR_STOP=1",
        "-c",
        "UPDATE users SET status='active', email_verified_at=clock_timestamp() "
        "WHERE email='p718-release-smoke@example.com'",
        env=env,
    )
    login = Request(
        f"{base}/api/v1/auth/login",
        data=json.dumps(
            {
                "email": "p718-release-smoke@example.com",
                "password": "isolated p718 release smoke password",
            }
        ).encode(),
        headers=headers,
        method="POST",
    )
    assert request_json(opener, login)[0] == 200
    assert request_json(opener, Request(f"{base}/api/v1/collections"))[0] == 200
    return opener


def existing_smoke(base: str, opener: object) -> None:
    assert request_json(opener, Request(f"{base}/api/v1/collections"))[0] == 200
    assert (
        request_json(opener, Request(f"{base}/api/v1/catalogue/items?page=1&page_size=1"))[0] == 200
    )


def export_release(revision: str, destination: Path) -> None:
    destination.mkdir()
    archive = destination / "release.tar"
    with archive.open("wb") as stream:
        result = subprocess.run(
            ["git", "archive", "--format=tar", revision], cwd=ROOT, stdout=stream, check=False
        )
    if result.returncode:
        raise AssertionError(f"cannot export release {revision}")
    command(["tar", "-xf", str(archive), "-C", str(destination)])
    archive.unlink()


def build_release(revision: str, context: Path, tag: str) -> str:
    command(
        [
            "docker",
            "build",
            "--label",
            f"org.opencontainers.image.revision={revision}",
            "--tag",
            tag,
            "--file",
            "infra/docker/backend.Dockerfile",
            ".",
        ],
        cwd=context,
    )
    inspected = command(
        [
            "docker",
            "image",
            "inspect",
            tag,
            "--format",
            '{{.Id}} {{index .Config.Labels "org.opencontainers.image.revision"}}',
        ]
    ).stdout.strip()
    image_id, label = inspected.split()
    assert label == revision and image_id.startswith("sha256:")
    return image_id


def worker_status(env: dict[str, str]) -> str:
    result = compose(
        "exec",
        "-T",
        "backend",
        "uv",
        "run",
        "python",
        "-m",
        "scale_model_collection.worker_ops",
        "availability",
        env=env,
        check=False,
    )
    payload = json.loads(result.stdout)
    return str(payload["status"])


def wait_worker_available(env: dict[str, str]) -> None:
    """Wait for the P7.10 heartbeat row after the container becomes healthy."""

    for _ in range(20):
        if worker_status(env) == "available":
            return
        time.sleep(0.5)
    logs = compose("logs", "--tail", "80", "worker", env=env, check=False)
    raise AssertionError(f"worker did not become available: {logs.stdout[-2000:]}")


def schema_revision(env: dict[str, str]) -> str:
    """Read the isolated database revision through the selected release image."""

    result = compose(
        "run",
        "--rm",
        "--no-deps",
        "backend",
        "uv",
        "run",
        "alembic",
        "current",
        env=env,
    )
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if not lines:
        raise AssertionError("isolated database did not report an Alembic revision")
    return lines[-1].split()[0]


def main() -> None:
    started = time.monotonic()
    candidate = command(["git", "rev-parse", "HEAD"]).stdout.strip()
    previous_ref = os.environ.get("SMC_P718_PREVIOUS_RELEASE", "HEAD^")
    previous = command(["git", "rev-parse", f"{previous_ref}^{{commit}}"]).stdout.strip()
    if command(["git", "status", "--porcelain"]).stdout:
        raise AssertionError("P7.18 rehearsal requires a clean committed candidate")
    if previous == candidate:
        raise AssertionError("previous and candidate release must differ")

    evidence: dict[str, object] = {
        "candidate_release": candidate,
        "previous_release": previous,
        "production_claim": False,
        "started_at": datetime.now(UTC).isoformat(),
    }
    with tempfile.TemporaryDirectory(prefix="smc-p718-") as directory:
        temporary = Path(directory)
        previous_context = temporary / "previous"
        candidate_context = temporary / "candidate"
        export_release(previous, previous_context)
        export_release(candidate, candidate_context)
        previous_tag = f"omaverstas-backend:p718-{previous[:12]}"
        candidate_tag = f"omaverstas-backend:p718-{candidate[:12]}"
        build_started = time.monotonic()
        previous_id = build_release(previous, previous_context, previous_tag)
        candidate_id = build_release(candidate, candidate_context, candidate_tag)
        evidence["immutable_build_seconds"] = round(time.monotonic() - build_started, 3)
        evidence["release_provenance"] = "pass"

        cert = temporary / "fullchain.pem"
        key = temporary / "privkey.pem"
        command(
            [
                "openssl",
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-days",
                "1",
                "-subj",
                "/CN=omaverstas.com",
                "-addext",
                "subjectAltName=DNS:omaverstas.com,DNS:www.omaverstas.com",
                "-keyout",
                str(key),
                "-out",
                str(cert),
            ]
        )
        key.chmod(0o600)
        base_env = {
            **os.environ,
            "SMC_AUTOMATION_BACKEND_PORT": BACKEND_PORT,
            "SMC_AUTOMATION_POSTGRES_DB": "smc_p718_test",
            "SMC_AUTOMATION_POSTGRES_PORT": "25438",
            "SMC_AUTOMATION_GARAGE_PORT": "23908",
            "SMC_AUTOMATION_MAILPIT_SMTP_PORT": "21038",
            "SMC_AUTOMATION_MAILPIT_UI_PORT": "28038",
            "SMC_AUTOMATION_PUBLIC_APP_URL": f"http://127.0.0.1:{BACKEND_PORT}",
            "SMC_HEALTH_TEST_CERT_DIR": directory,
            "SMC_HEALTH_TEST_HTTPS_PORT": HTTPS_PORT,
            "SMC_HEALTH_TEST_HTTP_PORT": "28088",
            "SMC_P718_BACKEND_IMAGE": previous_tag,
        }
        base = f"http://127.0.0.1:{BACKEND_PORT}"
        try:
            first_started = time.monotonic()
            compose("build", "edge", env=base_env)
            compose("up", "--detach", "--wait", "postgres", "garage", "mailpit", env=base_env)
            compose(
                "run",
                "--rm",
                "--no-deps",
                "backend",
                "uv",
                "run",
                "alembic",
                "upgrade",
                "head",
                env=base_env,
            )
            compose(
                "up",
                "--detach",
                "--wait",
                "--no-build",
                "backend",
                "worker",
                "edge",
                env=base_env,
            )
            wait_status(f"{base}/health/ready")
            opener = create_smoke_identity(base, env=base_env)
            wait_worker_available(base_env)
            smoke_email = temporary / "smoke-email"
            smoke_password = temporary / "smoke-password"
            smoke_email.write_text("p718-release-smoke@example.com\n", encoding="utf-8")
            smoke_password.write_text("isolated p718 release smoke password\n", encoding="utf-8")
            smoke_email.chmod(0o600)
            smoke_password.chmod(0o600)
            command(
                [
                    "python3",
                    "scripts/p7_18_bounded_smoke.py",
                    "--base-url",
                    base,
                    "--email-file",
                    str(smoke_email),
                    "--password-file",
                    str(smoke_password),
                    "--allow-loopback-http",
                ]
            )
            evidence["first_deploy"] = "pass"
            evidence["first_deploy_seconds"] = round(time.monotonic() - first_started, 3)

            candidate_env = {**base_env, "SMC_P718_BACKEND_IMAGE": candidate_tag}
            failure = compose(
                "run",
                "--rm",
                "--no-deps",
                "backend",
                "python",
                "-c",
                "raise SystemExit(42)",
                env=candidate_env,
                check=False,
            )
            assert failure.returncode != 0
            assert http_status(f"{base}/health/ready") == 200
            evidence["candidate_startup_failure"] = "blocked_previous_release_retained"

            schema_before = schema_revision(base_env)
            compose("stop", "worker", env=base_env)
            compose(
                "run",
                "--rm",
                "--no-deps",
                "backend",
                "uv",
                "run",
                "alembic",
                "upgrade",
                "head",
                env=candidate_env,
            )
            schema_after = schema_revision(candidate_env)
            evidence["candidate_migration"] = f"pass_{schema_before}_to_{schema_after}"

            deploy_started = time.monotonic()
            compose(
                "up",
                "--detach",
                "--wait",
                "--no-build",
                "--force-recreate",
                "backend",
                "worker",
                env=candidate_env,
            )
            wait_status(f"{base}/health/ready")
            wait_worker_available(candidate_env)
            existing_smoke(base, opener)
            evidence["normal_code_deploy"] = "pass"
            evidence["normal_deploy_seconds"] = round(time.monotonic() - deploy_started, 3)

            # Readiness passes, but an intentionally impossible functional expectation fails.
            assert http_status(f"{base}/api/v1/p718-intentional-smoke-failure") == 404
            evidence["functional_smoke_failure"] = "blocked_commit"

            compose("stop", "worker", env=candidate_env)
            time.sleep(7)
            assert worker_status(candidate_env) == "unavailable"
            evidence["worker_failure"] = "blocked_commit"

            rollback_started = time.monotonic()
            compose("stop", "backend", "worker", env=candidate_env)
            compose(
                "run",
                "--rm",
                "--no-deps",
                "backend",
                "uv",
                "run",
                "alembic",
                "downgrade",
                schema_before,
                env=candidate_env,
            )
            rolled_back_schema = schema_revision(base_env)
            assert rolled_back_schema == schema_before
            evidence["schema_rollback"] = f"pass_{schema_after}_to_{rolled_back_schema}"
            compose(
                "up",
                "--detach",
                "--wait",
                "--no-build",
                "--force-recreate",
                "backend",
                "worker",
                env=base_env,
            )
            wait_status(f"{base}/health/ready")
            wait_worker_available(base_env)
            existing_smoke(base, opener)
            evidence["code_rollback"] = "pass_previous_release_restored"
            evidence["code_rollback_seconds"] = round(time.monotonic() - rollback_started, 3)

            bad_edge = command(
                [
                    "docker",
                    "run",
                    "--rm",
                    "--env",
                    "SMC_EDGE_CANONICAL_HOST=localhost",
                    "--env",
                    "SMC_EDGE_ALIAS_HOST=www.omaverstas.com",
                    "scale-model-collection-edge:health-test",
                ],
                check=False,
            )
            assert bad_edge.returncode != 0
            assert http_status(f"{base}/health/ready") == 200
            evidence["edge_failure"] = "candidate_rejected_previous_edge_retained"

            record_input = temporary / "record-input.json"
            record_output = temporary / "records" / f"{candidate}.json"
            record_output.parent.mkdir(mode=0o700)
            record_input.write_text(
                json.dumps(
                    {
                        "release": candidate,
                        "previous_release": previous,
                        "backend_image": f"offline.invalid/backend@{candidate_id}",
                        "edge_image": f"offline.invalid/edge@sha256:{'3' * 64}",
                        "schema_before": schema_before,
                        "schema_after": schema_after,
                        "backup_reference": "offline-p7.13-simulation",
                        "migration_risk": "REVERSIBLE",
                        "readiness": "pass",
                        "worker": "pass",
                        "smoke": "failed_then_rollback_pass",
                        "outcome": "rolled_back",
                        "started_at": evidence["started_at"],
                        "finished_at": datetime.now(UTC).isoformat(),
                    }
                ),
                encoding="utf-8",
            )
            compose(
                "run",
                "--rm",
                "--no-deps",
                "backend",
                "uv",
                "run",
                "python",
                "-m",
                "scale_model_collection.release_ops",
                "decision",
                "--failure",
                "smoke",
                env=candidate_env,
            )
            compose(
                "run",
                "--rm",
                "--no-deps",
                "--user",
                evidence_container_user(),
                "--volume",
                f"{temporary}:/evidence",
                "backend",
                "/app/.venv/bin/python",
                "-m",
                "scale_model_collection.release_ops",
                "record",
                "--input",
                "/evidence/record-input.json",
                "--output",
                f"/evidence/records/{candidate}.json",
                env=candidate_env,
            )
            assert record_output.stat().st_mode & 0o777 == 0o600
            evidence["protected_deployment_record"] = "pass"
            evidence["persistent_data_after_rollback"] = "pass"
            evidence["previous_image_id"] = previous_id
            evidence["candidate_image_id"] = candidate_id
        finally:
            compose("down", "--volumes", "--remove-orphans", env=base_env, check=False)
            command(["docker", "image", "rm", "--force", previous_tag, candidate_tag], check=False)

    evidence["total_seconds"] = round(time.monotonic() - started, 3)
    evidence["finished_at"] = datetime.now(UTC).isoformat()
    artifact = ROOT / ".artifacts" / "p7_18_deployment_rollback_smoke.json"
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(evidence, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
