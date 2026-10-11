"""Isolated actual-API/PostgreSQL/HTTPS-edge health failure and recovery proof."""

# ruff: noqa: S101, S603, S607 - fixed local commands and fail-fast isolated assertions

import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECT = "smc-p7-11-health-test"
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
BACKEND_PORT = "28100"
HTTPS_PORT = "28443"


def run(
    *arguments: str, env: dict[str, str], check: bool = True
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        [*COMPOSE, *arguments], cwd=ROOT, env=env, text=True, capture_output=True, check=False
    )
    if check and result.returncode:
        raise AssertionError(f"compose command failed: {result.stderr}")
    return result


def request(
    url: str,
    *,
    cert: Path | None = None,
    method: str = "GET",
    headers: tuple[str, ...] = (),
    allow_transport_failure: bool = False,
) -> tuple[int, dict[str, str], str, float]:
    command = ["curl", "--silent", "--show-error", "--max-time", "5", "--dump-header", "-"]
    if method == "HEAD":
        command.append("--head")
    if cert is not None:
        command.extend(
            [
                "--cacert",
                str(cert),
                "--resolve",
                f"omaverstas.com:{HTTPS_PORT}:127.0.0.1",
            ]
        )
    for header in headers:
        command.extend(["--header", header])
    started = time.monotonic()
    result = subprocess.run([*command, url], capture_output=True, text=True, check=False)
    elapsed = time.monotonic() - started
    if result.returncode:
        if allow_transport_failure:
            return 0, {}, "", elapsed
        raise AssertionError(result.stderr)
    raw_headers, body = result.stdout.split("\n\n", 1)
    if method == "HEAD":
        # curl --head repeats headers in normal output when --dump-header is
        # also active; the wire-level HEAD response still has no body.
        body = ""
    lines = raw_headers.splitlines()
    headers = {
        key.lower(): value.strip()
        for line in lines[1:]
        if ":" in line
        for key, value in [line.split(":", 1)]
    }
    return int(lines[0].split()[1]), headers, body, elapsed


def wait_ready(url: str, expected: int, *, cert: Path | None = None) -> None:
    for _ in range(30):
        try:
            if request(url, cert=cert)[0] == expected:
                return
        except AssertionError:
            pass
        except ValueError:
            pass
        time.sleep(0.5)
    raise AssertionError(f"timed out waiting for {expected}: {url}")


def main() -> None:
    evidence: dict[str, object] = {}
    with tempfile.TemporaryDirectory(prefix="smc-p7-11-cert-") as directory:
        cert_dir = Path(directory)
        cert = cert_dir / "fullchain.pem"
        key = cert_dir / "privkey.pem"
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
        env = {
            **os.environ,
            "SMC_AUTOMATION_BACKEND_PORT": BACKEND_PORT,
            "SMC_AUTOMATION_POSTGRES_PORT": "25432",
            "SMC_AUTOMATION_GARAGE_PORT": "23900",
            "SMC_AUTOMATION_MAILPIT_SMTP_PORT": "21025",
            "SMC_AUTOMATION_MAILPIT_UI_PORT": "28025",
            "SMC_HEALTH_TEST_CERT_DIR": directory,
            "SMC_HEALTH_TEST_HTTPS_PORT": HTTPS_PORT,
            "SMC_HEALTH_TEST_HTTP_PORT": "28080",
        }
        direct = f"http://127.0.0.1:{BACKEND_PORT}"
        edge = f"https://omaverstas.com:{HTTPS_PORT}"
        try:
            run("up", "--build", "--detach", "--wait", "postgres", "garage", env=env)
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
            run("up", "--build", "--detach", "--wait", "backend", "edge", env=env)
            live = request(f"{direct}/health/live")
            ready = request(f"{edge}/health/ready", cert=cert)
            assert live[0] == ready[0] == 200
            assert json.loads(live[2]) == {"status": "live"}
            assert json.loads(ready[2]) == {"status": "ready"}
            assert live[1].get("cache-control") == ready[1].get("cache-control") == "no-store"
            head_live = request(f"{edge}/health/live", cert=cert, method="HEAD")
            head_ready = request(f"{edge}/health/ready", cert=cert, method="HEAD")
            assert head_live[0] == head_ready[0] == 200
            assert head_live[2] == head_ready[2] == ""
            assert head_live[1].get("cache-control") == "no-store"
            assert head_ready[1].get("cache-control") == "no-store"
            correlation_id = "00000000-0000-4000-8000-000000000012"
            correlated = request(
                f"{edge}/api/v1/auth/me",
                cert=cert,
                headers=(f"X-Request-ID: {correlation_id}",),
            )
            assert correlated[0] == 401
            assert correlated[1].get("x-request-id") == correlation_id
            logs = run("logs", "--no-color", "edge", "backend", env=env).stdout
            edge_seen = backend_seen = False
            for line in logs.splitlines():
                marker = line.find("{")
                if marker < 0:
                    continue
                try:
                    entry = json.loads(line[marker:])
                except json.JSONDecodeError:
                    continue
                if entry.get("request_id") != correlation_id:
                    continue
                edge_seen |= entry.get("path") == "/api/v1/auth/me"
                backend_seen |= (
                    entry.get("event") == "http.request.completed"
                    and entry.get("route") == "/api/v1/auth/me"
                )
            assert edge_seen and backend_seen
            no_worker = run(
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
            assert no_worker.returncode == 1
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

            run("stop", "postgres", env=env)
            failed_ready = request(f"{direct}/health/ready")
            surviving_live = request(f"{direct}/health/live")
            edge_failed = request(f"{edge}/health/ready", cert=cert)
            edge_head_failed = request(f"{edge}/health/ready", cert=cert, method="HEAD")
            assert failed_ready[0] == edge_failed[0] == 503
            assert edge_head_failed[0] == 503
            assert edge_head_failed[2] == ""
            assert surviving_live[0] == 200
            assert failed_ready[3] < 3 and edge_failed[3] < 3
            assert json.loads(edge_failed[2]) == {"status": "not_ready"}
            assert edge_failed[1].get("cache-control") == "no-store"

            run("start", "postgres", env=env)
            wait_ready(f"{direct}/health/ready", 200)
            run("stop", "backend", env=env)
            upstream_down = request(f"{edge}/health/live", cert=cert, allow_transport_failure=True)
            assert upstream_down[0] in {0, 502, 503, 504}
            assert "app-root" not in upstream_down[2].lower()
            evidence = {
                "api_live": "pass",
                "api_ready": "pass",
                "edge_head_live": "pass",
                "edge_head_ready": "pass",
                "edge_head_ready_failure": "503",
                "db_outage_live": "pass",
                "db_outage_ready": "503",
                "db_outage_ready_seconds": round(failed_ready[3], 3),
                "edge_db_outage_seconds": round(edge_failed[3], 3),
                "db_recovery": "pass",
                "edge_failure_preserved": str(edge_failed[0]),
                "edge_request_correlation": "pass",
                "edge_upstream_down": str(upstream_down[0]),
                "worker_instance": "available",
                "worker_missing": "unavailable",
            }
        finally:
            run("down", "--volumes", "--remove-orphans", env=env, check=False)
    artifact = ROOT / ".artifacts" / "p7_11_health_smoke.json"
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(evidence, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
