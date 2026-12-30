#!/usr/bin/env python3
"""Validate the production Compose graph without starting or contacting any service."""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import re
import secrets
import subprocess
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
COMPOSE_FILES = (
    ROOT / "compose.postgres.contract.yaml",
    ROOT / "compose.secrets.contract.yaml",
    ROOT / "compose.production.yaml",
)
CORE_SERVICES = {"postgres", "backend", "worker", "edge"}
PROFILE_SERVICES = {"migration", "db-client", "dbtools", "privacy-recovery"}
IMAGE_DIGEST_PATTERN = re.compile(r"^[^\s@]+@sha256:[0-9a-f]{64}$")


class PreflightError(RuntimeError):
    """Production Compose contract is unsafe or incomplete."""


def _write_synthetic_environment(directory: Path) -> Path:
    secrets_directory = directory / "secrets"
    tls_directory = directory / "tls"
    backup_directory = directory / "backups"
    secrets_directory.mkdir(mode=0o700)
    tls_directory.mkdir(mode=0o700)
    backup_directory.mkdir(mode=0o700)

    secret_names = (
        "postgres_admin_password",
        "runtime_password",
        "migration_password",
        "csrf_signing_secret",
        "email_payload_key",
        "mailganer_api_key",
        "s3_access_key",
        "s3_secret_key",
        "erasure_journal_s3_access_key",
        "erasure_journal_s3_secret_key",
        "erasure_journal_integrity_key_v1",
    )
    for name in secret_names:
        destination = secrets_directory / name
        destination.write_text(secrets.token_urlsafe(32) + "\n", encoding="utf-8")
        destination.chmod(0o600)

    digest = "1" * 64
    values = {
        "SMC_BACKEND_IMAGE": f"registry.invalid/omaverstas/backend@sha256:{digest}",
        "SMC_DB_BACKUP_DIR": str(backup_directory),
        "SMC_EDGE_IMAGE": f"registry.invalid/omaverstas/edge@sha256:{digest}",
        "SMC_HOST_CSRF_SIGNING_SECRET_FILE": str(secrets_directory / "csrf_signing_secret"),
        "SMC_HOST_DB_ADMIN_PASSWORD_FILE": str(secrets_directory / "postgres_admin_password"),
        "SMC_HOST_DB_MIGRATION_PASSWORD_FILE": str(secrets_directory / "migration_password"),
        "SMC_HOST_DB_RUNTIME_PASSWORD_FILE": str(secrets_directory / "runtime_password"),
        "SMC_HOST_EMAIL_API_KEY_FILE": str(secrets_directory / "mailganer_api_key"),
        "SMC_HOST_EMAIL_PAYLOAD_KEY_FILE": str(secrets_directory / "email_payload_key"),
        "SMC_HOST_S3_ACCESS_KEY_FILE": str(secrets_directory / "s3_access_key"),
        "SMC_HOST_S3_SECRET_KEY_FILE": str(secrets_directory / "s3_secret_key"),
        "SMC_ERASURE_JOURNAL_ENDPOINT_URL": "https://s3.cloud.ru",
        "SMC_ERASURE_JOURNAL_REGION": "ru-central-1",
        "SMC_ERASURE_JOURNAL_BUCKET": "omaverstas-production-erasure-journal",
        "SMC_ERASURE_JOURNAL_ACCESS_KEY_FILE": str(
            secrets_directory / "erasure_journal_s3_access_key"
        ),
        "SMC_ERASURE_JOURNAL_SECRET_KEY_FILE": str(
            secrets_directory / "erasure_journal_s3_secret_key"
        ),
        "SMC_ERASURE_JOURNAL_INTEGRITY_KEY_FILE": str(
            secrets_directory / "erasure_journal_integrity_key_v1"
        ),
        "SMC_PRIVACY_STATE_DIR": str(directory / "privacy-state"),
        "SMC_PRIVACY_EVIDENCE_DIR": str(directory / "privacy-evidence"),
        "SMC_MESSAGING_EXCHANGE_ENABLED": "false",
        "SMC_COMMUNITY_NETWORK_ENABLED": "false",
        "SMC_CLOSED_ALPHA_ENFORCED": "true",
        "SMC_POSTGRES_DB": "omaverstas_production",
        "SMC_PUBLIC_APP_URL": "https://omaverstas.example",
        "SMC_S3_BUCKET": "omaverstas-production-placeholder",
        "SMC_S3_ENDPOINT_URL": "https://private-s3.example",
        "SMC_S3_PUBLIC_ENDPOINT_URL": "https://public-s3.example",
        "SMC_S3_REGION": "production-placeholder",
        "SMC_TLS_CERT_DIR": str(tls_directory),
        "SMC_TRUSTED_PROXY_IP": "172.29.77.2",
    }
    environment_file = directory / "production.env"
    environment_file.write_text(
        "".join(f"{name}={value}\n" for name, value in sorted(values.items())),
        encoding="utf-8",
    )
    environment_file.chmod(0o600)
    return environment_file


