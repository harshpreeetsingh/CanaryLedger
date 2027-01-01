# CanaryLedger

CanaryLedger decides whether a staged release should be promoted, held, or rolled back. It compares baseline and trial error counts **inside each segment**, so a drop in the overall error rate cannot hide a regression on one platform or cohort.

The tool reads a CSV, writes a JSON decision or an offline HTML report, and exits with a status code. It never changes a deployment.

## Why segment gates

A release can look healthy in aggregate while breaking one group of customers. In the bundled [synthetic rollout](rollout.csv), total errors fall from 10,000 to 6,700 per million requests, but mobile errors rise from 1% to 4%. The lower bound of that increase is still above the default 0.5 percentage-point budget, so the process exits with 4. The full output is in [decision.json](decision.json).

## Run

Python 3.9+; no third-party packages.

```sh
python3 canary.py rollout.csv --budget 0.005
python3 canary.py rollout.csv --html > review.html
python3 -m unittest
```

CSV columns must be `segment,arm,requests,errors`. Each segment needs a `base` row and a `trial` row. `--budget` is the allowed absolute error-rate increase as a fraction (default `0.005`). `--minimum` is the request floor on each arm (default `500`).

| Exit | Decision | Condition |
|---|---|---|
| 0 | Promote | Every segment clears the budget |
| 2 | Invalid | Malformed input, duplicate arm, or invalid policy |
| 3 | Hold | Missing arm, sample floor, or an interval that crosses the budget |
| 4 | Roll back | At least one sufficiently sampled segment exceeds the budget across its interval |

Open `review.html` in a browser. The report loads no external resources. Treat segment labels as private.

## Design decisions

- **Wilson intervals, not a normal approximation of the difference.** Error rates near 0 or 1 need bounds that stay inside `[0, 1]`.
- **Bonferroni across both arms of every segment.** The family error rate is 5%. Wider intervals make a promote or rollback harder, which is the conservative choice for a gate.
- **Compare opposite interval endpoints.** `trial_low - base_high` and `trial_high - base_low` give a conservative band for the difference without assuming a joint model.
- **Three-way decisions.** Promote only when the whole interval sits at or below the budget. Roll back only when the whole interval sits above it. Anything else holds.
- **Unrounded comparisons.** JSON rates are rounded for reading; the decision uses the raw bounds.
- **One look at a fixed horizon.** Segments and the budget should be declared before the counts are inspected.

## Limitations

- A segment missing from both arms is invisible.
- Traffic must be comparable and randomized, with independent outcomes. Repeated checks, correlated retries, or a shift in mix can invalidate the intervals.
- Counts are a single snapshot. The tool does not read metrics systems or apply a rollout.
- Labels are copied into the HTML report after escaping; do not put secrets in segment names.

## Community

[Join the Discord](https://discord.gg/yzRuSd8bgT) for setup help, troubleshooting and ideas. Mention **CanaryLedger** in **#app-support**. Use GitHub Issues for reproducible bugs and report security concerns privately.

## License

MIT. See [LICENSE](LICENSE).
