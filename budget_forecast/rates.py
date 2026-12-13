"""Turn history into funnel rates and cost per outcome for each channel, with a low, base and high case.

Every rate is a pooled total (for example all MQLs divided by all leads), over the months that are old enough to be trusted:
a recent month has not had time to turn its leads into sales accepted or sales qualified leads, so those rates leave it out."""
import json
from pathlib import Path

from .history import month_index, shift

RULES_FILE = Path(__file__).resolve().parent.parent / "rules" / "forecast-rules.json"
OUTCOMES = ("mqls", "sals", "sqls")
LABEL = {"mqls": "marketing qualified leads (MQLs)", "sals": "sales accepted leads (SALs)", "sqls": "sales qualified leads (SQLs)"}


def load_rules(path=RULES_FILE):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def percentile(vals, p):
    v = sorted(vals)
    if not v:
        return None
    if len(v) == 1:
        return v[0]
    k = (len(v) - 1) * p / 100
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def _sum(rows, f):
    vals = [r[f] for r in rows if r[f] is not None]
    return sum(vals) if vals else None


def _ratio(rows, num, den):
    """Pooled ratio over rows where both are recorded."""
    ok = [r for r in rows if r[num] is not None and r[den] not in (None, 0)]
    d = sum(r[den] for r in ok)
    return (sum(r[num] for r in ok) / d, len(ok)) if d else (None, 0)


def channel_rates(rows, channel, as_of, rules):
    """Funnel rates and cost per outcome for one channel."""
    look = rules["lookback_months"]
    start = shift(as_of, -(look - 1))
    mine = [r for r in rows if r["channel"] == channel and start <= r["month"] <= as_of]
    mine.sort(key=lambda r: r["month"])
    out = {"channel": channel, "months": len(mine), "first": mine[0]["month"] if mine else None, "last": mine[-1]["month"] if mine else None,
           "spend": _sum(mine, "spend") or 0.0, "max_month_spend": max((r["spend"] or 0 for r in mine), default=0.0), "notes": []}

    def mature(stage):
        lag = rules["maturity_months"].get(stage, 0)
        cut = shift(as_of, -lag) if lag else as_of
        return [r for r in mine if r["month"] <= cut] if not lag else [r for r in mine if month_index(r["month"]) <= month_index(as_of) - lag]
    rate = {}
    rate["cpm"] = None
    ok = [r for r in mine if r["impressions"]]
    if ok and sum(r["spend"] or 0 for r in ok):
        rate["cpm"] = sum(r["spend"] or 0 for r in ok) / sum(r["impressions"] for r in ok) * 1000
    rate["ctr"], _ = _ratio(mine, "clicks", "impressions")
    rate["cvr"], _ = _ratio(mine, "leads", "clicks")
    rate["l2m"], _ = _ratio(mature("mqls"), "mqls", "leads")
    rate["m2s"], n_ms = _ratio(mature("sals"), "sals", "mqls")
    rate["s2q"], n_sq = _ratio(mature("sqls"), "sqls", "sals")
    out["rates"] = rate
    out["mature_months"] = {s: len(mature(s)) for s in OUTCOMES}
    cost = {}
    for s in OUTCOMES:
        use = mature(s)
        o = _sum(use, s)
        sp = sum(r["spend"] or 0 for r in use if r[s] is not None)
        cost[s] = {"base": sp / o if o else None, "outcomes": o or 0, "months": len([r for r in use if r[s] is not None])}
        series = [(r["spend"] or 0) / r[s] for r in use if r[s] not in (None, 0) and r["spend"]]
        c = cost[s]
        if len(series) >= rules["scenario_min_periods"]:
            c["conservative"] = percentile(series, rules["scenario_percentiles"]["conservative"])
            c["optimistic"] = percentile(series, rules["scenario_percentiles"]["optimistic"])
            c["thin"] = False
        elif series:
            c["conservative"], c["optimistic"], c["thin"] = max(series), min(series), True
        else:
            c["conservative"] = c["optimistic"] = None
            c["thin"] = True
        zero = len([r for r in use if r[s] == 0])
        if zero:
            out["notes"].append(f"{zero} month(s) with no {s.upper()[:-1]}s")
    out["cost"] = cost
    pip, sq = _sum(mature("sqls"), "pipeline"), _sum([r for r in mature("sqls") if r["pipeline"] is not None], "sqls")
    out["pipeline_per_sql"] = pip / sq if pip and sq else None
    return out


def eligibility(rates, stage, rules):
    c = rates["cost"][stage]
    if not c["base"]:
        return False, f"no {stage.upper()[:-1]}s recorded in the usable months"
    if c["months"] < rules["min_periods"]:
        return False, f"only {c['months']} usable month(s); needs {rules['min_periods']}"
    if c["outcomes"] < rules["min_outcomes"]:
        return False, f"only {c['outcomes']:g} {stage.upper()[:-1]}s in the usable months; needs {rules['min_outcomes']}"
    return True, ""
