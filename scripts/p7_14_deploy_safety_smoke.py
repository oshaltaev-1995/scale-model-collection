"""Offline P7.14 deploy-gate rehearsal against isolated PostgreSQL/API/worker/edge."""

# ruff: noqa: S101, S310, S603, S607 - fixed local targets/commands and fail-fast assertions

import json
import os
import subprocess
import tempfile
import time
from datetime import UTC, datetime, timedelta
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener, urlopen

ROOT = Path(__file__).resolve().parent.parent
PROJECT = f"smc-p7-14-deploy-test-{os.getpid()}"
COMPOSE = [
    "docker",
    "compose",
    "-p",
    PROJECT,
    "-f",
    "compose.automation.yaml",
    "-f",
    "compose.health-test.yaml",
]
BACKEND_PORT = "28140"
HTTPS_PORT = "28444"


def run(
    *arguments: str, env: dict[str, str], check: bool = True
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        [*COMPOSE, *arguments], cwd=ROOT, env=env, text=True, capture_output=True, check=False
    )
    if check and result.returncode:
        raise AssertionError(f"compose command failed: {result.stderr[-2000:]}")
    return result


def http(url: str) -> int:
    try:
        with urlopen(url, timeout=5) as response:  # noqa: S310 - fixed loopback target
            return response.status
    except HTTPError as exc:
        return exc.code


def wait_http(url: str, expected: int = 200) -> None:
    for _ in range(40):
        if http(url) == expected:
            return
        time.sleep(0.5)
    raise AssertionError(f"timed out waiting for {expected}: {url}")


