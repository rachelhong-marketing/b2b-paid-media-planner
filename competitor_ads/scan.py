"""Competitor ad scan: read what a person (or Claude, in a visible browser) logged from public ad libraries and landing pages,
check the log, count it, and build a report. The tool counts and compares. It writes no analysis you did not log.

Standard library only."""
import csv
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from .scanrender import to_docx, to_markdown

ROOT = Path(__file__).resolve().parent.parent
OFFER_RULES = ROOT / "rules" / "offer-types.csv"
AD_RULES = ROOT / "rules" / "ad-scan-rules.json"
COLUMNS = ["date_seen", "competitor", "channel", "ad_format", "headline", "summary", "message_theme", "offer", "cta", "keywords", "landing_page", "url", "gated", "notes"]
REQUIRED = ["date_seen", "competitor", "channel", "headline", "url"]
CHANNELS = ["linkedin-ads", "google-search-ads", "google-display-ads", "youtube-ads", "meta-ads", "reddit-ads", "x-ads", "programmatic-display", "sponsored-content", "other"]
HEADLINE_MAX = 200
SUMMARY_MAX = 300
NOT_COVERED = ("Spend, impressions, clicks, cost per click and results. No public ad library has them for another company.",
               "Who the ad was aimed at. Libraries show the ad, and some show a targeting summary, but not the audience lists.",
               "Every ad. A library shows ads running in its window, and the log is what was seen on the day. Ads that ended are gone.",
               "Whether an ad works. Many ads running for a long time can mean it works, or that nobody turned it off.")


