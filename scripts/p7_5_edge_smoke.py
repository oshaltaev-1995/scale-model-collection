"""Offline HTTPS/proxy smoke against disposable edge-only containers."""

import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPOSE = ["docker", "compose", "-f", "compose.edge-test.yaml"]
HTTP_PORT = "18080"
HTTPS_PORT = "18443"


def run(args: list[str], *, env: dict[str, str], input_bytes: bytes | None = None) -> str:
    result = subprocess.run(  # noqa: S603 - fixed Docker/OpenSSL commands and controlled args
        args,
        cwd=ROOT,
        env=env,
        input=input_bytes,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        raise AssertionError(
            f"command failed ({result.returncode}): {args[:3]}\n{result.stderr.decode(errors='replace')}"
        )
    return result.stdout.decode(errors="replace")


def request(
    path: str,
    *,
    env: dict[str, str],
    cert: Path,
    host: str = "omaverstas.com",
    secure: bool = True,
    method: str = "GET",
    headers: list[str] | None = None,
    body: bytes | None = None,
) -> tuple[int, dict[str, str], bytes]:
    port = HTTPS_PORT if secure else HTTP_PORT
    scheme = "https" if secure else "http"
    args = [
        "curl",
        "--noproxy",
        "*",
        "--http1.1",
        "--silent",
        "--show-error",
        "--max-time",
        "15",
        "--dump-header",
        "-",
        "--resolve",
        f"{host}:{port}:127.0.0.1",
    ]
    if secure:
        args.extend(["--cacert", str(cert)])
    if method == "HEAD":
        args.append("--head")
    for header in headers or []:
        args.extend(["--header", header])
    if body is not None:
        args.extend(["--request", "POST", "--header", "Expect:", "--data-binary", "@-"])
    args.append(f"{scheme}://{host}:{port}{path}")
    result = subprocess.run(  # noqa: S603 - fixed curl command and controlled fixture inputs
        args, cwd=ROOT, env=env, input=body, capture_output=True, check=False
    )
    if result.returncode:
        raise AssertionError(f"curl failed: {result.stderr.decode(errors='replace')}")
    raw_headers, response_body = result.stdout.split(b"\r\n\r\n", 1)
    if method == "HEAD":
        # curl --head prints the response headers as its normal output as well
        # as through --dump-header. They are not an HTTP response body.
        response_body = b""
    lines = raw_headers.decode("latin1").split("\r\n")
    status = int(lines[0].split()[1])
    response_headers = {
        key.lower(): value.strip()
        for line in lines[1:]
        if ":" in line
        for key, value in [line.split(":", 1)]
    }
    return status, response_headers, response_body


def check(condition: bool, description: str) -> None:
    if not condition:
        raise AssertionError(description)
    print(f"PASS {description}")


def smoke(env: dict[str, str], cert: Path) -> None:
    english_title = "<title>OMA VERSTAS — Scale Model Car Catalogue</title>".encode()
    russian_title = "<title>OMA VERSTAS — Каталог масштабных моделей автомобилей</title>".encode()

    status, headers, _ = request("/en/feed?x=1", env=env, cert=cert, secure=False)
    check(
        status == 308 and headers.get("location") == "https://omaverstas.com/en/feed?x=1",
        "HTTP canonical redirect preserves path/query",
    )
    check("strict-transport-security" not in headers, "plaintext HTTP has no HSTS")
    status, headers, _ = request(
        "/ru/?x=1", env=env, cert=cert, secure=False, host="www.omaverstas.com"
    )
    check(
        status == 308 and headers.get("location") == "https://omaverstas.com/ru/?x=1",
        "HTTP www redirects directly to apex",
    )

    status, headers, body = request("/", env=env, cert=cert)
    check(status == 200, "HTTPS serves the locale root")
    check(
        russian_title in body,
        "locale root uses the crawler-visible Russian product title",
    )
    check(
        b'<script src="/locale-root.js" defer></script>' in body,
        "locale root loads its bootstrap from same-origin JavaScript",
    )
    check(b"<script>" not in body, "locale root contains no inline script")
    root_csp = headers.get("content-security-policy", "")
    check(b'rel="icon" href="/favicon.ico"' in body, "root links the current favicon")
    status, _, body = request("/favicon.ico", env=env, cert=cert)
    check(status == 200 and body.startswith(b"\x00\x00\x01\x00"), "root favicon is a valid ICO")
    status, _, body = request("/robots.txt", env=env, cert=cert)
    check(
        status == 200 and b"Sitemap: https://omaverstas.com/sitemap.xml" in body,
        "robots.txt points crawlers to the public sitemap",
    )
    private_headers = [
        "Cookie: language=ru",
        "Referer: https://omaverstas.com/en/account",
    ]
    status, headers, body = request(
        "/sitemap.xml?extra=omit", env=env, cert=cert, headers=private_headers
    )
    check(
        status == 200 and "xml" in headers.get("content-type", "") and b"<urlset" in body,
        "public sitemap is reachable as XML",
    )
    for locale in ("en", "ru"):
        status, _, body = request(
            f"/{locale}/contacts?extra=omit", env=env, cert=cert, headers=private_headers
        )
        check(
            status == 200 and b"<title>Public contact page</title>" in body,
            f"{locale} public metadata appears before JavaScript without private request data",
        )
        status, headers, _ = request(f"/{locale}/demo", env=env, cert=cert)
        check(
            status == 301 and headers.get("location") == f"https://omaverstas.com/{locale}/",
            f"old {locale} demo link permanently redirects to its homepage",
        )
        status, _, body = request(f"/{locale}/catalogue", env=env, cert=cert)
        canonical = f'<link rel="canonical" href="https://omaverstas.com/{locale}/catalogue"'
        check(
            status == 200 and canonical.encode() in body,
            f"{locale} catalogue has its own canonical URL",
        )
    check("script-src 'self'" in root_csp, "locale root retains the production script CSP")
    script_csp = next(
        (
            directive.strip()
            for directive in root_csp.split(";")
            if directive.strip().startswith("script-src ")
        ),
        "",
    )
    check("'unsafe-inline'" not in script_csp, "locale root CSP does not allow inline scripts")
    status, headers, body = request("/locale-root.js", env=env, cert=cert)
    check(status == 200, "same-origin locale bootstrap is served")
    check(
        headers.get("content-type", "").startswith(("application/javascript", "text/javascript")),
        "locale bootstrap has a JavaScript content type",
    )
    check(b"/api/v1/auth/me" in body, "locale bootstrap preserves account preference lookup")

    status, headers, body = request("/en/", env=env, cert=cert)
    check(status == 200 and b"<html" in body.lower(), "HTTPS serves Angular EN")
    check(
        english_title in body,
        "English shell uses the crawler-visible product title",
    )
    check(
        headers.get("strict-transport-security") == "max-age=86400",
        "HTTPS HSTS is conservative",
    )
    check(
        headers.get("referrer-policy") == "no-referrer",
        "global no-referrer protects ShareLinks",
    )
    check(headers.get("x-content-type-options") == "nosniff", "nosniff is present")
    check(headers.get("x-frame-options") == "DENY", "framing policy is present")
    content_security_policy = headers.get("content-security-policy", "")
    for directive in (
        "default-src 'self'",
        "base-uri 'self'",
        "object-src 'none'",
        "frame-ancestors 'none'",
        "form-action 'self'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob: https://storage.yandexcloud.net",
        "connect-src 'self' https://storage.yandexcloud.net",
    ):
        check(directive in content_security_policy, f"CSP contains {directive}")
    check("unsafe-eval" not in content_security_policy, "CSP forbids unsafe-eval")
    directives = {
        parts[0]: set(parts[1:])
        for part in content_security_policy.split(";")
        if (parts := part.split())
    }
    check(
        directives.get("script-src") == {"'self'", "https://www.googletagmanager.com"}
        and directives.get("connect-src")
        == {
            "'self'",
            "https://storage.yandexcloud.net",
            "https://www.google-analytics.com",
            "https://region1.google-analytics.com",
        },
        "Only the production tag, the two analytics collectors and storage are allowed",
    )
    check(
        "*" not in content_security_policy
        and all(
            {origin for origin in values if origin.startswith("https:")}
            == ({"https://storage.yandexcloud.net"} if key == "img-src" else set())
            for key, values in directives.items()
            if key not in {"script-src", "connect-src"}
        ),
        "CSP does not allow wildcards or unrelated HTTPS origins",
    )
    check(
        headers.get("permissions-policy")
        == "camera=(), geolocation=(), microphone=(), payment=(), usb=()",
        "unused browser capabilities are disabled",
    )
    check(
        "immutable" not in headers.get("cache-control", ""),
        "Angular shell is not immutable",
    )
    status, _, body = request("/ru/", env=env, cert=cert)
    check(status == 200 and b"<html" in body.lower(), "HTTPS serves Angular RU")
    check(
        russian_title in body,
        "Russian shell uses the crawler-visible product title",
    )
    for apps_path in ("/ru/apps", "/en/apps"):
        status, headers, _ = request(apps_path, env=env, cert=cert)
        check(status == 301, f"{apps_path} receives a canonical directory redirect")
        check(
            headers.get("location") == f"https://omaverstas.com{apps_path}/",
            f"{apps_path} redirect omits the internal edge port",
        )
    obsolete_tls = subprocess.run(  # noqa: S603 - fixed curl command
        [  # noqa: S607 - curl is a required local verification prerequisite
            "curl",
            "--noproxy",
            "*",
            "--silent",
            "--show-error",
            "--max-time",
            "10",
            "--tls-max",
            "1.1",
            "--resolve",
            f"omaverstas.com:{HTTPS_PORT}:127.0.0.1",
            "--cacert",
            str(cert),
            "-o",
            os.devnull,
            f"https://omaverstas.com:{HTTPS_PORT}/en/",
        ],
        cwd=ROOT,
        env=env,
        capture_output=True,
        check=False,
    )
    check(obsolete_tls.returncode != 0, "TLS 1.1 is unavailable")

    status, _, body = request("/ru/notifications", env=env, cert=cert)
    check(
        status == 200 and b"<html" in body.lower(),
        "localized SPA history fallback works",
    )
    status, _, body = request("/en/s/fake-sensitive-share-token", env=env, cert=cert)
    check(
        status == 200 and b"<html" in body.lower(),
        "ShareLink SPA route remains available",
    )

    check(
        b'content="noindex"' in body and b'rel="canonical"' not in body,
        "private SPA shell is excluded from search",
    )
    status, headers, body = request("/api/v1/auth/me", env=env, cert=cert)
    probe = json.loads(body)
    check(
        status == 200 and probe["scheme"] == "https",
        "same-origin API reaches trusted Uvicorn",
    )
    check(
        headers.get("cache-control") == "no-store",
        "API responses cannot be publicly cached",
    )
    check(
        headers.get("strict-transport-security") == "max-age=86400",
        "API retains HTTPS security headers",
    )
    check(probe["host"] == "omaverstas.com", "backend receives canonical Host")

    for health_path in ("/health/live", "/health/ready"):
        status, headers, body = request(
            health_path,
            env=env,
            cert=cert,
            method="HEAD",
        )
        check(status == 200, f"HEAD {health_path} preserves healthy GET status")
        check(body == b"", f"HEAD {health_path} returns no body")
        check(
            headers.get("x-probe-method") == "GET",
            f"HEAD {health_path} uses authoritative upstream GET semantics",
        )
        check(
            headers.get("cache-control") == "no-store",
            f"HEAD {health_path} remains non-cacheable",
        )
    status, headers, body = request(
        "/api/v1/auth/me",
        env=env,
        cert=cert,
        method="HEAD",
    )
    check(status == 405, "HEAD rewrite remains scoped away from API routes")
    check(body == b"", "non-health HEAD response also has no body")
    check(headers.get("x-probe-method") == "HEAD", "API upstream still receives HEAD")
    status, _, _ = request("/api", env=env, cert=cert)
    check(status == 404, "bare API path is not swallowed by SPA fallback")

    status, headers, _ = request("/en/?a=1", env=env, cert=cert, host="www.omaverstas.com")
    check(
        status == 308 and headers.get("location") == "https://omaverstas.com/en/?a=1",
        "www redirects to apex",
    )
    status, _, _ = request("/en/", env=env, cert=cert, headers=["Host: attacker.invalid"])
    check(status == 421, "unexpected Host is rejected")

    status, _, body = request(
        "/api/v1/auth/me",
        env=env,
        cert=cert,
        headers=[
            "X-Forwarded-For: 198.51.100.77",
            "X-Real-IP: 198.51.100.78",
            "Forwarded: for=198.51.100.79;proto=http",
            "X-Forwarded-Proto: http",
        ],
    )
    spoof_probe = json.loads(body)
    check(
        status == 200 and spoof_probe["client"] == spoof_probe["forwarded_for"],
        "Uvicorn uses the edge-derived client IP",
    )
    check(
        spoof_probe["client"] not in {"198.51.100.77", "198.51.100.78", "198.51.100.79"},
        "spoofed address is discarded",
    )
    check(
        spoof_probe["forwarded"] is None and spoof_probe["forwarded_proto"] == "https",
        "spoofed forwarding scheme/chain is discarded",
    )

    asset = (
        run(
            COMPOSE
            + [
                "exec",
                "-T",
                "edge",
                "sh",
                "-c",
                "ls /usr/share/nginx/html/en/main-*.js",
            ],
            env=env,
        )
        .strip()
        .splitlines()[0]
        .rsplit("/", 1)[-1]
    )
    check(
        asset.startswith("main-") and asset.endswith(".js"),
        "localized hashed build artifact exists",
    )
    status, headers, _ = request(
        f"/en/{asset}", env=env, cert=cert, headers=["Accept-Encoding: gzip"]
    )
    check(
        status == 200 and "immutable" in headers.get("cache-control", ""),
        "hashed JavaScript is immutable",
    )
    check(
        headers.get("strict-transport-security") == "max-age=86400",
        "hashed assets retain HTTPS security headers",
    )
    check(headers.get("content-encoding") == "gzip", "textual static assets use gzip")
    status, _, _ = request("/en/missing-asset.js", env=env, cert=cert)
    check(status == 404, "missing static asset does not receive SPA HTML")
    status, headers, _ = request(
        "/en/favicon-32x32.png", env=env, cert=cert, headers=["Accept-Encoding: gzip"]
    )
    check(
        status == 200 and "immutable" not in headers.get("cache-control", ""),
        "unhashed asset uses bounded cache",
    )
    check("content-encoding" not in headers, "image is not recompressed")

    status, _, body = request(
        "/api/v1/auth/login", env=env, cert=cert, body=b"x" * (2 * 1024 * 1024 - 32)
    )
    check(
        status == 200 and json.loads(body)["body_bytes"] == 2 * 1024 * 1024 - 32,
        "near-limit API request passes edge",
    )
    status, _, _ = request(
        "/api/v1/auth/login", env=env, cert=cert, body=b"x" * (2 * 1024 * 1024 + 1)
    )
    check(status == 413, "oversized API request is rejected at edge")

    request("/api/v1/shared/fake-sensitive-api-token", env=env, cert=cert)
    request("/en/reset-password?token=fake-sensitive-reset-token", env=env, cert=cert)
    logs = run(COMPOSE + ["logs", "--no-color", "edge", "backend"], env=env)
    check("fake-sensitive-share-token" not in logs, "ShareLink token absent from logs")
    check("fake-sensitive-api-token" not in logs, "shared API token absent from logs")
    check("fake-sensitive-reset-token" not in logs, "reset query token absent from logs")
    check("198.51.100.77" not in logs, "spoofed forwarding header absent from logs")
    for line in logs.splitlines():
        marker = line.find('{"time":')
        if marker >= 0:
            entry = json.loads(line[marker:])
            if entry["path"] == "/api/v1/auth/me":
                check(
                    entry["client"] == spoof_probe["client"],
                    "edge log and backend agree on client IP",
                )
                check(
                    entry["request_id"] == "00000000-0000-4000-8000-000000000001",
                    "edge retains the backend request ID",
                )
                break
    else:
        raise AssertionError("safe API access-log entry missing")


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="smc-p7-5-edge-") as directory:
        cert_directory = Path(directory)
        cert = cert_directory / "fullchain.pem"
        key = cert_directory / "privkey.pem"
        env = dict(os.environ)
        env["SMC_EDGE_TEST_CERT_DIR"] = directory
        env["SMC_EDGE_TEST_HTTP_PORT"] = HTTP_PORT
        env["SMC_EDGE_TEST_HTTPS_PORT"] = HTTPS_PORT
        run(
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
            env=env,
        )
        key.chmod(0o600)
        try:
            run(COMPOSE + ["up", "--build", "--detach", "--wait"], env=env)
            run(COMPOSE + ["exec", "-T", "edge", "nginx", "-t"], env=env)
            unsafe_start = subprocess.run(  # noqa: S603 - fixed isolated Compose command
                COMPOSE
                + [
                    "run",
                    "--rm",
                    "--no-deps",
                    "-e",
                    "SMC_EDGE_CANONICAL_HOST=localhost",
                    "edge",
                ],
                cwd=ROOT,
                env=env,
                capture_output=True,
                timeout=20,
                check=False,
            )
            check(
                unsafe_start.returncode != 0,
                "edge refuses local/unsafe hostname startup",
            )
            time.sleep(1)
            smoke(env, cert)
            if env.get("SMC_EDGE_BROWSER_SMOKE") == "1":
                run(["node", "scripts/p7_5_edge_browser_smoke.cjs"], env=env)
                print("PASS bounded Playwright browser smoke through HTTPS edge")
        except Exception:
            print(run(COMPOSE + ["ps"], env=env))
            print(run(COMPOSE + ["logs", "--no-color", "edge", "backend"], env=env))
            raise
        finally:
            # No -v: the edge fixture has no persistent volume, and cleanup never
            # targets local/manual or automation infrastructure.
            run(COMPOSE + ["down"], env=env)


if __name__ == "__main__":
    main()
