"""Put it together: history in, a budget split and a projected funnel out. Reverse mode starts from a goal, forward mode from a budget."""
from . import allocate as al
from . import rates as rt
from .history import month_index

SCEN = ("conservative", "base", "optimistic")


def funnel(rate, stage, n):
    """Volumes at each step implied by n outcomes at `stage`, from the channel's own rates. None where the history cannot say."""
    r = rate
    f = {"mqls": None, "sals": None, "sqls": None, "leads": None, "clicks": None, "impressions": None}
    div = lambda a, b: a / b if a is not None and b else None
    mul = lambda a, b: a * b if a is not None and b is not None else None
    if stage == "mqls":
        f["mqls"] = n
    elif stage == "sals":
        f["sals"], f["mqls"] = n, div(n, r["m2s"])
    else:
        f["sqls"], f["sals"] = n, div(n, r["s2q"])
        f["mqls"] = div(f["sals"], r["m2s"])
    f["sals"] = f["sals"] if f["sals"] is not None else mul(f["mqls"], r["m2s"])
    f["sqls"] = f["sqls"] if f["sqls"] is not None else mul(f["sals"], r["s2q"])
    f["leads"] = div(f["mqls"], r["l2m"])
    f["clicks"] = div(f["leads"], r["cvr"])
    f["impressions"] = div(f["clicks"], r["ctr"])
    return f


def run(rows, stage, goal=None, budget=None, months=3, channels=None, min_share=None, max_share=None, test_share=0.0, as_of=None, rules=None):
    rules = rules or rt.load_rules()
    as_of = as_of or max(r["month"] for r in rows)
    names = sorted({r["channel"] for r in rows})
    wanted = [c for c in names if not channels or c in channels]
    rates = {c: rt.channel_rates(rows, c, as_of, rules) for c in wanted}
    eligible, excluded = {}, {}
    for c, rr in rates.items():
        ok, why = rt.eligibility(rr, stage, rules)
        (eligible if ok else excluded)[c] = rr if ok else why
    if not eligible:
        raise ValueError("no channel has enough history for this goal: " + "; ".join(f"{c}: {w}" for c, w in excluded.items()))
    notes = []
    ms = rules["max_share"] if max_share is None else max_share
    if len(eligible) * ms < 1 - 1e-9:
        notes.append(f"Only {len(eligible)} channel(s) have enough history, so a {ms * 100:.0f}% share limit would leave part of the budget unplaced. The limit was raised to {100 / len(eligible):.0f}% for this run.")
        max_share = 1 / len(eligible)
    res = {"notes": notes, "stage": stage, "as_of": as_of, "months": months, "rates": rates, "excluded": excluded, "eligible": list(eligible),
           "test_share": test_share, "mode": "goal" if goal else "budget", "goal": goal, "scenarios": {}, "rules": rules}

    def chans(scn):
        out = []
        for c, rr in eligible.items():
            cost = rr["cost"][stage]
            out.append({"channel": c, "cost": cost.get(scn) or cost["base"], "free_cap": max(rr["max_month_spend"], 1.0) * rules["headroom"] * months})
        return out
    work_share = 1 - test_share
    for scn in SCEN:
        ch = chans(scn)
        if goal:
            b, sp, reached = al.budget_for_goal(goal, ch, rules, min_share, max_share)
            res["scenarios"][scn] = {"budget": b / work_share, "working": b, "spend": sp, "outcomes": al.total_outcomes(sp, ch, rules), "reached": reached}
        else:
            work = budget * work_share
            sp, _ = al.allocate(work, ch, rules, min_share, max_share)
            res["scenarios"][scn] = {"budget": budget, "working": work, "spend": sp, "outcomes": al.total_outcomes(sp, ch, rules), "reached": True}
    base_ch = chans("base")
    res["base_chans"] = {c["channel"]: c for c in base_ch}
    # the recommended split is the base case; show the same split under the low and high cases too
    sp = res["scenarios"]["base"]["spend"]
    rows_out = []
    for c in base_ch:
        s = sp[c["channel"]]
        o = al.outcomes(s, c["cost"], c["free_cap"], rules["penalty"])
        rr = rates[c["channel"]]
        rows_out.append({"channel": c["channel"], "spend": s, "share": s / res["scenarios"]["base"]["working"] if res["scenarios"]["base"]["working"] else 0,
                         "outcomes": o, "cost": s / o if o else None, "beyond": s > c["free_cap"] + 1e-6, "free_cap": c["free_cap"],
                         "funnel": funnel(rr["rates"], stage, o), "pipeline": (o * (rr["rates"]["s2q"] if stage == "sals" else 1) * rr["pipeline_per_sql"]) if rr["pipeline_per_sql"] and stage == "sqls" else None})
    res["table"] = sorted(rows_out, key=lambda r: -r["spend"])
    fixed = {}
    for scn in ("conservative", "optimistic"):
        ch = chans(scn)
        fixed[scn] = al.total_outcomes(sp, ch, rules)
    res["fixed_split_outcomes"] = fixed
    return res
