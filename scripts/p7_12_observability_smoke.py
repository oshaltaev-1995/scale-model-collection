#!/usr/bin/env python3
"""Offline uptime, alert-transition, log-rotation, and edge-log contract proof."""

# ruff: noqa: S101 - fail-fast contract assertions

import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "src"))

from scale_model_collection.monitoring import (  # noqa: E402
    AlertEvaluator,
    UptimeState,
    check_http_probe,
)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 - stdlib handler API
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/ok")
            self.end_headers()
            return
        if self.path == "/slow":
            time.sleep(0.1)
        try:
            self.send_response(200 if self.path == "/ok" else 503)
            self.end_headers()
        except BrokenPipeError:
            pass

    def log_message(self, _format: str, *args: object) -> None:
        del args


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    origin = f"http://127.0.0.1:{server.server_port}"
    try:
        healthy = check_http_probe(f"{origin}/ok")
        failed = check_http_probe(f"{origin}/fail")
        redirected = check_http_probe(f"{origin}/redirect")
        timed_out = check_http_probe(f"{origin}/slow", timeout_seconds=0.01)
        assert (
            healthy.ok
            and failed.status_code == 503
            and redirected.status_code == 302
            and not redirected.ok
            and timed_out.category == "timeout"
        )
        uptime = UptimeState()
        assert [uptime.observe(failed) for _ in range(3)] == [None, None, "opened"]
        assert uptime.observe(failed) is None
        assert [uptime.observe(healthy) for _ in range(2)] == [None, "recovered"]
    finally:
        server.shutdown()
        server.server_close()

    alerts = AlertEvaluator()
    assert len(alerts.evaluate({"disk": "warning"})) == 1
    assert alerts.evaluate({"disk": "warning"}) == []
    assert alerts.evaluate({"disk": "critical"})[0].event == "severity_changed"
    assert alerts.evaluate({"disk": "warning"})[0].event == "severity_changed"
    assert alerts.evaluate({"disk": None})[0].event == "recovered"

    for name in (
        "compose.yaml",
        "compose.automation.yaml",
        "compose.postgres.contract.yaml",
        "compose.secrets.contract.yaml",
    ):
        content = (ROOT / name).read_text(encoding="utf-8")
        assert 'max-size: "10m"' in content and "max-file:" in content
    nginx = (ROOT / "infra/proxy/nginx.conf").read_text(encoding="utf-8")
    assert '"request_id":"$upstream_http_x_request_id"' in nginx
    assert "$request_uri" not in nginx.split("log_format safe", 1)[1].split(";", 1)[0]
    assert "if=$loggable_request" in nginx

    evidence = {
        "alert_dedupe": "pass",
        "alert_recovery": "pass",
        "edge_log_contract": "pass",
        "log_rotation": "pass",
        "uptime_failure_debounce": "pass",
        "uptime_recovery": "pass",
        "uptime_redirect_rejected": "pass",
        "uptime_timeout": "pass",
    }
    artifact = ROOT / ".artifacts" / "p7_12_observability_smoke.json"
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(evidence, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
