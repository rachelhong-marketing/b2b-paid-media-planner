"""Read and check historical campaign results. One row per month and channel (a campaign column is optional and rows are summed)."""
import csv
import re
from datetime import date

STAGES = ["impressions", "clicks", "leads", "mqls", "sals", "sqls"]
NUMERIC = ["spend"] + STAGES + ["pipeline"]
ALIASES = {
    "period": ["month", "date", "period"],
    "channel": ["channel", "platform", "source"],
    "spend": ["spend", "cost", "amountspent"],
    "impressions": ["impressions", "impr"],
    "clicks": ["clicks"],
    "leads": ["leads", "conversions", "formfills", "conversion"],
    "mqls": ["mqls", "mql", "marketingqualifiedleads"],
    "sals": ["sals", "sal", "salesacceptedleads"],
    "sqls": ["sqls", "sql", "salesqualifiedleads"],
    "pipeline": ["pipeline", "pipelinevalue", "pipelinecreated"],
}


def _key(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _num(v):
    s = re.sub(r"[,$\s]", "", v or "")
    if s == "":
        return None
    try:
        return float(s)
    except ValueError:
        return "bad"


def month_of(s):
    m = re.match(r"^\s*(\d{4})-(\d{1,2})", s or "")
    return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}" if m and 1 <= int(m.group(2)) <= 12 else None


def load(path):
    """Returns (rows, issues). A row is {month, channel, spend, impressions, ..., None where blank}. Issues are (level, message)."""
    issues, rows = [], []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rd = csv.DictReader(fh)
        by_key = {_key(h): h for h in (rd.fieldnames or [])}
        col = {name: next((by_key[a] for a in al if a in by_key), None) for name, al in ALIASES.items()}
        for need in ("period", "channel", "spend"):
            if not col[need]:
                raise ValueError(f"the history file needs a '{need}' column (accepted names: {', '.join(ALIASES[need])})")
        if not any(col[s] for s in ("mqls", "sals", "sqls")):
            raise ValueError("the history file needs at least one of mqls, sals or sqls")
        for i, r in enumerate(rd, start=2):
            mo = month_of(r.get(col["period"]))
            ch = (r.get(col["channel"]) or "").strip().lower()
            if not mo or not ch:
                issues.append(("FAIL", f"row {i}: needs a month (YYYY-MM) and a channel"))
                continue
            row = {"month": mo, "channel": ch}
            bad = False
            for f in NUMERIC:
                v = _num(r.get(col[f])) if col.get(f) else None
                if v == "bad" or (isinstance(v, float) and v < 0):
                    issues.append(("FAIL", f"row {i} ({ch} {mo}): '{f}' is not a positive number"))
                    bad = True
                    v = None
                row[f] = v
            if not bad:
                rows.append(row)
    merged = {}
    for r in rows:
        k = (r["month"], r["channel"])
        if k in merged:
            m = merged[k]
            for f in NUMERIC:
                if r[f] is not None:
                    m[f] = (m[f] or 0) + r[f]
        else:
            merged[k] = dict(r)
    rows = sorted(merged.values(), key=lambda r: (r["channel"], r["month"]))
    chain = [("clicks", "impressions"), ("leads", "clicks"), ("mqls", "leads"), ("sals", "mqls"), ("sqls", "sals")]
    for r in rows:
        w = f"{r['channel']} {r['month']}"
        if not r["spend"]:
            issues.append(("WARN", f"{w}: no spend recorded"))
        for hi, lo in chain:
            if r[hi] is not None and r[lo] is not None and r[hi] > r[lo] and lo != "clicks":
                issues.append(("WARN", f"{w}: {hi} ({r[hi]:g}) is more than {lo} ({r[lo]:g}). Different counting rules or a timing gap?"))
            if hi == "clicks" and r["clicks"] is not None and r["impressions"] is not None and r["clicks"] > r["impressions"]:
                issues.append(("WARN", f"{w}: clicks are more than impressions"))
        for stage in ("mqls", "sals", "sqls"):
            if r.get(stage) is None and any(x.get(stage) is not None for x in rows if x["channel"] == r["channel"]):
                issues.append(("WARN", f"{w}: '{stage}' is blank; it is left out of that channel's rates"))
    return rows, issues


def month_index(m):
    y, mo = m.split("-")
    return int(y) * 12 + int(mo)


def shift(m, delta):
    n = month_index(m) + delta
    return f"{(n - 1) // 12:04d}-{(n - 1) % 12 + 1:02d}"
