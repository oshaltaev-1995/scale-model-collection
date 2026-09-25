"""Transparent migration review and deployment-gate primitives for operators."""

from __future__ import annotations

import ast
import fcntl
import json
import os
import re
import shutil
import subprocess
from contextlib import AbstractContextManager
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from enum import IntEnum, StrEnum
from pathlib import Path
from typing import Any

from alembic.config import Config
from alembic.script import ScriptDirectory


class MigrationRisk(IntEnum):
    REVERSIBLE = 1
    CONDITIONALLY_REVERSIBLE = 2
    IRREVERSIBLE = 3


class DeployPhase(StrEnum):
    PRECHECK = "precheck"
    BACKUP = "backup"
    DRAIN = "drain"
    MIGRATE = "migrate"
    START = "start_new_release"
    READINESS = "readiness"
    WORKER = "worker"
    SMOKE = "smoke"
    COMMITTED = "committed"
    FAILED = "failed"


class FailureClass(StrEnum):
    PREFLIGHT = "preflight"
    BACKUP = "backup"
    MIGRATION_TRANSACTIONAL = "migration_transactional"
    MIGRATION_INCOMPATIBLE = "migration_incompatible"
    STARTUP = "startup"
    READINESS = "readiness"
    WORKER = "worker"
    SMOKE = "smoke"
    EDGE = "edge"
    PROVIDER = "provider"
    MEDIA_DERIVATIVE = "media_derivative"
    MEDIA_ORIGINAL = "media_original"
    DATABASE_UNAVAILABLE = "database_unavailable"
    DATABASE_DATA_LOSS = "database_data_loss"
    SECRET_COMPROMISE = "secret_compromise"  # noqa: S105 - incident class, not a credential


@dataclass(frozen=True)
class MigrationReview:
    path: str
    revision: str | None
    risk: MigrationRisk
    operations: tuple[str, ...]
    review_flags: tuple[str, ...]

    def json(self) -> dict[str, Any]:
        result = asdict(self)
        result["risk"] = self.risk.name
        return result


@dataclass(frozen=True)
class BackupEvidence:
    status: str
    created_at: datetime
    within_rpo: bool
    verified: bool
    independent: bool


@dataclass(frozen=True)
class PreflightResult:
    release: str
    current_revision: str
    target_revision: str
    migration_count: int
    migration_risk: MigrationRisk
    backup_required: bool
    backup_status: str
    strict_production_ready: bool
    rollback_class: str
    required_approvals: tuple[str, ...]
    health_gates: tuple[str, ...]

    def json(self) -> dict[str, Any]:
        result = asdict(self)
        result["migration_risk"] = self.migration_risk.name
        return result


class DeploySafetyError(RuntimeError):
    """A fail-closed deployment safety decision."""


@dataclass(frozen=True)
class RecoveryDecision:
    action: str
    code_rollback: bool
    database_restore: bool
    media_restore: bool
    keep_previous_release: bool

    def json(self) -> dict[str, Any]:
        return asdict(self)


_SHA = re.compile(r"[0-9a-fA-F]{7,40}\Z")
_SAFE_OPS = {
    "add_column",
    "create_check_constraint",
    "create_foreign_key",
    "create_index",
    "create_table",
    "create_unique_constraint",
}
_CONDITIONAL_OPS = {
    "alter_column",
    "bulk_insert",
    "drop_constraint",
    "drop_index",
    "execute",
    "get_bind",
    "rename_table",
}
_IRREVERSIBLE_OPS = {"drop_column", "drop_table"}


def recovery_decision(failure: FailureClass) -> RecoveryDecision:
    """Return the bounded P7.18 operator path; this function never performs recovery."""

    if failure in {FailureClass.PREFLIGHT, FailureClass.BACKUP}:
        return RecoveryDecision("abort_before_mutation", False, False, False, True)
    if failure == FailureClass.MIGRATION_TRANSACTIONAL:
        return RecoveryDecision(
            "verify_transaction_rollback_and_keep_old_release", False, False, False, True
        )
    if failure in {FailureClass.MIGRATION_INCOMPATIBLE, FailureClass.DATABASE_DATA_LOSS}:
        return RecoveryDecision(
            "stop_writes_and_restore_verified_coherent_set", True, True, True, True
        )
    if failure in {
        FailureClass.STARTUP,
        FailureClass.READINESS,
        FailureClass.WORKER,
        FailureClass.SMOKE,
    }:
        return RecoveryDecision("restore_previous_compatible_code", True, False, False, True)
    if failure == FailureClass.EDGE:
        return RecoveryDecision("restore_previous_edge_configuration", True, False, False, True)
    if failure == FailureClass.PROVIDER:
        return RecoveryDecision(
            "hold_release_and_follow_provider_incident", False, False, False, True
        )
    if failure == FailureClass.MEDIA_DERIVATIVE:
        return RecoveryDecision(
            "regenerate_derivative_from_verified_original", False, False, False, True
        )
    if failure == FailureClass.MEDIA_ORIGINAL:
        return RecoveryDecision(
            "restore_exact_object_from_verified_backup", False, False, True, True
        )
    if failure == FailureClass.DATABASE_UNAVAILABLE:
        return RecoveryDecision(
            "restore_database_service_or_connectivity", False, False, False, True
        )
    if failure == FailureClass.SECRET_COMPROMISE:
        return RecoveryDecision(
            "rotate_compromised_credential_and_restart_consumers", False, False, False, True
        )
    raise DeploySafetyError("unsupported deployment failure class")


