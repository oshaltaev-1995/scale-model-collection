from __future__ import annotations

import runpy
import stat
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
INSTALLER = ROOT / "scripts" / "install_cloudflare_dns_credentials.py"


def _module() -> dict[str, object]:
    return runpy.run_path(str(INSTALLER), run_name="install_cloudflare_dns_credentials")


def test_cloudflare_token_payload_is_bounded_and_certbot_specific() -> None:
    module = _module()
    payload = module["_credential_payload"]("a_secure-zone_token_1234567890")
    assert payload == b"dns_cloudflare_api_token = a_secure-zone_token_1234567890\n"
    for invalid in ("", "short", "contains space 123456789012345", "bad\nvalue"):
        with pytest.raises(ValueError, match="unsupported format"):
            module["_credential_payload"](invalid)


def test_cloudflare_token_install_is_atomic_private_and_no_overwrite(tmp_path: Path) -> None:
    module = _module()
    secret_root = tmp_path / "secrets"
    secret_root.mkdir(mode=0o700)
    secret_root.chmod(0o700)
    target = secret_root / "cloudflare_dns.ini"
    uid = secret_root.stat().st_uid
    gid = secret_root.stat().st_gid

    module["_atomic_install"](
        target,
        b"dns_cloudflare_api_token = a_secure-zone_token_1234567890\n",
        uid=uid,
        gid=gid,
    )

    assert stat.S_IMODE(target.stat().st_mode) == 0o600
    assert target.read_text() == ("dns_cloudflare_api_token = a_secure-zone_token_1234567890\n")
    with pytest.raises(FileExistsError, match="rotation"):
        module["_atomic_install"](
            target,
            b"dns_cloudflare_api_token = another_secure_token_1234567890\n",
            uid=uid,
            gid=gid,
        )


def test_tls_activation_uses_dns01_and_keeps_certificate_outside_git() -> None:
    activation = (ROOT / "infra/production/activate-tls.sh").read_text()
    deployment = (ROOT / "infra/production/deploy-tls-certificate.sh").read_text()

    assert "--dns-cloudflare" in activation
    assert "--dns-cloudflare-credentials" in activation
    assert "certbot renew --dry-run" in activation
    assert "systemctl enable --now certbot.timer" in activation
    assert "--standalone" not in activation
    assert "--webroot" not in activation
    assert 'source_root="/etc/letsencrypt/live/${certificate_name}"' in deployment
    assert "/etc/omaverstas/tls" in deployment
    assert "DNS:omaverstas.com" in deployment
    assert "DNS:www.omaverstas.com" in deployment
    assert "DNS:mail.omaverstas.com" in deployment
    assert "postfix.service" in deployment
    assert "dovecot.service" in deployment
    assert "docker exec" in deployment
