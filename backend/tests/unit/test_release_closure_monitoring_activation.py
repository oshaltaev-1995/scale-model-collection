"""RELEASE-CLOSURE-2 host monitoring and backup-schedule activation contracts."""

from __future__ import annotations

import ast
import json
import runpy
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
MONITOR = ROOT / "scripts" / "release_closure_host_monitor.py"
INSTALLER = ROOT / "scripts" / "install_release_closure_monitoring.py"


def _load(path: Path, name: str) -> dict[str, Any]:
    return runpy.run_path(str(path), run_name=name)


def test_small_incidental_swap_is_evidence_but_not_a_false_outage() -> None:
    functions = _load(MONITOR, "host_monitor_swap_test")

    assert functions["_resource_is_acceptable"](
        {
            "status": "warning",
            "reasons": ["swap_in_use"],
            "sample": {"swap_used_bytes": 1024},
        }
    )
    assert not functions["_resource_is_acceptable"](
        {
            "status": "warning",
            "reasons": ["swap_in_use"],
            "sample": {"swap_used_bytes": 300 * 1024 * 1024},
        }
    )
    assert not functions["_resource_is_acceptable"](
        {"status": "warning", "reasons": ["disk_warning"], "sample": {}}
    )


def test_monitor_merges_existing_p7_12_resources_and_host_contract(tmp_path: Path) -> None:
    functions = _load(MONITOR, "host_monitor_collect_test")
    globals_ = functions["collect_status"].__globals__
    globals_["_resource_check"] = lambda _: {
        "status": "healthy",
        "reasons": [],
        "sample": {},
    }
    globals_["_service_check"] = lambda _: {"enabled": True, "active": True}
    globals_["_failed_units"] = lambda: []
    globals_["_tls_check"] = lambda _: {
        "certificate_present": True,
        "valid_for_at_least_14_days": True,
    }

    status = functions["collect_status"](
        resource_checker=Path("resource-checker"),
        tls_certificate=Path("certificate"),
        application_marker=tmp_path / "application-disabled",
        backup_marker=tmp_path / "backup-disabled",
    )

    assert status["status"] == "healthy"
    assert status["application_checks"] == "waiting_for_release_closure_3"
    assert status["backup_freshness"] == "waiting_for_first_production_backup"
    assert status["mailbox_checks"] == "not_activated"
    assert set(status["services"]) == {"docker.service", "containerd.service"}


def test_monitor_withholds_heartbeat_when_a_required_check_fails(tmp_path: Path) -> None:
    functions = _load(MONITOR, "host_monitor_failure_test")
    globals_ = functions["collect_status"].__globals__
    globals_["_resource_check"] = lambda _: {
        "status": "critical",
        "reasons": ["disk_critical"],
        "sample": {},
    }
    globals_["_service_check"] = lambda _: {"enabled": True, "active": True}
    globals_["_failed_units"] = lambda: []
    globals_["_tls_check"] = lambda _: {
        "certificate_present": True,
        "valid_for_at_least_14_days": True,
    }

    status = functions["collect_status"](
        resource_checker=Path("resource-checker"),
        tls_certificate=Path("certificate"),
        application_marker=tmp_path / "application-disabled",
        backup_marker=tmp_path / "backup-disabled",
    )

    assert status["status"] == "unhealthy"


def test_mailbox_marker_makes_mail_services_and_backup_required(tmp_path: Path) -> None:
    functions = _load(MONITOR, "host_monitor_mailbox_test")
    globals_ = functions["collect_status"].__globals__
    globals_["_resource_check"] = lambda _: {
        "status": "healthy",
        "reasons": [],
        "sample": {},
    }
    globals_["_service_check"] = lambda _: {"enabled": True, "active": True}
    globals_["_failed_units"] = lambda: []
    globals_["_tls_check"] = lambda _: {
        "certificate_present": True,
        "valid_for_at_least_14_days": True,
    }
    globals_["_mailbox_check"] = lambda _status, _certificate: {"status": "unhealthy"}
    marker = tmp_path / "mailbox-enabled"
    marker.touch()

    status = functions["collect_status"](
        resource_checker=Path("resource-checker"),
        tls_certificate=Path("certificate"),
        application_marker=tmp_path / "application-disabled",
        backup_marker=tmp_path / "backup-disabled",
        mailbox_marker=marker,
        mailbox_backup_status=tmp_path / "mailbox-latest.json",
    )

    assert status["mailbox_checks"] == {"status": "unhealthy"}
    assert status["status"] == "unhealthy"


