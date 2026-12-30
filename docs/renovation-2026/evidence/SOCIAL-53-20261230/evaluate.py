"""Use PYTHONPATH=backend/src. No running server, user data or network required."""

import json
from collections import Counter
from pathlib import Path

from scale_model_collection.moderation_text import explicit_attack, needs_attention


def evaluate(file: Path) -> Counter[tuple[str, str]]:
    counts: Counter[tuple[str, str]] = Counter()
    for line in file.read_text(encoding="utf-8").splitlines():
        case = json.loads(line)
        text = case["text"]
        result = "pass"
        if explicit_attack(text):
            result = "rewrite"
        elif needs_attention(text):
            result = "review"
        counts[case["expected"], result] += 1
    return counts


if __name__ == "__main__":
    total: Counter[tuple[str, str]] = Counter()
    for name in ("holdout", "blind", "last"):
        stats = evaluate(Path(__file__).with_name(f"{name}.jsonl"))
        total.update(stats)
        print(name, stats)
    print("total", total)
    if total["allow", "rewrite"] or total["allow", "review"]:
        raise SystemExit("Unexpected warning for ordinary wording")
