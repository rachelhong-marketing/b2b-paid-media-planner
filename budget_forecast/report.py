"""Write the forecast as a plain markdown report."""
from .rates import LABEL

D = lambda v: f"${v:,.0f}"
N = lambda v: "n/a" if v is None else f"{v:,.0f}"
P = lambda v: "n/a" if v is None else f"{v * 100:.1f}%"
SHORT = {"mqls": "MQLs", "sals": "SALs", "sqls": "SQLs"}


def render(res, history_issues):
    st = SHORT[res["stage"]]
    sc = res["scenarios"]
    base = sc["base"]
    L = ["# Paid media budget forecast", ""]
    if res["mode"] == "goal":
        L += [f"**To reach {res['goal']:,.0f} {st} in {res['months']} month(s), plan about {D(base['budget'])}** "
              f"(a range of {D(sc['optimistic']['budget'])} to {D(sc['conservative']['budget'])}).", ""]
    else:
        L += [f"**A budget of {D(base['budget'])} over {res['months']} month(s) should return about {N(base['outcomes'])} {st}** "
              f"(a range of {N(sc['conservative']['outcomes'])} to {N(sc['optimistic']['outcomes'])}).", ""]
    L += ["This is a projection from your own past results, not a promise. The range comes from how much each channel's cost moved from month to month. "
          f"Based on history up to {res['as_of']}.", ""]
    for n in res.get("notes", []):
        L += [f"**Note:** {n}", ""]
    L += ["## Budget by channel (base case)", "",
          f"| Channel | Spend | Share | Impressions | Clicks | Leads | MQLs | SALs | SQLs | Cost per {st[:-1]} | Within tested range? |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in res["table"]:
        f = r["funnel"]
        L.append(f"| {r['channel']} | {D(r['spend'])} | {r['share'] * 100:.0f}% | {N(f['impressions'])} | {N(f['clicks'])} | {N(f['leads'])} | {N(f['mqls'])} | {N(f['sals'])} | {N(f['sqls'])} | {D(r['cost']) if r['cost'] else 'n/a'} | {'No: above the highest month you have run (' + D(r['free_cap']) + ' for the plan)' if r['beyond'] else 'Yes'} |")
    tot = {k: sum((r["funnel"][k] or 0) for r in res["table"]) for k in ("impressions", "clicks", "leads", "mqls", "sals", "sqls")}
    L.append(f"| **Total (channels with history)** | **{D(base['working'])}** | 100% | {N(tot['impressions'])} | {N(tot['clicks'])} | {N(tot['leads'])} | {N(tot['mqls'])} | {N(tot['sals'])} | {N(tot['sqls'])} | {D(base['working'] / base['outcomes']) if base['outcomes'] else 'n/a'} | |")
    L += ["", "Impressions, clicks, leads and later stages are worked back from each channel's own past rates. A channel that sells leads directly (no impressions or clicks in the history) shows n/a for those.", ""]
    zero = [r["channel"] for r in res["table"] if r["spend"] < 1]
    if zero:
        L += [f"**No budget for {', '.join(zero)}:** their cost per {st[:-1]} is higher than the channels that filled the share limit. The split is the cheapest way to reach the goal, so a person may still choose to fund it for reach, retargeting or audience reasons. Use `--min-share channel=0.1` to set a floor and see the cost.", ""]
    pipe = sum(r["pipeline"] or 0 for r in res["table"])
    if pipe:
        L += [f"Expected pipeline from these SQLs, at each channel's past pipeline per SQL: about {D(pipe)}.", ""]
    if res["test_share"]:
        L += [f"**Test reserve:** {res['test_share'] * 100:.0f}% of the total ({D(base['budget'] - base['working'])}) is held for channels with no history. It is not forecast.", ""]
    L += ["## Low, base and high", "", f"| Case | {'Budget needed' if res['mode'] == 'goal' else 'Budget'} | {st} | What it assumes |", "|---|---|---|---|"]
    why = {"conservative": "Each channel costs what its worse months cost", "base": "Each channel costs what it has cost overall", "optimistic": "Each channel costs what its better months cost"}
    for scn in ("conservative", "base", "optimistic"):
        L.append(f"| {scn.capitalize()} | {D(sc[scn]['budget'])} | {N(sc[scn]['outcomes'])} | {why[scn]} |")
    fx = res["fixed_split_outcomes"]
    L += ["", f"If you spend the base split and costs turn out as in the low or high case, expect about {N(fx['conservative'])} to {N(fx['optimistic'])} {st}.", ""]
    thin = [c for c in res["eligible"] if res["rates"][c]["cost"][res["stage"]]["thin"]]
    if thin:
        L += [f"The range for {', '.join(thin)} comes from very few months (the lowest and highest month, not percentiles), so treat it as rough.", ""]
    if not all(s["reached"] for s in sc.values()):
        L += ["**Some cases could not reach the goal** with the channels that have history and the share limit. Add channels, lift the limit or lower the goal.", ""]
    L += ["## What each channel's history says", "",
          f"| Channel | Months used | Spend | Cost per {st[:-1]} (base) | Low to high | Cost per SQL | CPM | Click rate | Click to lead | Lead to MQL | MQL to SAL | SAL to SQL |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in res["eligible"]:
        rr = res["rates"][c]
        co = rr["cost"][res["stage"]]
        rg = f"{D(co['optimistic'])} to {D(co['conservative'])}" if co["conservative"] else "n/a"
        r = rr["rates"]
        L.append(f"| {c} | {co['months']} of {rr['months']} | {D(rr['spend'])} | {D(co['base'])} | {rg}{' (thin)' if co['thin'] else ''} | {D(rr['cost']['sqls']['base']) if rr['cost']['sqls']['base'] else 'n/a'} | {D(r['cpm']) if r['cpm'] else 'n/a'} | {P(r['ctr'])} | {P(r['cvr'])} | {P(r['l2m'])} | {P(r['m2s'])} | {P(r['s2q'])} |")
    sq = {c: res["rates"][c]["cost"]["sqls"]["base"] for c in res["eligible"] if res["rates"][c]["cost"]["sqls"]["base"]}
    if res["stage"] != "sqls" and len(sq) == len(res["eligible"]) and len(sq) > 1:
        a = sorted(res["eligible"], key=lambda c: res["rates"][c]["cost"][res["stage"]]["base"])
        b = sorted(res["eligible"], key=lambda c: sq[c])
        if a != b:
            L += ["", f"**Quality check:** channels rank differently on cost per {st[:-1]} ({' < '.join(a)}) than on cost per SQL ({' < '.join(b)}). Planning to {st} favors the cheap {st[:-1]}s, which may convert worse later. Re-run with `sqls=` as the goal to plan for sales qualified leads."]
    L += ["", "Rates for SALs and SQLs leave out the most recent months, which have not had time to mature (the number of months is set in the rules).", ""]
    if res["excluded"]:
        L += ["## Channels left out", "", "These have too little history to forecast. Put test budget here, not forecast budget.", ""] + [f"- **{c}**: {w}" for c, w in res["excluded"].items()] + [""]
    rules = res["rules"]
    L += ["## Assumptions you can change", "",
          f"- A channel keeps its cost until its spend passes {rules['headroom']:.2f} times its highest month so far. Above that, cost per outcome rises by {rules['penalty'] * 100:.0f}% for each 100% of extra spend. This is a cautious guess; set it from your own tests.",
          f"- No channel gets more than {rules['max_share'] * 100:.0f}% of the total.",
          f"- History used: the last {rules['lookback_months']} months. A channel needs at least {rules['min_periods']} usable months and {rules['min_outcomes']} outcomes to be forecast.",
          f"- Months left out because they are too recent: SALs {rules['maturity_months']['sals']}, SQLs {rules['maturity_months']['sqls']}.", "",
          "All of these are in `rules/forecast-rules.json`.", ""]
    if history_issues:
        L += ["## Data checks", ""] + [f"- {lv}: {m}" for lv, m in history_issues[:25]] + ([f"- ...and {len(history_issues) - 25} more"] if len(history_issues) > 25 else []) + [""]
    L += ["## What this does not tell you", "",
          "- Whether the future will look like the past. Seasonality, a new offer, new creative, a competitor or a bidding change can all move costs.",
          "- What happens above a channel's tested range. The rise in cost there is an assumption.",
          "- Whether the numbers match across systems. Platform leads, marketing automation MQLs and CRM SALs and SQLs are often counted differently. Use one consistent source for each column.",
          "- Credit. If one person touches several channels, each channel's results may overlap. It uses the credit rule behind your history.",
          "- Brand and retargeting effects that do not show up as leads in the same month.",
          "- A decision. A person sets the final budget and checks it with finance and sales.", ""]
    return "\n".join(L)


def csv_rows(res):
    out = [["channel", "spend", "share", "impressions", "clicks", "leads", "mqls", "sals", "sqls", f"cost_per_{res['stage'][:-1]}", "within_tested_range"]]
    for r in res["table"]:
        f = r["funnel"]
        out.append([r["channel"], round(r["spend"]), round(r["share"], 3)] + [("" if f[k] is None else round(f[k])) for k in ("impressions", "clicks", "leads", "mqls", "sals", "sqls")] + [("" if not r["cost"] else round(r["cost"])), "no" if r["beyond"] else "yes"])
    return out