def test_deployment_markers_promote_application_and_backup_to_required_checks(
    tmp_path: Path,
) -> None:
    functions = _load(MONITOR, "host_monitor_activation_test")
    globals_ = functions["collect_status"].__globals__
    globals_["_resource_check"] = lambda _: {
        "status": "healthy",
        "reasons": [],
        "sample": {},
    }
    globals_["_service_check"] = lambda _: {"enabled": True, "active": True}
    globals_["_failed_units"] = lambda: []
    globals_["_tls_check"] = lambda _: {
        "certificate_present": True,
        "valid_for_at_least_14_days": True,
    }
    globals_["_application_check"] = lambda: {"status": "healthy"}
    globals_["_backup_check"] = lambda _: {"status": "unhealthy"}
    application_marker = tmp_path / "application-enabled"
    backup_marker = tmp_path / "backup-enabled"
    application_marker.touch()
    backup_marker.touch()

    status = functions["collect_status"](
        resource_checker=Path("resource-checker"),
        tls_certificate=Path("certificate"),
        application_marker=application_marker,
        backup_marker=backup_marker,
        backup_status=tmp_path / "latest.json",
    )

    assert status["application_checks"] == {"status": "healthy"}
    assert status["backup_freshness"] == {"status": "unhealthy"}
    assert status["status"] == "unhealthy"


def test_status_evidence_is_owner_only_and_contains_no_heartbeat_url(tmp_path: Path) -> None:
    functions = _load(MONITOR, "host_monitor_evidence_test")
    path = tmp_path / "latest.json"

    functions["_atomic_json"](path, {"status": "healthy", "heartbeat": "delivered"})

    assert path.stat().st_mode & 0o777 == 0o600
    assert json.loads(path.read_text(encoding="utf-8"))["status"] == "healthy"
    assert "https://" not in path.read_text(encoding="utf-8")


def test_install_contract_activates_only_host_timer_and_keeps_backup_disabled() -> None:
    source = INSTALLER.read_text(encoding="utf-8")
    service = (ROOT / "infra" / "production" / "omaverstas-host-monitor.service").read_text(
        encoding="utf-8"
    )
    backup = (ROOT / "infra" / "production" / "omaverstas-backup.service").read_text(
        encoding="utf-8"
    )
    compose = (ROOT / "compose.backup.contract.yaml").read_text(encoding="utf-8")

    assert '"enable", "--now", "omaverstas-host-monitor.timer"' in source
    assert '"start", "omaverstas-host-monitor.service"' in source
    assert '"disable", "omaverstas-backup.timer"' in source
    assert "Monitoring heartbeat URL:" in source
    assert "UptimeRobot heartbeat URL:" not in source
    assert "SuccessExitStatus=2" in service
    assert "ReadWritePaths=/var/lib/omaverstas/monitoring" in service
    assert "SMC_BACKUP_OBJECT_SCOPE=full_bucket" in backup
    assert "7" in (ROOT / "infra" / "backup" / "backup_tool.py").read_text(encoding="utf-8")
    assert "${SMC_DB_BACKUP_DIR:?Set protected host backup directory}/state:/state" in compose


def test_p7_12_checker_runs_from_the_installed_runtime_layout(tmp_path: Path) -> None:
    runtime = tmp_path / "runtime"
    scripts = runtime / "scripts"
    package = runtime / "backend" / "src" / "scale_model_collection"
    scripts.mkdir(parents=True)
    package.mkdir(parents=True)
    shutil.copyfile(ROOT / "scripts" / "p7_12_host_status.py", scripts / "p7_12_host_status.py")
    shutil.copyfile(
        ROOT / "backend" / "src" / "scale_model_collection" / "resources.py",
        package / "resources.py",
    )
    (package / "__init__.py").write_text('"""test package"""\n', encoding="utf-8")

    result = subprocess.run(  # noqa: S603 - fixed test interpreter and fixture path
        [
            sys.executable,
            str(scripts / "p7_12_host_status.py"),
            "--path",
            "/",
            "--samples",
            "1",
            "--interval",
            "0",
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode in {0, 1, 2, 3}
    assert json.loads(result.stdout)["status"] in {
        "healthy",
        "warning",
        "critical",
        "unavailable",
    }


def test_installed_python_sources_parse_on_ubuntu_python_3_12() -> None:
    for path in (
        ROOT / "scripts" / "p7_12_host_status.py",
        ROOT / "scripts" / "release_closure_host_monitor.py",
        ROOT / "scripts" / "install_release_closure_monitoring.py",
        ROOT / "backend" / "src" / "scale_model_collection" / "resources.py",
    ):
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path), feature_version=(3, 12))
