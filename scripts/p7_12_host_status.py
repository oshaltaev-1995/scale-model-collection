#!/usr/bin/env python3
"""Read-only Linux host resource status for the initial Compose deployment."""

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "src"))

from scale_model_collection.resources import (  # noqa: E402
    collect_linux_sample,
    evaluate_resources,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="OMA VERSTAS Linux host resource status")
    parser.add_argument("--path", action="append", default=["/"])
    parser.add_argument("--samples", type=int, default=3, choices=range(1, 11))
    parser.add_argument("--interval", type=float, default=5.0)
    args = parser.parse_args()
    samples = []
    try:
        for index in range(args.samples):
            samples.append(collect_linux_sample(tuple(args.path)))
            if index + 1 < args.samples:
                time.sleep(max(0.0, args.interval))
        result = evaluate_resources(samples)
    except (OSError, RuntimeError, ValueError) as exc:
        del exc
        print(json.dumps({"status": "unavailable", "reason": "resource_check_failed"}))
        raise SystemExit(3) from None
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit({"healthy": 0, "warning": 1, "critical": 2}.get(str(result["status"]), 3))


if __name__ == "__main__":
    main()