def edge_status(path: str, *, cert: Path) -> int:
    result = subprocess.run(
        [
            "curl",
            "--silent",
            "--output",
            "/dev/null",
            "--write-out",
            "%{http_code}",
            "--max-time",
            "5",
            "--cacert",
            str(cert),
            "--resolve",
            f"omaverstas.com:{HTTPS_PORT}:127.0.0.1",
            f"https://omaverstas.com:{HTTPS_PORT}{path}",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    return int(result.stdout or 0)


def request_json(opener: object, request: Request) -> tuple[int, dict[str, object]]:
    try:
        response = opener.open(request, timeout=5)  # type: ignore[attr-defined]
    except HTTPError as exc:
        return exc.code, json.loads(exc.read())
    with response:
        return response.status, json.loads(response.read())


def authenticated_smoke(base: str, *, env: dict[str, str]) -> None:
    cookies = CookieJar()
    opener = build_opener(HTTPCookieProcessor(cookies))
    status, _ = request_json(opener, Request(f"{base}/api/v1/auth/csrf"))
    assert status == 200
    status, legal = request_json(opener, Request(f"{base}/api/v1/legal/configuration"))
    assert status == 200
    csrf = next(cookie.value for cookie in cookies if cookie.name == "XSRF-TOKEN")
    headers = {"Content-Type": "application/json", "Origin": base, "X-XSRF-TOKEN": csrf}
    register = Request(
        f"{base}/api/v1/auth/register",
        data=json.dumps(
            {
                "email": "deploy-smoke@example.com",
                "password": "isolated deploy smoke password",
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
    activation = run(
        "exec",
        "-T",
        "postgres",
        "psql",
        "-U",
        "smc_test",
        "-d",
        "smc_p714_test",
        "-v",
        "ON_ERROR_STOP=1",
        "-c",
        "UPDATE users SET status='active', email_verified_at=clock_timestamp() "
        "WHERE email='deploy-smoke@example.com'",
        env=env,
    )
    assert "UPDATE 1" in activation.stdout
    login = Request(
        f"{base}/api/v1/auth/login",
        data=json.dumps(
            {"email": "deploy-smoke@example.com", "password": "isolated deploy smoke password"}
        ).encode(),
        headers=headers,
        method="POST",
    )
    assert request_json(opener, login)[0] == 200
    assert request_json(opener, Request(f"{base}/api/v1/collections"))[0] == 200
    assert (
        request_json(opener, Request(f"{base}/api/v1/catalogue/items?page=1&page_size=1"))[0] == 200
    )


def main() -> None:
    evidence: dict[str, object] = {}
    with tempfile.TemporaryDirectory(prefix="smc-p7-14-") as directory:
        temporary = Path(directory)
        cert = temporary / "fullchain.pem"
        key = temporary / "privkey.pem"
        subprocess.run(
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
            ],
            capture_output=True,
            check=True,
        )
        key.chmod(0o600)
        backup = temporary / "backup.json"
        backup.write_text(
            json.dumps(
                {
                    "created_at": datetime.now(UTC).isoformat(),
                    "independent_off_host": False,
                    "status": "verified",
                    "verified": True,
                    "within_rpo": True,
                }
            ),
            encoding="utf-8",
        )
        env = {
            **os.environ,
            "SMC_AUTOMATION_BACKEND_PORT": BACKEND_PORT,
            "SMC_AUTOMATION_POSTGRES_DB": "smc_p714_test",
            "SMC_AUTOMATION_POSTGRES_PORT": "25434",
            "SMC_AUTOMATION_GARAGE_PORT": "23904",
            "SMC_AUTOMATION_MAILPIT_SMTP_PORT": "21029",
            "SMC_AUTOMATION_MAILPIT_UI_PORT": "28029",
            "SMC_AUTOMATION_PUBLIC_APP_URL": f"http://127.0.0.1:{BACKEND_PORT}",
            "SMC_HEALTH_TEST_CERT_DIR": directory,
            "SMC_HEALTH_TEST_HTTPS_PORT": HTTPS_PORT,
            "SMC_HEALTH_TEST_HTTP_PORT": "28084",
        }
        base = f"http://127.0.0.1:{BACKEND_PORT}"
        try:
            run("up", "--build", "--detach", "--wait", "postgres", "garage", "mailpit", env=env)
            # Previous-head -> current-head is the real current additive migration path.
            run(
                "run",
                "--rm",
                "--no-deps",
                "backend",
                "uv",
                "run",
                "alembic",
                "upgrade",
                "20261003_0040",
                env=env,
            )
            run(
                "exec",
                "-T",
                "postgres",
                "psql",
                "-U",
                "smc_test",
                "-d",
                "smc_p714_test",
                "-v",
                "ON_ERROR_STOP=1",
                "-c",
                "CREATE TABLE p714_preservation_fixture(value text NOT NULL); "
                "INSERT INTO p714_preservation_fixture VALUES ('preserved')",
                env=env,
            )
            run(
                "run",
                "--rm",
                "--no-deps",
                "backend",
                "uv",
                "run",
                "alembic",
                "upgrade",
                "head",
                env=env,
            )
            preserved = run(
                "exec",
                "-T",
                "postgres",
                "psql",
                "-At",
                "-U",
                "smc_test",
                "-d",
                "smc_p714_test",
                "-c",
                "SELECT count(*) FROM p714_preservation_fixture WHERE value='preserved'",
                env=env,
            )
            assert preserved.stdout.strip() == "1"

            # PostgreSQL transactional DDL failure must not publish partial schema.
            failed = run(
                "exec",
                "-T",
                "postgres",
                "psql",
                "-U",
                "smc_test",
                "-d",
                "smc_p714_test",
                "-v",
                "ON_ERROR_STOP=1",
                "-c",
                "BEGIN; CREATE TABLE p714_failure_fixture(id integer); SELECT 1/0; COMMIT;",
                env=env,
                check=False,
            )
            assert failed.returncode != 0
            absent = run(
                "exec",
                "-T",
                "postgres",
                "psql",
                "-At",
                "-U",
                "smc_test",
                "-d",
                "smc_p714_test",
                "-c",
                "SELECT to_regclass('public.p714_failure_fixture') IS NULL",
                env=env,
            )
            assert absent.stdout.strip() == "t"

            run("up", "--build", "--detach", "--wait", "backend", "worker", "edge", env=env)
            wait_http(f"{base}/health/ready")
            assert edge_status("/health/ready", cert=cert) == 200
            assert edge_status("/", cert=cert) == 200
            authenticated_smoke(base, env=env)
            worker = run(
                "exec",
                "-T",
                "worker",
                "uv",
                "run",
                "python",
                "-m",
                "scale_model_collection.worker_ops",
                "health",
                env=env,
            )
            assert json.loads(worker.stdout)["status"] == "available"

            # Candidate readiness failure blocks success; recovery restores readiness.
            run("stop", "postgres", env=env)
            assert http(f"{base}/health/ready") == 503
            run("start", "postgres", env=env)
            wait_http(f"{base}/health/ready")

            # An edge that cannot reach the candidate backend cannot commit the deployment.
            run("stop", "backend", env=env)
            assert edge_status("/health/ready", cert=cert) in {0, 502, 503, 504}
            run("up", "--detach", "--wait", "backend", env=env)
            wait_http(f"{base}/health/ready")
            assert edge_status("/health/ready", cert=cert) == 200

            # Worker replacement uses graceful stop before the new accepting heartbeat.
            stopped = run("stop", "-t", "15", "worker", env=env)
            assert stopped.returncode == 0
            run("up", "--detach", "--wait", "worker", env=env)
            worker = run(
                "exec",
                "-T",
                "worker",
                "uv",
                "run",
                "python",
                "-m",
                "scale_model_collection.worker_ops",
                "health",
                env=env,
            )
            assert json.loads(worker.stdout)["status"] == "available"

            stale_backup = json.loads(backup.read_text(encoding="utf-8"))
            stale_backup["created_at"] = (datetime.now(UTC) - timedelta(hours=2)).isoformat()
            backup.write_text(json.dumps(stale_backup), encoding="utf-8")
            evidence = {
                "additive_previous_head_upgrade": "pass",
                "api_readiness_gate": "pass",
                "authenticated_collection_smoke": "pass",
                "backup_failure_policy": "unit_pass",
                "edge_health": "pass",
                "edge_upstream_failure": "blocked",
                "graceful_worker_replacement": "pass",
                "migration_failure_transactional_rollback": "pass",
                "offline_backup_evidence": "simulation_only",
                "post_failure_recovery": "pass",
                "strict_production_ready": False,
                "worker_gate": "pass",
            }
        finally:
            run("down", "--volumes", "--remove-orphans", env=env, check=False)
    artifact = ROOT / ".artifacts" / "p7_14_deploy_safety_smoke.json"
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(evidence, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
