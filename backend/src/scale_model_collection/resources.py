"""Linux host resource collection and sustained-pressure evaluation."""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from pathlib import Path

DISK_WARNING_PERCENT = 70.0
DISK_CRITICAL_PERCENT = 85.0
MEMORY_WARNING_PERCENT = 70.0
MEMORY_CRITICAL_PERCENT = 90.0
CPU_WARNING_PERCENT = 70.0
CPU_CRITICAL_PERCENT = 90.0
SUSTAINED_SAMPLES = 3


@dataclass(frozen=True)
class ResourceSample:
    disk_percent: dict[str, float]
    memory_percent: float
    cpu_percent: float
    swap_used_bytes: int


def collect_linux_sample(paths: tuple[str, ...] = ("/",)) -> ResourceSample:
    """Read Linux procfs/statvfs without a daemon, socket, or third-party agent."""

    memory = _read_meminfo(Path("/proc/meminfo"))
    load_one = float(Path("/proc/loadavg").read_text(encoding="utf-8").split()[0])
    cpus = os.cpu_count() or 1
    filesystems: dict[int, tuple[str, float]] = {}
    for raw_path in paths:
        path = str(Path(raw_path).resolve())
        device = os.stat(path).st_dev
        stats = os.statvfs(path)
        total = stats.f_blocks * stats.f_frsize
        available = stats.f_bavail * stats.f_frsize
        percent = 0.0 if total == 0 else (total - available) / total * 100
        filesystems.setdefault(device, (path, round(percent, 2)))
    total_memory = memory["MemTotal"]
    available_memory = memory["MemAvailable"]
    return ResourceSample(
        disk_percent={path: percent for path, percent in filesystems.values()},
        memory_percent=round((total_memory - available_memory) / total_memory * 100, 2),
        cpu_percent=round(min(load_one / cpus * 100, 999.0), 2),
        swap_used_bytes=max(0, (memory["SwapTotal"] - memory["SwapFree"]) * 1024),
    )


def evaluate_resources(samples: list[ResourceSample]) -> dict[str, object]:
    """Classify disk immediately and memory/CPU only after a bounded sustained window."""

    if not samples:
        return {"status": "unavailable", "reason": "no_samples"}
    latest = samples[-1]
    disk_peak = max(latest.disk_percent.values(), default=0.0)
    window = samples[-SUSTAINED_SAMPLES:]
    sustained = len(window) == SUSTAINED_SAMPLES
    memory_floor = min((sample.memory_percent for sample in window), default=0.0)
    cpu_floor = min((sample.cpu_percent for sample in window), default=0.0)
    reasons: list[str] = []
    level = 0
    if disk_peak >= DISK_CRITICAL_PERCENT:
        level = 2
        reasons.append("disk_critical")
    elif disk_peak >= DISK_WARNING_PERCENT:
        level = max(level, 1)
        reasons.append("disk_warning")
    if sustained and memory_floor >= MEMORY_CRITICAL_PERCENT:
        level = 2
        reasons.append("memory_critical")
    elif sustained and memory_floor >= MEMORY_WARNING_PERCENT:
        level = max(level, 1)
        reasons.append("memory_warning")
    if sustained and cpu_floor >= CPU_CRITICAL_PERCENT:
        level = 2
        reasons.append("cpu_critical")
    elif sustained and cpu_floor >= CPU_WARNING_PERCENT:
        level = max(level, 1)
        reasons.append("cpu_warning")
    if latest.swap_used_bytes > 0:
        level = max(level, 1)
        reasons.append("swap_in_use")
    return {
        "status": ("healthy", "warning", "critical")[level],
        "reasons": reasons,
        "sample": asdict(latest),
        "sustained_samples": len(window),
    }


def _read_meminfo(path: Path) -> dict[str, int]:
    values: dict[str, int] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        key, raw = line.split(":", 1)
        values[key] = int(raw.strip().split()[0])
    for required in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree"):
        if required not in values:
            raise RuntimeError(f"Linux memory signal unavailable: {required}")
    return values
