"""Offline interval plot with a common scale across cohorts."""

from html import escape


def render(data):
    budget = data["budget_pp"]
    extent = (
        max(
            [budget]
            + [abs(x) for row in data["segments"] for x in row.get("interval_pp", [])]
        )
        * 1.15
    )

    def pct(x):
        return 50 + 50 * x / extent

    def plot(row):
        title = escape(row["segment"])
        decision = row["decision"]
        details = escape(row["reason"])
        graphic = ""
        if "delta_pp" in row:
            low, high = row["interval_pp"]
            delta = row["delta_pp"]
            details += f" · {delta:+.3f} pp ({low:+.3f} to {high:+.3f})"
            graphic = f"""<div class="track"><i style="left:{pct(budget)}%"></i><b style="left:{pct(low)}%;width:{pct(high)-pct(low)}%"></b><em style="left:{pct(delta)}%"></em></div>"""
        return f'<section class="{decision}"><strong>{title}</strong><span>{decision}</span>{graphic}<p>{details}</p></section>'

    return f"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
    <title>CanaryLedger · Release decision</title><style>
    body{{margin:8vh auto;padding:0 6vw;max-width:840px;background:#0c131b;color:#e9eff6;font:16px/1.55 system-ui}}
    header,span{{font:600 13px monospace;letter-spacing:.1em;text-transform:uppercase}}
    h1{{font-size:clamp(34px,6vw,60px);letter-spacing:-.05em;margin:24px 0 0}}
    .promote{{--ink:#60e0bd}}.hold{{--ink:#f8ca74}}.rollback{{--ink:#ff897e}}
    h1,span{{color:var(--ink)}}span{{float:right;margin:6px 0}}
    p{{color:#b6c1d1;font-variant-numeric:tabular-nums}}
    section{{border-top:1px solid #324150;padding:24px 0;overflow-wrap:anywhere}}
    strong{{font-size:21px}}.track{{position:relative;height:32px;margin:18px 0;background:linear-gradient(90deg,transparent 49.9%,#708095 50%,transparent 50.1%),#141f2b}}
    i,b,em{{position:absolute}}i{{height:100%;border-left:2px dashed #ffcc78}}
    b{{background:var(--ink);top:14px;height:4px}}em{{top:9px;margin-left:-7px;width:14px;height:14px;border-radius:50%;background:var(--ink)}}
    </style><header>CanaryLedger / Release check</header><h1 class="{data['decision']}">{dict(rollback='Roll back',promote='Promote',hold='Hold')[data['decision']]}</h1>
    <p>Trial minus baseline error rate in percentage points. The center line marks zero. The dashed line marks the +{budget:g} pp budget. Each dot shows the estimate and each bar shows its uncertainty interval.</p>
    {''.join(map(plot,data['segments']))}</html>"""
