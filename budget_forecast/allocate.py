"""Split a budget across channels, and find the budget a goal needs.

Each channel returns outcomes at a steady cost until its spend passes the highest it has been tested at (plus headroom). Beyond that
the cost per outcome rises, because the next click or lead is usually harder to win. The size of that rise is a cautious assumption in
rules/forecast-rules.json, not something measured. One rule is applied: no channel gets more than max_share of the total."""


def outcomes(spend, cost, free_cap, penalty):
    if spend <= 0 or not cost:
        return 0.0
    over = max(0.0, spend / free_cap - 1) if free_cap else 0.0
    return spend / (cost * (1 + penalty * over))


def allocate(budget, chans, rules, min_share=None, max_share=None):
    """chans: [{channel, cost, free_cap}] (free_cap is spend over the whole plan). Returns {channel: spend}.
    Greedy by marginal outcomes: with outcomes that flatten as spend grows, this is the best split."""
    max_share = rules["max_share"] if max_share is None else max_share
    pen = rules["penalty"]
    min_share = min_share or {}
    spend = {c["channel"]: 0.0 for c in chans}
    left = float(budget)
    for c in chans:
        floor = min(budget * min_share.get(c["channel"], 0.0), budget * max_share, left)
        spend[c["channel"]] += floor
        left -= floor
    step = max(50.0, budget / 800)
    while left > 1e-9:
        inc = min(step, left)
        best, gain = None, 0.0
        for c in chans:
            s = spend[c["channel"]]
            if s + inc > budget * max_share + 1e-9:
                continue
            g = outcomes(s + inc, c["cost"], c["free_cap"], pen) - outcomes(s, c["cost"], c["free_cap"], pen)
            if g > gain + 1e-12:
                best, gain = c["channel"], g
        if best is None:
            break
        spend[best] += inc
        left -= inc
    return spend, left


def total_outcomes(spend, chans, rules):
    return sum(outcomes(spend[c["channel"]], c["cost"], c["free_cap"], rules["penalty"]) for c in chans)


def budget_for_goal(goal, chans, rules, min_share=None, max_share=None, cap=None):
    """Smallest budget whose best split reaches the goal. Returns (budget, spend, reached)."""
    lo, hi = 0.0, max(goal * min(c["cost"] for c in chans) * 4, 1000.0)
    for _ in range(60):
        sp, left = allocate(hi, chans, rules, min_share, max_share)
        if total_outcomes(sp, chans, rules) >= goal or hi > 5e9:
            break
        hi *= 2
    else:
        pass
    for _ in range(45):
        mid = (lo + hi) / 2
        sp, _ = allocate(mid, chans, rules, min_share, max_share)
        if total_outcomes(sp, chans, rules) >= goal:
            hi = mid
        else:
            lo = mid
    sp, _ = allocate(hi, chans, rules, min_share, max_share)
    return hi, sp, total_outcomes(sp, chans, rules) >= goal * 0.999
