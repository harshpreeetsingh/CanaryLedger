"""Evaluate a fixed-window rollout against a simultaneous error budget."""

import argparse, csv, json, math, sys
from statistics import NormalDist


def bounds(bad, total, z):
    p = bad / total
    center = p + z * z / (2 * total)
    radius = z * math.sqrt((p * (1 - p) + z * z / (4 * total)) / total)
    return [(center + s * radius) / (1 + z * z / total) for s in (-1, 1)]


def evaluate(rows, budget=0.005, minimum=500):
    if not 0 < budget < 1 or minimum < 1:
        raise ValueError("invalid budget or sample floor")
    counts = {}
    for segment, arm, total, bad in rows:
        total, bad = int(total), int(bad)
        if (
            not segment.strip()
            or arm not in ("base", "trial")
            or not 0 <= bad <= total <= 10**12
            or total == 0
        ):
            raise ValueError("invalid arm or counts")
        pair = counts.setdefault(segment, {})
        if arm in pair:
            raise ValueError("duplicate arm")
        pair[arm] = (bad, total)
    if not counts:
        raise ValueError("no observations")
    z = NormalDist().inv_cdf(1 - 0.05 / (4 * len(counts)))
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
    return dict(decision=decision, budget_pp=100 * budget, segments=results)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv")
    p.add_argument(
        "--budget",
        type=float,
        default=0.005,
        help="absolute error-rate increase as a fraction",
    )
    p.add_argument("--minimum", type=int, default=500)
    p.add_argument(
        "--html",
        action="store_true",
        help="emit an offline HTML report instead of JSON",
    )
    args = p.parse_args()
    try:
        with open(args.csv, newline="", encoding="utf-8-sig") as f:
            rows = csv.reader(f, strict=True)
            if next(rows, None) != ["segment", "arm", "requests", "errors"]:
                raise ValueError()
            result = evaluate(rows, args.budget, args.minimum)
    except (OSError, ValueError, csv.Error):
        p.error("check CSV header, counts, segment arms and policy")
    if args.html:
        from report import render

        print(render(result))
    else:
        print(json.dumps(result, indent=2, allow_nan=False))
    return {"promote": 0, "hold": 3, "rollback": 4}[result["decision"]]


if __name__ == "__main__":
    sys.exit(main())