def parse_date(text):
    t = (text or "").strip()[:10]
    try:
        return datetime.strptime(t, "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        return ""


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return [{k: (v or "").strip() for k, v in r.items() if k} for r in csv.DictReader(fh)]


def load_offer_rules(path=OFFER_RULES):
    rules = []
    with open(path, encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            rules.append((r["offer_type"].strip(), re.compile(r["pattern"].strip(), re.I), r["gated"].strip().lower() == "yes"))
    return rules


def load_ad_rules(path=AD_RULES):
    with open(path, encoding="utf-8") as fh:
        r = json.load(fh)
    r["conquest_rx"] = [re.compile(p, re.I) for p in r["conquest_patterns"]]
    return r


def offer_type(row, rules):
    """Returns (offer type, needs a form). Looks at the offer and call to action first, then the headline, then the ad format."""
    for text in (f"{row.get('offer', '')} {row.get('cta', '')}".strip(), row.get("headline", ""), row.get("ad_format", "")):
        if not text:
            continue
        for name, rx, gated in rules:
            if rx.search(text):
                return name, gated
    return "No offer seen", False


def check(rows):
    """Returns (problems, warnings). A problem must be fixed before the report is trusted."""
    problems, warnings = [], []
    if not rows:
        return ["The log has no rows."], warnings
    missing = [c for c in REQUIRED if c not in rows[0]]
    if missing:
        return [f"The log is missing the column(s): {', '.join(missing)}."], warnings
    seen = set()
    for n, r in enumerate(rows, start=2):
        where = f"Row {n} ({r.get('competitor') or 'no competitor'})"
        for c in REQUIRED:
            if not r.get(c):
                problems.append(f"{where}: '{c}' is empty.")
        if r.get("date_seen") and not parse_date(r["date_seen"]):
            problems.append(f"{where}: date_seen '{r['date_seen']}' is not a date. Use YYYY-MM-DD.")
        if r.get("channel") and r["channel"] not in CHANNELS:
            problems.append(f"{where}: channel '{r['channel']}' is not one of: {', '.join(CHANNELS)}.")
        for col in ("url", "landing_page"):
            if r.get(col) and not r[col].startswith(("http://", "https://")):
                problems.append(f"{where}: {col} must start with http:// or https://.")
        if len(r.get("headline", "")) > HEADLINE_MAX:
            problems.append(f"{where}: the headline is over {HEADLINE_MAX} characters. Log the short headline only, never the full ad text.")
        if len(r.get("summary", "")) > SUMMARY_MAX:
            problems.append(f"{where}: the summary is over {SUMMARY_MAX} characters. Write it in your own words and keep it short.")
        if r.get("gated") and r["gated"].lower() not in ("yes", "no"):
            problems.append(f"{where}: gated must be yes, no or blank.")
        key = (r.get("competitor", "").lower(), r.get("channel", ""), r.get("url", ""), r.get("headline", "").lower())
        if key in seen:
            warnings.append(f"{where}: looks like a duplicate of an earlier row.")
        seen.add(key)
    return problems, warnings


def enrich(rows, offer_rules, ad_rules):
    out = []
    for r in rows:
        r = dict(r)
        r["message_theme"] = r.get("message_theme") or "unlabeled"
        r["offer_type"], needs_form = offer_type(r, offer_rules)
        r["gated_flag"] = (r["gated"].lower() == "yes") if r.get("gated") else needs_form
        r["conquest_text"] = ""
        for piece in [r["headline"]] + [k.strip() for k in r.get("keywords", "").split(";") if k.strip()]:
            if any(rx.search(piece) for rx in ad_rules["conquest_rx"]):
                r["conquest_text"] = piece
                break
        r["conquest"] = bool(r["conquest_text"])
        r["date_seen"] = parse_date(r["date_seen"])
        out.append(r)
    return out


def _top(counter, n=2, skip=("unlabeled",)):
    names = [k for k, _ in counter.most_common() if k not in skip][:n]
    return ", ".join(names) or "none"


def analyze(rows, ad_rules, our_channels=None, our_offers=None, previous=None):
    """Counts and comparisons only. `rows` must already be enriched."""
    competitors = sorted({r["competitor"] for r in rows}, key=str.lower)
    a = dict(rows=rows, competitors=competitors, total=len(rows), dates=(min(r["date_seen"] for r in rows), max(r["date_seen"] for r in rows)),
             channels=Counter(r["channel"] for r in rows))
    per = {}
    for c in competitors:
        mine = [r for r in rows if r["competitor"] == c]
        per[c] = dict(ads=len(mine), channels=Counter(r["channel"] for r in mine), themes=Counter(r["message_theme"] for r in mine),
                      offers=Counter(r["offer_type"] for r in mine if r["offer_type"] != "No offer seen"), formats=Counter(r["ad_format"] for r in mine if r.get("ad_format")),
                      ctas=Counter(r["cta"] for r in mine if r.get("cta")), gated=sum(1 for r in mine if r["gated_flag"]),
                      pages=len({r["landing_page"] for r in mine if r.get("landing_page")}), conquest=sum(1 for r in mine if r["conquest"]))
    a["per"] = per
    a["themes"] = Counter(r["message_theme"] for r in rows)
    a["theme_competitors"] = {t: sorted({r["competitor"] for r in rows if r["message_theme"] == t}) for t in a["themes"]}
    a["offers"] = Counter(r["offer_type"] for r in rows if r["offer_type"] != "No offer seen")
    a["ctas"] = Counter(r["cta"] for r in rows if r.get("cta"))
    a["gated_total"] = sum(1 for r in rows if r["gated_flag"])
    a["format_by_channel"] = {ch: Counter(r["ad_format"] for r in rows if r["channel"] == ch and r.get("ad_format")) for ch in a["channels"]}
    a["conquest_rows"] = [r for r in rows if r["conquest"]]
    a["unlabeled_share"] = a["themes"]["unlabeled"] / len(rows)
    a["our_channels"] = [c.strip() for c in our_channels or [] if c.strip()]
    a["channels_they_use_you_dont"] = [(c, n) for c, n in a["channels"].most_common() if a["our_channels"] and c not in a["our_channels"]]
    a["your_channels_unused_by_them"] = [c for c in a["our_channels"] if c not in a["channels"]]
    a["our_offers"] = [o.strip() for o in our_offers or [] if o.strip()]
    a["offers_they_use_you_dont"] = [(o, n) for o, n in a["offers"].most_common() if a["our_offers"] and o not in a["our_offers"]]
    a["crowded"] = [t for t, cs in a["theme_competitors"].items() if t != "unlabeled" and len(cs) >= ad_rules["heavy_competitors"]]
    a["single"] = [(t, cs[0]) for t, cs in a["theme_competitors"].items() if t != "unlabeled" and len(cs) == 1]
    if previous is not None:
        old = {(r["competitor"].lower(), r["channel"], r["url"]) for r in previous}
        a["new_ads"] = [r for r in rows if (r["competitor"].lower(), r["channel"], r["url"]) not in old]
    else:
        a["new_ads"] = None
    return a


def blocks(a, brand_name="Your company"):
    b = [("title", "Competitor ad scan"),
         ("p", f"{brand_name}. {a['total']} ads from {len(a['competitors'])} competitors, seen {a['dates'][0]} to {a['dates'][1]}. "
               "Public ad libraries and landing pages only. This report counts what was logged. It does not say which ads work."),
         ("h2", "Where we looked"),
         ("table", ["Channel", "Ads logged"], [[c, str(n)] for c, n in a["channels"].most_common()]),
         ("h2", "At a glance"),
         ("table", ["Competitor", "Ads", "Channels", "Main messages", "Main offers", "Needs a form", "Aimed at your customers"],
          [[c, str(p["ads"]), _top(p["channels"], 3, ()), _top(p["themes"]), _top(p["offers"]), f"{p['gated']} of {p['ads']}", f"{p['conquest']} of {p['ads']}"] for c, p in a["per"].items()]),
         ("h2", "Where they advertise"),
         ("table", ["Channel"] + a["competitors"] + ["All"], [[ch] + [str(a["per"][c]["channels"][ch]) for c in a["competitors"]] + [str(n)] for ch, n in a["channels"].most_common()]),
         ("h2", "What they say"),
         ("table", ["Message"] + a["competitors"] + ["All", "Competitors using it"],
          [[t] + [str(a["per"][c]["themes"][t]) for c in a["competitors"]] + [str(n), ", ".join(a["theme_competitors"][t])] for t, n in a["themes"].most_common()])]
    if a["unlabeled_share"] > 0:
        b.append(("note", f"{a['themes']['unlabeled']} of {a['total']} ads had no message label in the log. Label each ad with a short phrase for its main message, such as 'measurement' or 'ease of setup', so the counts mean something."))
    b += [("h2", "What they offer and ask for"),
          ("table", ["Offer", "Ads"], [[o, str(n)] for o, n in a["offers"].most_common()] or [["No offers seen", "0"]]),
          ("table", ["Call to action", "Ads"], [[c, str(n)] for c, n in a["ctas"].most_common(8)] or [["None logged", "0"]]),
          ("p", f"{a['gated_total']} of {a['total']} ads lead to something behind a form.")]
    fmt_rows = [[ch, ", ".join(f"{f} ({n})" for f, n in c.most_common())] for ch, c in a["format_by_channel"].items() if c]
    if fmt_rows:
        b += [("h2", "Ad formats by channel"), ("table", ["Channel", "Formats"], fmt_rows)]
    b.append(("h2", "Ads aimed at a competitor's customers"))
    if a["conquest_rows"]:
        b.append(("p", "These ads or search terms use words such as alternative, versus or switch. Check your own search term report to see whether you appear on the same terms."))
        b.append(("table", ["Competitor", "Channel", "Ad or search term"], [[r["competitor"], r["channel"], [(r["conquest_text"], r["url"])]] for r in a["conquest_rows"]]))
    else:
        b.append(("p", "None logged."))
    if a["new_ads"] is not None:
        b.append(("h2", "What is new since the last scan"))
        b.append(("table", ["Competitor", "Channel", "Ad"], [[r["competitor"], r["channel"], [(r["headline"], r["url"])]] for r in a["new_ads"]]) if a["new_ads"] else ("p", "Nothing new in the log."))
    b += [("h2", "Questions for your team"),
          ("note", "The counts are a prompt, not a recommendation. A person decides.")]
    if a["our_channels"]:
        b.append(("p", "Channels competitors use that you do not (number of ads): " + (", ".join(f"{c} ({n})" for c, n in a["channels_they_use_you_dont"]) or "none") + ". Is each one worth a test, or a reason you stay out?"))
        b.append(("p", "Channels you use where no competitor ad was seen: " + (", ".join(a["your_channels_unused_by_them"]) or "none") + ". That can be open space, or a channel that does not work for this market."))
    else:
        b.append(("p", "No list of your own channels was given, so channels were not compared. Pass --our-channels."))
    if a["our_offers"]:
        b.append(("p", "Offers competitors use that you do not: " + (", ".join(f"{o} ({n})" for o, n in a["offers_they_use_you_dont"]) or "none") + "."))
    b.append(("p", "Messages that two or more competitors use: " + (", ".join(a["crowded"]) or "none") + ". Crowded messages are hard to stand out on. What would you say differently?"))
    b.append(("p", "Messages only one competitor uses: " + (", ".join(f"{t} ({c})" for t, c in a["single"]) or "none") + ". Is the others' silence a gap, or a message buyers do not care about?"))
    b += [("h2", "What this scan does not tell you"), ("bullets", list(NOT_COVERED)),
          ("h2", "Everything we logged"),
          ("table", ["Competitor", "Seen", "Channel", "Message", "Ad"], [[r["competitor"], r["date_seen"], r["channel"], r["message_theme"], [(r["headline"], r["url"])]] for r in sorted(a["rows"], key=lambda r: (r["competitor"].lower(), r["channel"], r["date_seen"]))])]
    return b


def build(observations, out, brand_name="Your company", our_channels=None, our_offers=None, previous=None):
    """Read, check, count and write the report. Returns (problems, warnings, written paths)."""
    rows = read(observations)
    problems, warnings = check(rows)
    if problems:
        return problems, warnings, []
    ad_rules = load_ad_rules()
    rows = enrich(rows, load_offer_rules(), ad_rules)
    a = analyze(rows, ad_rules, our_channels, our_offers, previous)
    if a["unlabeled_share"] > ad_rules["max_unlabeled_share"]:
        warnings.append(f"{a['themes']['unlabeled']} of {a['total']} ads have no message_theme. The message counts will be thin.")
    bl = blocks(a, brand_name)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    docx_path, md_path = out.with_suffix(".docx"), out.with_suffix(".md")
    to_docx(bl, str(docx_path))
    md_path.write_text(to_markdown(bl), encoding="utf-8")
    return problems, warnings, [docx_path, md_path]
