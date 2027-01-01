"""Evaluate a fixed-window rollout against a simultaneous error budget."""

import argparse
import csv
import json
import math
import sys
from statistics import NormalDist

HEADER = ["segment", "arm", "requests", "errors"]
ARMS = ("base", "trial")
MAX_COUNT = 10**12
FAMILY_ERROR = 0.05


def bounds(bad, total, z):
    p = bad / total
    center = p + z * z / (2 * total)
    radius = z * math.sqrt((p * (1 - p) + z * z / (4 * total)) / total)
    scale = 1 + z * z / total
    return [(center + s * radius) / scale for s in (-1, 1)]


def _require_finite_budget(budget):
    if isinstance(budget, bool) or not isinstance(budget, (int, float)):
        raise ValueError("budget must be a number between 0 and 1")
    budget = float(budget)
    if not math.isfinite(budget) or not 0 < budget < 1:
        raise ValueError("budget must be a number between 0 and 1")
    return budget


def _require_minimum(minimum):
    if isinstance(minimum, bool) or not isinstance(minimum, int) or minimum < 1:
        raise ValueError("minimum must be an integer >= 1")
    return minimum


def parse_count(value, field):
    if isinstance(value, bool):
        raise ValueError(f"{field} must be an integer")
    if isinstance(value, int):
        count = value
    elif isinstance(value, str):
        text = value.strip()
        if not text or any(ch < "0" or ch > "9" for ch in text):
            raise ValueError(f"{field} must be an integer")
        count = int(text)
    else:
        raise ValueError(f"{field} must be an integer")
    if count > MAX_COUNT:
        raise ValueError(f"{field} exceeds {MAX_COUNT}")
    return count


def _normalize_row(row, index=None):
    where = f"row {index}: " if index is not None else ""
    if not isinstance(row, (list, tuple)) or len(row) != 4:
        raise ValueError(f"{where}expected segment, arm, requests, errors")
    segment, arm, total, bad = row
    if not isinstance(segment, str) or not isinstance(arm, str):
        raise ValueError(f"{where}segment and arm must be strings")
    segment = segment.strip()
    arm = arm.strip()
    if not segment:
        raise ValueError(f"{where}segment is empty")
    if arm not in ARMS:
        raise ValueError(f"{where}arm must be base or trial")
    try:
        total = parse_count(total, "requests")
        bad = parse_count(bad, "errors")
    except ValueError as exc:
        raise ValueError(f"{where}{exc}") from exc
    if total == 0:
        raise ValueError(f"{where}requests must be positive")
    if bad > total:
        raise ValueError(f"{where}errors cannot exceed requests")
    return segment, arm, total, bad


def evaluate(rows, budget=0.005, minimum=500):
    budget = _require_finite_budget(budget)
    minimum = _require_minimum(minimum)
    counts = {}
    for index, row in enumerate(rows, start=1):
        segment, arm, total, bad = _normalize_row(row, index)
        pair = counts.setdefault(segment, {})
        if arm in pair:
            raise ValueError(f"duplicate {arm} arm for segment {segment!r}")
        pair[arm] = (bad, total)
    if not counts:
        raise ValueError("no observations")

    # Two-sided Wilson bounds on both arms of every segment, Bonferroni-adjusted.
    z = NormalDist().inv_cdf(1 - FAMILY_ERROR / (4 * len(counts)))
    results = []
    for segment, pair in sorted(counts.items()):
        item = {"segment": segment, "decision": "hold", "reason": "missing arm"}
        results.append(item)
        if len(pair) != 2:
            continue
        (b, n), (t, m) = pair["base"], pair["trial"]
        bl, bh = bounds(b, n, z)
        tl, th = bounds(t, m, z)
        low, high = tl - bh, th - bl
        item.update(
            delta_pp=round(100 * (t / m - b / n), 5),
            interval_pp=[round(100 * x, 5) for x in (low, high)],
            requests=[n, m],
        )
        if min(n, m) < minimum:
            item.update(reason="sample floor")
        elif low > budget:
            item.update(decision="rollback", reason="above budget")
        elif high <= budget:
            item.update(decision="promote", reason="within budget")
        else:
            item.update(reason="uncertain")
    decision = max(
        (r["decision"] for r in results), key=["promote", "hold", "rollback"].index
    )
    return {
        "decision": decision,
        "budget_pp": 100 * budget,
        "minimum": minimum,
        "segments": results,
    }


def load_rows(path):
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle, strict=True)
        header = next(reader, None)
        if header is None or [cell.strip() for cell in header] != HEADER:
            raise ValueError("CSV header must be segment,arm,requests,errors")
        rows = []
        for line_no, row in enumerate(reader, start=2):
            if not row or all(not cell.strip() for cell in row):
                continue
            if len(row) != 4:
                raise ValueError(f"row {line_no}: expected 4 columns, got {len(row)}")
            rows.append(row)
        return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv")
    parser.add_argument(
        "--budget",
        type=float,
        default=0.005,
        help="absolute error-rate increase as a fraction",
    )
    parser.add_argument(
        "--minimum",
        type=int,
        default=500,
        help="minimum requests required on each arm",
    )
    parser.add_argument(
        "--html",
        action="store_true",
        help="emit an offline HTML report instead of JSON",
    )
    args = parser.parse_args()
    try:
        result = evaluate(load_rows(args.csv), args.budget, args.minimum)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    if args.html:
        from report import render

        print(render(result))
    else:
        print(json.dumps(result, indent=2, allow_nan=False))
    return {"promote": 0, "hold": 3, "rollback": 4}[result["decision"]]


if __name__ == "__main__":
    sys.exit(main())
