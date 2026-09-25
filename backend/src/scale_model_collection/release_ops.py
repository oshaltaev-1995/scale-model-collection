"""P7.18 immutable-release evidence and rollback-decision operator CLI."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

from scale_model_collection.deploy_safety import DeploySafetyError, FailureClass, recovery_decision

_SHA = re.compile(r"[0-9a-f]{40}\Z")
_DIGEST = re.compile(r"[a-z0-9._/-]+@sha256:[0-9a-f]{64}\Z")
_ALLOWED_OUTCOMES = {"committed", "failed", "rolled_back", "restored"}
_REQUIRED_KEYS = {
    "release",
    "previous_release",
    "backend_image",
    "edge_image",
    "schema_before",
    "schema_after",
    "backup_reference",
    "migration_risk",
    "readiness",
    "worker",
    "smoke",
    "outcome",
    "started_at",
    "finished_at",
}


def validate_record(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate the allowlisted, secret-free deployment evidence schema."""

    if set(payload) != _REQUIRED_KEYS:
        raise DeploySafetyError("deployment record fields do not match the allowlist")
    for key in ("release", "previous_release"):
        if not isinstance(payload[key], str) or not _SHA.fullmatch(payload[key]):
            raise DeploySafetyError(f"{key} must be an exact lowercase Git commit SHA")
    for key in ("backend_image", "edge_image"):
        if not isinstance(payload[key], str) or not _DIGEST.fullmatch(payload[key]):
            raise DeploySafetyError(f"{key} must be an immutable sha256 image reference")
    for key in (
        "schema_before",
        "schema_after",
        "backup_reference",
        "migration_risk",
        "readiness",
        "worker",
        "smoke",
        "started_at",
        "finished_at",
    ):
        value = payload[key]
        if not isinstance(value, str) or not value or len(value) > 256:
            raise DeploySafetyError(f"{key} must be a bounded non-empty string")
    if payload["outcome"] not in _ALLOWED_OUTCOMES:
        raise DeploySafetyError("deployment outcome is unsupported")
    rendered = json.dumps(payload, sort_keys=True).lower()
    if any(token in rendered for token in ("password", "secret", "api_key", "authorization")):
        raise DeploySafetyError("deployment record contains a forbidden secret-like field or value")
    return payload


def write_record(path: Path, payload: dict[str, Any]) -> None:
    if not path.is_absolute():
        raise DeploySafetyError("deployment record path must be absolute")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(validate_record(payload), stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    decision = subcommands.add_parser("decision")
    decision.add_argument("--failure", required=True, choices=[item.value for item in FailureClass])
    record = subcommands.add_parser("record")
    record.add_argument("--input", required=True, type=Path)
    record.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args(argv)
    try:
        if arguments.command == "decision":
            result = recovery_decision(FailureClass(arguments.failure)).json()
            print(json.dumps(result, indent=2, sort_keys=True))
            return
        raw = json.loads(arguments.input.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise DeploySafetyError("deployment record input must be an object")
        write_record(arguments.output, raw)
        print(json.dumps({"status": "written", "path": str(arguments.output)}))
    except (DeploySafetyError, OSError, json.JSONDecodeError) as exc:
        print(f"release operation failed: {exc}", file=sys.stderr)
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