def _revision_from_tree(tree: ast.AST) -> str | None:
    for node in getattr(tree, "body", []):
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "revision" for target in node.targets
        ):
            if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                return node.value.value
        if (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "revision"
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        ):
            return node.value.value
    return None


def classify_migration_source(source: str, *, path: str = "<memory>") -> MigrationReview:
    """Flag migration operations conservatively; human review remains authoritative."""

    tree = ast.parse(source, filename=path)
    upgrade = next(
        (
            node
            for node in getattr(tree, "body", [])
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "upgrade"
        ),
        None,
    )
    operations: set[str] = set()
    flags: set[str] = set()
    risk = MigrationRisk.REVERSIBLE
    for node in ast.walk(upgrade or tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if not isinstance(node.func.value, ast.Name) or node.func.value.id != "op":
            continue
        operation = node.func.attr
        operations.add(operation)
        if operation in _IRREVERSIBLE_OPS:
            risk = MigrationRisk.IRREVERSIBLE
            flags.add(f"destructive:{operation}")
        elif operation in _CONDITIONAL_OPS:
            risk = max(risk, MigrationRisk.CONDITIONALLY_REVERSIBLE)
            flags.add(f"manual_review:{operation}")
        elif operation not in _SAFE_OPS:
            risk = max(risk, MigrationRisk.CONDITIONALLY_REVERSIBLE)
            flags.add(f"unknown_operation:{operation}")
        if operation == "alter_column":
            for keyword in node.keywords:
                if keyword.arg == "nullable" and isinstance(keyword.value, ast.Constant):
                    if keyword.value.value is False:
                        flags.add("non_null_transition")
                if keyword.arg in {"type_", "postgresql_using"}:
                    flags.add("type_rewrite")
                    risk = MigrationRisk.IRREVERSIBLE
        if operation == "execute":
            flags.add("raw_sql")
    if not operations:
        flags.add("no_recognized_operations")
        risk = MigrationRisk.CONDITIONALLY_REVERSIBLE
    return MigrationReview(
        path=path,
        revision=_revision_from_tree(tree),
        risk=risk,
        operations=tuple(sorted(operations)),
        review_flags=tuple(sorted(flags)),
    )


def audit_migrations(paths: list[Path]) -> list[MigrationReview]:
    return [
        classify_migration_source(path.read_text(encoding="utf-8"), path=str(path))
        for path in paths
    ]


def alembic_graph(backend_root: Path) -> tuple[str, ScriptDirectory]:
    configuration = Config(str(backend_root / "alembic.ini"))
    scripts = ScriptDirectory.from_config(configuration)
    heads = scripts.get_heads()
    if len(heads) != 1:
        raise DeploySafetyError("repository must have exactly one Alembic head")
    return heads[0], scripts


def migration_path(
    scripts: ScriptDirectory, *, current_revision: str, target_revision: str
) -> list[Path]:
    try:
        current = scripts.get_revision(current_revision)
        target = scripts.get_revision(target_revision)
    except Exception as exc:
        raise DeploySafetyError(
            "database or target revision is unknown to the candidate release"
        ) from exc
    if current is None:
        raise DeploySafetyError("database revision is unknown to the candidate release")
    if target is None:
        raise DeploySafetyError("target revision is unknown to the candidate release")
    if current_revision == target_revision:
        return []
    try:
        revisions = list(scripts.iterate_revisions(target_revision, current_revision))
    except Exception as exc:
        raise DeploySafetyError("no linear migration path exists to the candidate head") from exc
    if not revisions or revisions[-1].down_revision != current_revision:
        raise DeploySafetyError("database revision is ahead, branched, or incompatible")
    return [Path(revision.path) for revision in reversed(revisions)]


def resolve_release(repo_root: Path, release: str, *, require_clean: bool = True) -> str:
    if not _SHA.fullmatch(release):
        raise DeploySafetyError("release must be a Git commit SHA")
    git = shutil.which("git")
    if git is None:
        raise DeploySafetyError("git executable is unavailable")
    resolved = subprocess.run(  # noqa: S603
        [git, "rev-parse", "--verify", f"{release}^{{commit}}"],
        cwd=repo_root,
        check=False,
        capture_output=True,
        text=True,
    )
    if resolved.returncode:
        raise DeploySafetyError("release commit is not available locally")
    if require_clean:
        status = subprocess.run(  # noqa: S603
            [git, "status", "--porcelain"],
            cwd=repo_root,
            check=True,
            capture_output=True,
            text=True,
        )
        if status.stdout:
            raise DeploySafetyError("deployment candidate checkout is dirty")
    return resolved.stdout.strip()


def read_backup_evidence(path: Path) -> BackupEvidence:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        timestamp = raw.get("verified_at", raw.get("created_at"))
        if timestamp is None:
            raise KeyError("verified_at")
        created = datetime.fromisoformat(str(timestamp).replace("Z", "+00:00"))
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise DeploySafetyError("verified backup evidence is missing or invalid") from exc
    if created.tzinfo is None:
        raise DeploySafetyError("backup evidence timestamp must include a timezone")
    return BackupEvidence(
        status=str(raw.get("status", "")),
        created_at=created.astimezone(UTC),
        within_rpo=raw.get("within_rpo") is True,
        verified=raw.get("verified", raw.get("status") == "verified") is True,
        independent=raw.get("independent_off_host") is True,
    )


def validate_backup(
    evidence: BackupEvidence,
    *,
    migration_count: int,
    strict_production: bool,
    now: datetime | None = None,
) -> str:
    now = (now or datetime.now(UTC)).astimezone(UTC)
    age_seconds = (now - evidence.created_at).total_seconds()
    maximum_age = 3600 if migration_count else 86400
    if (
        evidence.status != "verified"
        or not evidence.verified
        or not evidence.within_rpo
        or age_seconds < 0
        or age_seconds > maximum_age
    ):
        raise DeploySafetyError("backup is unverified, stale, or outside the deployment policy")
    if strict_production and not evidence.independent:
        raise DeploySafetyError("strict production requires verified independent off-host backup")
    return "verified_independent" if evidence.independent else "verified_offline_simulation"


def preflight(
    *,
    release: str,
    current_revision: str,
    target_revision: str,
    reviews: list[MigrationReview],
    backup: BackupEvidence,
    strict_production: bool,
    approve_irreversible: bool = False,
    restore_plan: str | None = None,
) -> PreflightResult:
    risk = max((review.risk for review in reviews), default=MigrationRisk.REVERSIBLE)
    approvals: list[str] = []
    if risk == MigrationRisk.IRREVERSIBLE:
        approvals.append("explicit_irreversible_migration_approval")
        approvals.append("verified_restore_plan")
        if not approve_irreversible or not restore_plan:
            raise DeploySafetyError(
                "irreversible migration requires explicit approval and a restore plan"
            )
    backup_status = validate_backup(
        backup,
        migration_count=len(reviews),
        strict_production=strict_production,
    )
    rollback_class = "restore_required_if_incompatible" if reviews else "previous_code_release"
    return PreflightResult(
        release=release,
        current_revision=current_revision,
        target_revision=target_revision,
        migration_count=len(reviews),
        migration_risk=risk,
        backup_required=True,
        backup_status=backup_status,
        strict_production_ready=strict_production and backup.independent,
        rollback_class=rollback_class,
        required_approvals=tuple(approvals),
        health_gates=("api_readiness", "worker_if_changed", "bounded_functional_smoke"),
    )


class DeploymentLock(AbstractContextManager["DeploymentLock"]):
    """Host-local exclusive lock spanning every deployment phase."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._descriptor: int | None = None

    def __enter__(self) -> DeploymentLock:
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        descriptor = os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            os.close(descriptor)
            raise DeploySafetyError("another deployment holds the operator lock") from exc
        self._descriptor = descriptor
        return self

    def __exit__(self, *args: object) -> None:
        if self._descriptor is not None:
            fcntl.flock(self._descriptor, fcntl.LOCK_UN)
            os.close(self._descriptor)
            self._descriptor = None


class DeploymentRun:
    """Small explicit state machine; callers execute the actual transparent commands."""

    _ORDER = (
        DeployPhase.PRECHECK,
        DeployPhase.BACKUP,
        DeployPhase.DRAIN,
        DeployPhase.MIGRATE,
        DeployPhase.START,
        DeployPhase.READINESS,
        DeployPhase.WORKER,
        DeployPhase.SMOKE,
        DeployPhase.COMMITTED,
    )

    def __init__(self, *, require_drain: bool, require_worker: bool) -> None:
        self.require_drain = require_drain
        self.require_worker = require_worker
        self.phase: DeployPhase | None = None

    def complete(self, phase: DeployPhase) -> None:
        if self.phase == DeployPhase.FAILED:
            raise DeploySafetyError("failed deployment cannot advance")
        required = list(self._ORDER)
        if not self.require_drain:
            required.remove(DeployPhase.DRAIN)
        if not self.require_worker:
            required.remove(DeployPhase.WORKER)
        index = 0 if self.phase is None else required.index(self.phase) + 1
        if index >= len(required) or required[index] != phase:
            raise DeploySafetyError("deployment phase attempted out of order")
        self.phase = phase

    def fail(self) -> None:
        self.phase = DeployPhase.FAILED
