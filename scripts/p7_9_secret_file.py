"""Install one-line host secrets without printing or passing their values in argv.

Run on a trusted host. `generate` is only for locally owned random material;
`install` reads provider-issued material from stdin. Existing files are never
replaced by this helper: rotation is a separate, reviewed maintenance action.
"""

import argparse
import base64
import os
import secrets
import stat
import sys
from pathlib import Path

MAX_BYTES = 4096
NAMES = {
    "runtime_password",
    "migration_password",
    "postgres_admin_password",
    "csrf_signing_secret",
    "email_payload_key",
    "email_payload_previous_key",
    "s3_access_key",
    "s3_secret_key",
    "brevo_api_key",
    "yandex_postbox_access_key_id",
    "yandex_postbox_secret_access_key",
    "erasure_journal_s3_access_key",
    "erasure_journal_s3_secret_key",
    "erasure_journal_integrity_key",
}
GENERATED = {
    "runtime_password",
    "migration_password",
    "postgres_admin_password",
    "csrf_signing_secret",
    "email_payload_key",
}


def _check_root(root: Path) -> None:
    if not root.is_absolute() or root.is_symlink():
        raise ValueError("secret root must be an absolute real directory")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    metadata = root.stat()
    if not stat.S_ISDIR(metadata.st_mode) or metadata.st_mode & 0o077:
        raise ValueError("secret root must be owner-only (0700)")


def _write_new(root: Path, name: str, value: bytes) -> None:
    if name not in NAMES:
        raise ValueError("unrecognized secret name")
    if not value or len(value) > MAX_BYTES or b"\n" in value or b"\r" in value or b"\x00" in value:
        raise ValueError("secret must contain one bounded nonempty line")
    _check_root(root)
    target = root / name
    if target.exists() or target.is_symlink():
        raise FileExistsError("secret already exists; use reviewed rotation procedure")
    temporary = root / f".{name}.{secrets.token_hex(8)}.tmp"
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "wb") as output:
            output.write(value)
            output.flush()
            os.fsync(output.fileno())
        os.link(temporary, target)
        directory = os.open(root, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        temporary.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install protected OMA VERSTAS host secret files")
    parser.add_argument("action", choices=("generate", "install"))
    parser.add_argument("name", choices=sorted(NAMES))
    parser.add_argument("--root", type=Path, default=Path("/etc/omaverstas/secrets"))
    args = parser.parse_args(argv)
    if args.action == "generate":
        if args.name not in GENERATED:
            parser.error("provider-issued secrets must use install via stdin")
        random_bytes = secrets.token_bytes(32)
        value = base64.urlsafe_b64encode(random_bytes).rstrip(b"=")
        if args.name == "email_payload_key":
            value = base64.urlsafe_b64encode(random_bytes)
    else:
        value = sys.stdin.buffer.read(MAX_BYTES + 1)
        if value.endswith(b"\r\n"):
            value = value[:-2]
        elif value.endswith(b"\n"):
            value = value[:-1]
    try:
        _write_new(args.root, args.name, value)
    except (FileExistsError, OSError, ValueError) as exc:
        print(f"secret installation failed: {exc}", file=sys.stderr)
        return 1
    print(f"installed {args.name} with owner-only permissions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
