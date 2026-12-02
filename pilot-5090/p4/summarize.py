"""Recompute the end-to-end speedups and clipped gains from an unmodified checker report."""
import argparse
import json
import math
import statistics
from pathlib import Path


def summarize(path):
    data = json.loads(path.read_text())
    rows = []
    for timing in data["performance"]:
        valid = timing.get("correct", False)
        speed = None
        if valid:
            speed = statistics.median(timing["baseline_seconds"]) / statistics.median(timing["candidate_seconds"])
        rows.append(dict(id=timing["id"], correct=valid, speedup=speed,
                         gain=min(1, max(0, math.log2(speed))) if valid else 0))
    count = data["performance_required"]
    # Both supplied mixes contain equal numbers of measured shapes for each family.
    return dict(checker=path.name, finished=data["finished"],
                correctness_passed=sum(r.get("passed") is True for r in data["correctness"]),
                correctness_required=data["correctness_required"], performance_required=count,
                average_gain=sum(row["gain"] for row in rows) / count if count else None,
                shapes=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("reports", type=Path, nargs="+")
    reports = parser.parse_args().reports
    print(json.dumps([summarize(path) for path in reports], indent=2))
