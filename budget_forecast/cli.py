"""Command line: plan (from a goal), budget (from a budget), check (history only)."""
import argparse
import csv
from pathlib import Path

from . import history, plan, rates, report


def _goal(s):
    k, _, v = s.partition("=")
    k = k.strip().lower()
    if k not in rates.OUTCOMES or not v:
        raise argparse.ArgumentTypeError("use mqls=120, sals=40 or sqls=20")
    return k, float(v.replace(",", ""))


def _shares(items):
    out = {}
    for it in items or []:
        k, _, v = it.partition("=")
        out[k.strip().lower()] = float(v)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="budget_forecast", description="Forecast paid media budget from your own historical campaign results.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--history", required=True, help="CSV of past results: month, channel, spend, impressions, clicks, leads, mqls, sals, sqls")
    common.add_argument("--months", type=int, default=3, help="how many months the plan covers (default 3)")
    common.add_argument("--channels", help="comma list to include; default all with enough history")
    common.add_argument("--max-share", type=float, help="most any one channel may take, for example 0.5")
    common.add_argument("--min-share", action="append", help="channel=0.1, a floor for one channel (repeat for more)")
    common.add_argument("--test-share", type=float, default=0.0, help="share of the total held for channels with no history, for example 0.1")
    common.add_argument("--as-of", help="last month of history to use, YYYY-MM (default: the latest in the file)")
    common.add_argument("--rules", help="a different forecast-rules.json")
    common.add_argument("--out-dir", default="output/forecast")
    p = sub.add_parser("plan", parents=[common], help="how much to spend to reach a goal")
    p.add_argument("--goal", required=True, type=_goal, help="mqls=120, sals=40 or sqls=20")
    b = sub.add_parser("budget", parents=[common], help="what a budget should return")
    b.add_argument("--amount", required=True, type=float, help="total budget for the plan")
    b.add_argument("--stage", default="mqls", choices=rates.OUTCOMES)
    c = sub.add_parser("check", help="check the history file and show each channel's rates")
    c.add_argument("--history", required=True)
    a = ap.parse_args(argv)
    try:
        rows, issues = history.load(a.history)
    except ValueError as e:
        print(f"Cannot read the history: {e}")
        return 1
    if a.cmd == "check":
        for lv, m in issues:
            print(f"{lv}: {m}")
        print(f"{len(rows)} channel-months, {len({r['channel'] for r in rows})} channels, {min(r['month'] for r in rows)} to {max(r['month'] for r in rows)}" if rows else "No usable rows")
        return 1 if any(lv == "FAIL" for lv, _ in issues) else 0
    if any(lv == "FAIL" for lv, _ in issues):
        for lv, m in issues:
            if lv == "FAIL":
                print(f"FAIL: {m}")
        return 1
    rules = rates.load_rules(a.rules) if a.rules else rates.load_rules()
    chans = [c.strip().lower() for c in a.channels.split(",")] if a.channels else None
    try:
        if a.cmd == "plan":
            stage, goal = a.goal
            res = plan.run(rows, stage, goal=goal, months=a.months, channels=chans, min_share=_shares(a.min_share), max_share=a.max_share, test_share=a.test_share, as_of=a.as_of, rules=rules)
        else:
            res = plan.run(rows, a.stage, budget=a.amount, months=a.months, channels=chans, min_share=_shares(a.min_share), max_share=a.max_share, test_share=a.test_share, as_of=a.as_of, rules=rules)
    except ValueError as e:
        print(f"Cannot forecast: {e}")
        return 1
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "forecast.md").write_text(report.render(res, issues), encoding="utf-8")
    with open(out / "forecast.csv", "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows(report.csv_rows(res))
    base = res["scenarios"]["base"]
    print(f"Wrote {out / 'forecast.md'} and forecast.csv. Base case: {base['budget']:,.0f} budget, about {base['outcomes']:,.0f} {res['stage'][:-1].upper()}s.")
    return 0
