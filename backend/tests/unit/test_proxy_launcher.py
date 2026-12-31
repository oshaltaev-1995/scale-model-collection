"""Fail-closed trusted-edge startup policy."""

import os

import pytest
from scripts.run_behind_proxy import main, trusted_proxy_ip


@pytest.mark.parametrize(
    "value",
    [
        None,
        "*",
        "172.29.77.0/28",
        "proxy",
        "127.0.0.1",
        "8.8.8.8",
        "0.0.0.0",  # noqa: S104 - rejection input
        "::",
        "192.0.2.1",
        "198.51.100.1",
        "fe80::1",
    ],  # noqa: S104 - rejection inputs
)
def test_rejects_non_exact_or_untrusted_proxy(value: str | None) -> None:
    with pytest.raises(ValueError, match="SMC_TRUSTED_PROXY_IP"):
        trusted_proxy_ip(value)


def test_accepts_one_private_edge_peer() -> None:
    assert trusted_proxy_ip("172.29.77.2") == "172.29.77.2"


def test_launcher_limits_uvicorn_trust_and_disables_raw_access_log(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SMC_TRUSTED_PROXY_IP", "172.29.77.2")
    observed: list[str] = []

    def capture_exec(path: str, argv: list[str]) -> None:
        assert path == "/bin/uv"
        observed.extend(argv)
        raise RuntimeError("captured")

    monkeypatch.setattr(os, "execv", capture_exec)
    with pytest.raises(RuntimeError, match="captured"):
        main()
    assert observed[observed.index("--forwarded-allow-ips") + 1] == "172.29.77.2"
    assert observed.count("--workers") == 1
    assert observed[observed.index("--workers") + 1] == "2"
    assert "--no-access-log" in observed
    assert "--proxy-headers" in observed
