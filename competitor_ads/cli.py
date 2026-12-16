"""Command line: check, report."""
import argparse

from . import scan


def main(argv=None):
    ap = argparse.ArgumentParser(prog="competitor_ads", description="Check a competitor ad log and build the competitor ad scan report.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="check the ad log for mistakes")
    c.add_argument("observations")
    r = sub.add_parser("report", help="check the log, then build the Word and Markdown report")
    r.add_argument("--observations", required=True, help="the CSV of ads you logged from public ad libraries and landing pages")
    r.add_argument("--brand", default="Your company", help="your company name for the report heading")
    r.add_argument("--our-channels", default="", help="comma-separated channels you advertise on, to compare, such as linkedin-ads,google-search-ads")
    r.add_argument("--our-offers", default="", help="comma-separated offer types you use, such as 'Demo or sales call,Case study'")
    r.add_argument("--previous", help="the last scan's CSV, to show what is new")
    r.add_argument("--out", default="output/competitor-ad-scan", help="output path without extension; .docx and .md are written")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        problems, warnings = scan.check(scan.read(a.observations))
        for w in warnings:
            print("WARN:", w)
        for p in problems:
            print("FAIL:", p)
        print("The log is clean." if not problems else f"{len(problems)} problem(s) to fix.")
        return 1 if problems else 0
    prev = scan.read(a.previous) if a.previous else None
    problems, warnings, written = scan.build(a.observations, a.out, a.brand, a.our_channels.split(","), a.our_offers.split(","), prev)
    for w in warnings:
        print("WARN:", w)
    if problems:
        print("Fix these in the log, then run it again:")
        for p in problems:
            print("FAIL:", p)
        return 1
    for w in written:
        print("Wrote", w)
    return 0
