"""Offline uptime debounce, alert dedupe, and Linux resource policy tests."""

import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from scale_model_collection.monitoring import AlertEvaluator, UptimeState, check_http_probe
from scale_model_collection.resources import ResourceSample, evaluate_resources


class ProbeHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 - stdlib handler API
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/ok")
            self.end_headers()
            return
        if self.path == "/slow":
            time.sleep(0.1)
        status = 200 if self.path == "/ok" else 503
        try:
            self.send_response(status)
            self.end_headers()
        except BrokenPipeError:
            pass

    def log_message(self, _format: str, *args: object) -> None:
        del args


def test_offline_uptime_checker_handles_success_failure_timeout_and_recovery() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), ProbeHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = f"http://127.0.0.1:{server.server_port}"
    try:
        assert check_http_probe(f"{origin}/ok").ok
        assert check_http_probe(f"{origin}/fail").status_code == 503
        assert check_http_probe(f"{origin}/redirect").status_code == 302
        assert check_http_probe(f"{origin}/slow", timeout_seconds=0.01).category == "timeout"
        state = UptimeState()
        failed = check_http_probe(f"{origin}/fail")
        assert state.observe(failed) is None
        assert state.observe(failed) is None
        assert state.observe(failed) == "opened"
        assert state.observe(failed) is None
        healthy = check_http_probe(f"{origin}/ok")
        assert state.observe(healthy) is None
        assert state.observe(healthy) == "recovered"
    finally:
        server.shutdown()
        server.server_close()


def test_alert_evaluator_deduplicates_and_reports_severity_changes_and_recovery() -> None:
    evaluator = AlertEvaluator()

    assert [event.event for event in evaluator.evaluate({"disk": "warning"})] == ["opened"]
    assert evaluator.evaluate({"disk": "warning"}) == []
    changed = evaluator.evaluate({"disk": "critical"})
    assert [(event.event, event.severity) for event in changed] == [
        ("severity_changed", "critical")
    ]
    changed = evaluator.evaluate({"disk": "warning"})
    assert [(event.event, event.severity) for event in changed] == [("severity_changed", "warning")]
    assert [event.event for event in evaluator.evaluate({"disk": None})] == ["recovered"]


def test_resource_policy_requires_sustained_memory_and_cpu_but_disk_is_immediate() -> None:
    spike = ResourceSample({"/": 10}, 95, 95, 0)
    assert evaluate_resources([spike])["status"] == "healthy"

    sustained = [ResourceSample({"/": 10}, 72, 75, 0) for _ in range(3)]
    result = evaluate_resources(sustained)
    assert result["status"] == "warning"
    assert result["reasons"] == ["memory_warning", "cpu_warning"]

    critical_disk = evaluate_resources([ResourceSample({"/": 86}, 10, 10, 0)])
    assert critical_disk["status"] == "critical"
    assert critical_disk["reasons"] == ["disk_critical"]

    recovered = evaluate_resources([ResourceSample({"/": 10}, 10, 10, 0) for _ in range(3)])
    assert recovered["status"] == "healthy"
