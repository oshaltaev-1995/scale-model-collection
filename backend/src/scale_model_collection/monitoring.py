"""Pure uptime and alert state machines; transport activation is deliberately external."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


@dataclass(frozen=True)
class ProbeResult:
    ok: bool
    status_code: int | None
    category: str


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, *args: object, **kwargs: object) -> None:
        del args, kwargs
        return None


def check_http_probe(url: str, *, timeout_seconds: float = 3.0) -> ProbeResult:
    """Check one configured health URL without following redirects or retaining a body."""

    request = Request(url, method="GET")  # noqa: S310 - operator-configured URL, never user input
    try:
        with build_opener(_NoRedirectHandler).open(request, timeout=timeout_seconds) as response:
            status = int(response.status)
    except HTTPError as exc:
        return ProbeResult(False, exc.code, "http_failure")
    except TimeoutError:
        return ProbeResult(False, None, "timeout")
    except URLError:
        return ProbeResult(False, None, "unavailable")
    return ProbeResult(status == 200, status, "healthy" if status == 200 else "http_failure")


@dataclass
class UptimeState:
    open: bool = False
    failures: int = 0
    recoveries: int = 0

    def observe(
        self, result: ProbeResult, *, failure_threshold: int = 3, recovery_threshold: int = 2
    ) -> str | None:
        if result.ok:
            self.failures = 0
            self.recoveries += 1
            if self.open and self.recoveries >= recovery_threshold:
                self.open = False
                self.recoveries = 0
                return "recovered"
            return None
        self.recoveries = 0
        self.failures += 1
        if not self.open and self.failures >= failure_threshold:
            self.open = True
            return "opened"
        return None


@dataclass(frozen=True)
class AlertEvent:
    key: str
    event: str
    severity: str | None


class AlertEvaluator:
    """Deduplicate alert transitions without delivering to a provider."""

    def __init__(self) -> None:
        self._open: dict[str, str] = {}

    def evaluate(self, current: dict[str, str | None]) -> list[AlertEvent]:
        events: list[AlertEvent] = []
        for key in sorted(set(self._open) | set(current)):
            previous = self._open.get(key)
            severity = current.get(key)
            if severity is None and previous is not None:
                events.append(AlertEvent(key, "recovered", None))
                self._open.pop(key, None)
            elif severity is not None and previous is None:
                events.append(AlertEvent(key, "opened", severity))
                self._open[key] = severity
            elif severity is not None and previous != severity:
                events.append(AlertEvent(key, "severity_changed", severity))
                self._open[key] = severity
        return events
