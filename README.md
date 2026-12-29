# CanaryLedger

A release can look healthy overall while breaking one group of customers. This CLI gates a rollout using paired baseline and trial error counts for each segment.

## Reproduce a rollback

Run with Python 3.9+ and no packages.

```sh
python3 canary.py rollout.csv --budget 0.005
```

In the [synthetic rollout](rollout.csv), total errors fall from 10,000 to 6,700 per million requests. Mobile errors rise from 1% to 4%. Even the lower bound of the estimated increase exceeds the allowed 0.5 percentage points. The process exits with 4. Inspect the [full decision](decision.json).

| Exit | Decision | Condition |
|---|---|---|
| 0 | Promote | Every segment clears the budget |
| 2 | Invalid | Malformed input, duplicate arm or invalid policy |
| 3 | Hold | Missing arm, under 500 observations per arm by default, or uncertainty crossing the budget |
| 4 | Roll back | At least one sufficiently sampled segment exceeds the budget across its interval |

## Design limits

Supply one row per segment and arm with positive requests and errors between zero and requests. Predeclare segments and inspect once at a fixed horizon. The program cannot detect a segment missing from both arms. Use comparable randomized traffic with independent outcomes. Repeated checks, correlated retries and shifts in traffic can invalidate inference.

The tool builds Wilson intervals with a Bonferroni adjustment across both arms of every segment at a nominal family error rate of 5%. Subtracting opposite endpoints gives a conservative comparison using approximate intervals. Decisions use unrounded values. The tool emits JSON and never changes a deployment.

Run `python3 -m unittest` to test the decision rules.

## Offline visual report

Run `python3 canary.py rollout.csv --html > review.html` and open the file in a browser. The report uses no external resources. Exit codes are unchanged. Treat labels in the report as private.

## Community

[Join the Discord](https://discord.gg/yzRuSd8bgT) for setup help, troubleshooting and ideas. Mention **CanaryLedger** in **#app-support**. Use GitHub Issues for reproducible bugs and report security concerns privately.