def _compose_configuration(environment_file: Path) -> dict[str, Any]:
    command = [
        "docker",
        "compose",
        "--project-name",
        "omaverstas-production",
        "--env-file",
        str(environment_file),
    ]
    for compose_file in COMPOSE_FILES:
        command.extend(("--file", str(compose_file)))
    command.extend(("--profile", "*", "config", "--format", "json"))
    child_environment = {
        name: value for name, value in os.environ.items() if not name.startswith("SMC_")
    }
    result = subprocess.run(  # noqa: S603 - fixed executable/files; env path is data only
        command,
        cwd=ROOT,
        env=child_environment,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        raise PreflightError(f"docker compose config failed: {result.stderr.strip()}")
    try:
        configuration = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise PreflightError("docker compose returned invalid JSON") from exc
    if not isinstance(configuration, dict):
        raise PreflightError("docker compose configuration must be an object")
    return configuration


def _service_networks(service: dict[str, Any]) -> set[str]:
    networks = service.get("networks", {})
    if isinstance(networks, dict):
        return set(networks)
    if isinstance(networks, list):
        return set(networks)
    raise PreflightError("service networks have an unexpected shape")


def validate_configuration(configuration: dict[str, Any]) -> dict[str, object]:
    services = configuration.get("services")
    networks = configuration.get("networks")
    if not isinstance(services, dict) or not isinstance(networks, dict):
        raise PreflightError("Compose services/networks are missing")
    service_names = set(services)
    expected = CORE_SERVICES | PROFILE_SERVICES
    if service_names != expected:
        raise PreflightError(f"unexpected service graph: {sorted(service_names)}")

    expected_networks = {
        "postgres": {"database"},
        "backend": {"database", "application", "provider-egress"},
        "worker": {"database", "application", "provider-egress"},
        "migration": {"database"},
        "privacy-recovery": {"database", "application", "recovery-egress"},
        "db-client": {"database"},
        "dbtools": {"database"},
        "edge": {"application", "edge-ingress"},
    }
    public_bindings: list[str] = []
    for name, raw_service in services.items():
        if not isinstance(raw_service, dict):
            raise PreflightError(f"invalid service definition: {name}")
        service = raw_service
        if service.get("privileged") is True:
            raise PreflightError(f"privileged service is forbidden: {name}")
        if service.get("network_mode") == "host" or service.get("pid") == "host":
            raise PreflightError(f"host namespace is forbidden: {name}")
        if _service_networks(service) != expected_networks[name]:
            raise PreflightError(f"unexpected networks for {name}")
        for volume in service.get("volumes", []):
            source = volume.get("source", "") if isinstance(volume, dict) else str(volume)
            if "docker.sock" in source:
                raise PreflightError(f"Docker socket mount is forbidden: {name}")
        ports = service.get("ports", [])
        if name != "edge" and ports:
            raise PreflightError(f"internal service publishes host ports: {name}")
        for port in ports:
            if not isinstance(port, dict):
                raise PreflightError("long-form edge port syntax is required")
            public_bindings.append(
                f"{name}:{port.get('published')}->{port.get('target')}/{port.get('protocol')}"
            )
        logging = service.get("logging", {})
        options = logging.get("options", {}) if isinstance(logging, dict) else {}
        if logging.get("driver") != "json-file" or options != {
            "max-file": "5",
            "max-size": "10m",
        }:
            raise PreflightError(f"bounded json-file logging is required: {name}")

    if set(public_bindings) != {"edge:80->8080/tcp", "edge:443->8443/tcp"}:
        raise PreflightError(f"unexpected public binding contract: {public_bindings}")
    edge_profiles = services["edge"].get("profiles", [])
    if edge_profiles != ["public"]:
        raise PreflightError("edge must remain behind the explicit public profile")
    for name in ("backend", "worker", "migration", "privacy-recovery"):
        service = services[name]
        if service.get("build") is not None:
            raise PreflightError(f"production service may not build locally: {name}")
        image = str(service.get("image", ""))
        if IMAGE_DIGEST_PATTERN.fullmatch(image) is None:
            raise PreflightError(f"digest-pinned image is required: {name}")
    if IMAGE_DIGEST_PATTERN.fullmatch(str(services["edge"].get("image", ""))) is None:
        raise PreflightError("digest-pinned image is required: edge")

    invite_only: bool | None = None
    for name in ("backend", "worker"):
        environment = services[name].get("environment", {})
        messaging_enabled = environment.get("SMC_MESSAGING_EXCHANGE_ENABLED") in (
            True,
            "true",
        )
        community_enabled = environment.get("SMC_COMMUNITY_NETWORK_ENABLED") in (
            True,
            "true",
        )
        if messaging_enabled != community_enabled:
            raise PreflightError(f"social feature gates must change together: {name}")
        if environment.get("SMC_CLOSED_ALPHA_ENFORCED") not in (True, "true"):
            raise PreflightError(f"Closed Alpha enforcement must remain true: {name}")
        admission = environment.get("SMC_REGISTRATION_INVITE_ONLY")
        if not isinstance(admission, bool) and admission not in ("true", "false"):
            raise PreflightError(f"registration gate must be explicitly true or false: {name}")
        current = admission in (True, "true")
        if invite_only is not None and current != invite_only:
            raise PreflightError("backend and worker registration gates must match")
        invite_only = current
        if messaging_enabled and not environment.get("SMC_PRIVACY_CONTACT_EMAIL"):
            raise PreflightError(
                f"social activation requires a privacy contact: {name}"
            )
        if environment.get("SMC_S3_MANAGE_BUCKET") not in (False, "false"):
            raise PreflightError(f"production bucket management must remain false: {name}")
        if environment.get("SMC_EMAIL_PROVIDER") != "mailganer":
            raise PreflightError(f"production Mailganer provider is required: {name}")

    backend_environment = services["backend"].get("environment", {})
    worker_environment = services["worker"].get("environment", {})
    trusted_proxy_value = backend_environment.get("SMC_TRUSTED_PROXY_IP")
    try:
        trusted_proxy = ipaddress.ip_address(str(trusted_proxy_value))
    except ValueError as exc:
        raise PreflightError("backend trusted proxy must be one exact IP address") from exc
    if not isinstance(trusted_proxy, ipaddress.IPv4Address) or not trusted_proxy.is_private:
        raise PreflightError("backend trusted proxy must be one private IPv4 address")
    backend_command = services["backend"].get("command", [])
    if backend_command != ["uv", "run", "python", "scripts/run_behind_proxy.py"]:
        raise PreflightError("backend must use the fail-closed trusted-proxy launcher")
    edge_application = services["edge"].get("networks", {}).get("application", {})
    if edge_application.get("ipv4_address") != str(trusted_proxy):
        raise PreflightError("edge private IP must exactly match the backend trusted proxy")
    backend_application = services["backend"].get("networks", {}).get("application", {})
    worker_application = services["worker"].get("networks", {}).get("application", {})
    if backend_application.get("ipv4_address") != "172.29.77.3":
        raise PreflightError("backend must reserve its exact private application IP")
    if worker_application.get("ipv4_address") != "172.29.77.4":
        raise PreflightError("worker must reserve its exact private application IP")
    ipam_configs = networks.get("application", {}).get("ipam", {}).get("config", [])
    try:
        application_subnets = [ipaddress.ip_network(str(item["subnet"])) for item in ipam_configs]
    except (KeyError, TypeError, ValueError) as exc:
        raise PreflightError("application network IPAM is invalid") from exc
    if len(application_subnets) != 1 or trusted_proxy not in application_subnets[0]:
        raise PreflightError("trusted edge peer must belong to the one application subnet")
    if "SMC_EMAIL_API_KEY_FILE" in backend_environment:
        raise PreflightError("backend API must not receive the Mailganer credential")
    if worker_environment.get("SMC_EMAIL_API_KEY_FILE") != "/run/secrets/mailganer_api_key":
        raise PreflightError("worker Mailganer credential file contract is missing")
    backend_secrets = {secret["source"] for secret in services["backend"].get("secrets", [])}
    worker_secrets = {secret["source"] for secret in services["worker"].get("secrets", [])}
    if "mailganer_api_key" in backend_secrets or "mailganer_api_key" not in worker_secrets:
        raise PreflightError("Mailganer secret mount is not worker-only")

    privacy_environment = services["privacy-recovery"].get("environment", {})
    if privacy_environment.get("SMC_PUBLIC_APP_LOCALE_PATH_EN") != "/en" or (
        privacy_environment.get("SMC_PUBLIC_APP_LOCALE_PATH_RU") != "/ru"
    ):
        raise PreflightError("privacy recovery must receive both production locale paths")

    for name in ("application", "database"):
        if networks.get(name, {}).get("internal") is not True:
            raise PreflightError(f"network must be internal: {name}")
    if networks.get("edge-ingress", {}).get("internal") is True:
        raise PreflightError("edge ingress network must permit eventual public egress/ingress")
    if networks.get("recovery-egress", {}).get("internal") is True:
        raise PreflightError("recovery egress network must reach the immutable journal")
    if networks.get("provider-egress", {}).get("internal") is True:
        raise PreflightError("provider egress network must reach production providers")

    feature_enabled = services["backend"].get("environment", {}).get(
        "SMC_COMMUNITY_NETWORK_ENABLED"
    ) in (True, "true")
    if feature_enabled != (
        services["worker"].get("environment", {}).get("SMC_COMMUNITY_NETWORK_ENABLED")
        in (True, "true")
    ):
        raise PreflightError("backend and worker social feature gates must match")
    return {
        "feature_enabled": feature_enabled,
        "registration_invite_only": invite_only,
        "profiles": {
            "edge": "public",
            "migration": "maintenance",
            "privacy-recovery": "maintenance",
        },
        "public_bindings_when_activated": sorted(public_bindings),
        "services": sorted(service_names),
        "status": "pass",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--env-file", type=Path)
    source.add_argument("--synthetic", action="store_true")
    arguments = parser.parse_args()

    if arguments.synthetic:
        with tempfile.TemporaryDirectory(prefix="omaverstas-infra1-") as temporary:
            environment_file = _write_synthetic_environment(Path(temporary))
            result = validate_configuration(_compose_configuration(environment_file))
    else:
        environment_file = arguments.env_file.resolve()
        if not environment_file.is_file():
            raise SystemExit("production environment file does not exist")
        result = validate_configuration(_compose_configuration(environment_file))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except PreflightError as exc:
        raise SystemExit(f"INFRA-1 Compose preflight failed: {exc}") from exc
