"""Run the product ASGI app behind one explicitly identified internal edge peer."""

import ipaddress
import os

PRIVATE_EDGE_NETWORKS = tuple(
    ipaddress.ip_network(cidr) for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)


def trusted_proxy_ip(value: str | None) -> str:
    """Reject wildcard/CIDR/hostnames and require an exact private peer address."""

    if value is None:
        raise ValueError("SMC_TRUSTED_PROXY_IP is required behind the production edge")
    try:
        address = ipaddress.ip_address(value)
    except ValueError as exc:
        raise ValueError("SMC_TRUSTED_PROXY_IP must be one exact IP address") from exc
    if not isinstance(address, ipaddress.IPv4Address) or not any(
        address in network for network in PRIVATE_EDGE_NETWORKS
    ):
        raise ValueError("SMC_TRUSTED_PROXY_IP must identify one RFC1918 edge peer")
    return str(address)


def main() -> None:
    """Exec Uvicorn without accepting arbitrary client-supplied proxy headers."""

    peer = trusted_proxy_ip(os.environ.get("SMC_TRUSTED_PROXY_IP"))
    os.execv(  # noqa: S606 - replace PID 1 so container signals reach Uvicorn
        "/bin/uv",
        [
            "/bin/uv",
            "run",
            "uvicorn",
            "scale_model_collection.main:app",
            "--host",
            "0.0.0.0",  # noqa: S104 - private container interface, never a published backend port
            "--port",
            "8000",
            # Two independent pools, at most 10 connections each on this host.
            # The background image worker remains a separate, single process.
            "--workers",
            "2",
            "--proxy-headers",
            "--forwarded-allow-ips",
            peer,
            "--no-access-log",
        ],
    )


if __name__ == "__main__":
    main()
