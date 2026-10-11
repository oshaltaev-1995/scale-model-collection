"""Low-noise tracked-tree guard against common committed secret artifacts.

This is a narrow CI tripwire, not a substitute for provider-side credential
monitoring or a professional full-history secret scan.
"""

# ruff: noqa: S607 - fixed local Git executable; no shell expansion

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_NAMES = {".env", ".env.production", ".env.staging", ".pgpass", "id_rsa", "id_ed25519"}
FORBIDDEN_SUFFIXES = {".pem", ".key", ".p12", ".pfx"}
SENSITIVE_PATTERNS = (
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH |ENCRYPTED )?PRIVATE KEY-----"),
    re.compile(rb"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(rb"\bxkeysib-[A-Za-z0-9_-]{20,}\b"),
)


def main() -> None:
    tracked = subprocess.run(
        ("git", "ls-files", "-z"), cwd=ROOT, capture_output=True, check=True
    ).stdout.split(b"\0")
    failures: list[str] = []
    for encoded in tracked:
        if not encoded:
            continue
        relative = Path(encoded.decode())
        path = ROOT / relative
        if not path.is_file():
            # `git ls-files` includes tracked paths deleted in the current change.
            continue
        if (
            relative.name in FORBIDDEN_NAMES
            or relative.suffix in FORBIDDEN_SUFFIXES
            or any(part in {"secrets", ".secrets"} for part in relative.parts)
        ):
            failures.append(f"forbidden tracked secret artifact: {relative}")
            continue
        content = path.read_bytes()
        if any(pattern.search(content) for pattern in SENSITIVE_PATTERNS):
            failures.append(f"secret-like credential pattern in tracked file: {relative}")
    if failures:
        raise SystemExit("\n".join(failures))
    print(f"secret hygiene: {len(tracked) - 1} tracked paths checked")


if __name__ == "__main__":
    main()
