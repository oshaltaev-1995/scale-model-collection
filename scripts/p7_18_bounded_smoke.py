#!/usr/bin/env python3
"""Read-only authenticated deployment smoke using file-backed synthetic credentials."""

from __future__ import annotations

import argparse
import json
import ssl
import sys
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPCookieProcessor, HTTPSHandler, Request, build_opener


class SmokeError(RuntimeError):
    """A bounded deployment-smoke failure."""


def _credential(path: Path) -> str:
    try:
        if not path.is_absolute() or not path.is_file():
            raise SmokeError("credential file must be an existing absolute regular file")
        value = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SmokeError("credential file is unavailable") from exc
    if value.endswith("\r\n"):
        value = value[:-2]
    elif value.endswith("\n"):
        value = value[:-1]
    if not value:
        raise SmokeError("credential file is empty")
    return value


def run_smoke(
    *,
    base_url: str,
    email_file: Path,
    password_file: Path,
    ca_file: Path | None,
    allow_loopback_http: bool,
) -> dict[str, str]:
    parsed = urlsplit(base_url)
    if (
        parsed.query
        or parsed.fragment
        or parsed.username
        or parsed.password
        or parsed.path not in {"", "/"}
    ):
        raise SmokeError("base URL must be an origin without credentials, path, query, or fragment")
    loopback = parsed.hostname in {"127.0.0.1", "::1", "localhost"}
    if parsed.scheme != "https" and not (
        allow_loopback_http and parsed.scheme == "http" and loopback
    ):
        raise SmokeError("smoke requires HTTPS; only explicit loopback rehearsal may use HTTP")
    email = _credential(email_file)
    password = _credential(password_file)
    context = ssl.create_default_context(cafile=str(ca_file) if ca_file else None)
    cookies = CookieJar()
    opener = build_opener(HTTPCookieProcessor(cookies), HTTPSHandler(context=context))

    def request(
        path: str, *, data: bytes | None = None, headers: dict[str, str] | None = None
    ) -> int:
        try:
            with opener.open(
                Request(  # noqa: S310 - scheme and origin are validated above
                    base_url.rstrip("/") + path, data=data, headers=headers or {}
                ),
                timeout=10,
            ) as response:
                response.read()
                return response.status
        except HTTPError as exc:
            exc.read()
            return exc.code
        except URLError as exc:
            raise SmokeError("deployment endpoint is unavailable") from exc

    if request("/health/ready") != 200:
        raise SmokeError("API readiness failed")
    if request("/api/v1/auth/csrf") != 200:
        raise SmokeError("CSRF bootstrap failed")
    csrf = next((cookie.value for cookie in cookies if cookie.name == "XSRF-TOKEN"), None)
    if csrf is None:
        raise SmokeError("CSRF cookie is absent")
    body = json.dumps({"email": email, "password": password}).encode()
    headers = {
        "Content-Type": "application/json",
        "Origin": base_url.rstrip("/"),
        "X-XSRF-TOKEN": csrf,
    }
    if request("/api/v1/auth/login", data=body, headers=headers) != 200:
        raise SmokeError("synthetic smoke login failed")
    if request("/api/v1/collections") != 200:
        raise SmokeError("authenticated collection read failed")
    if request("/api/v1/catalogue/items?page=1&page_size=1") != 200:
        raise SmokeError("catalogue read failed")
    return {"status": "pass", "readiness": "pass", "collection": "pass", "catalogue": "pass"}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--email-file", required=True, type=Path)
    parser.add_argument("--password-file", required=True, type=Path)
    parser.add_argument("--ca-file", type=Path)
    parser.add_argument("--allow-loopback-http", action="store_true")
    arguments = parser.parse_args(argv)
    try:
        print(json.dumps(run_smoke(**vars(arguments)), sort_keys=True))
    except SmokeError as exc:
        print(f"deployment smoke failed: {exc}", file=sys.stderr)
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
