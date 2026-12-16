import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from competitor_ads import scan, cli

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "sample-data"


class CompetitorAds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = scan.read(DATA / "competitor-ads-sample.csv")
        cls.prev = scan.read(DATA / "competitor-ads-previous.csv")
        cls.offers = scan.load_offer_rules()
        cls.rules = scan.load_ad_rules()
        cls.enriched = scan.enrich(cls.rows, cls.offers, cls.rules)

    def test_sample_log_is_clean(self):
        self.assertEqual(scan.check(self.rows)[0], [])

    def test_check_catches_the_mistakes_a_person_makes(self):
        bad = [dict(self.rows[0], channel="tiktok-ads", date_seen="yesterday", url="clearline.example/x", landing_page="nope",
                    summary="x" * 400, headline="h" * 250, gated="maybe")]
        problems = " ".join(scan.check(bad)[0])
        for word in ("channel 'tiktok-ads'", "not a date", "url must start with http", "landing_page must start", "summary is over", "headline is over", "gated must be"):
            self.assertIn(word, problems)

    def test_missing_column_empty_log_and_duplicates(self):
        self.assertIn("missing the column", scan.check([{"competitor": "a"}])[0][0])
        self.assertIn("no rows", scan.check([])[0][0])
        problems, warnings = scan.check(self.rows + [dict(self.rows[0])])
        self.assertEqual(problems, [])
        self.assertTrue(any("duplicate" in w for w in warnings))

    def test_offer_types(self):
        t = lambda **kw: scan.offer_type(kw, self.offers)
        self.assertEqual(t(offer="Download the playbook", cta="Download", headline="x"), ("Report or guide", True))
        self.assertEqual(t(cta="Book a demo", headline="x"), ("Demo or sales call", False))
        self.assertEqual(t(headline="Plain headline", ad_format="Event ad"), ("Webinar or event", True))
        self.assertEqual(t(headline="Plain headline", ad_format="Single image"), ("No offer seen", False))

    def test_conquesting_is_found_in_headlines_and_search_terms(self):
        found = {r["conquest_text"] for r in self.enriched if r["conquest"]}
        self.assertEqual(found, {"Looking for a Data Governance Alternative?", "Switch from spreadsheets to one governed source", "clearline alternative"})

    def test_counts_add_up(self):
        a = scan.analyze(self.enriched, self.rules, ["linkedin-ads", "google-search-ads"], ["Demo or sales call"], self.prev)
        self.assertEqual(a["total"], 18)
        self.assertEqual(sum(a["channels"].values()), 18)
        self.assertEqual(sum(a["themes"].values()), 18)
        self.assertEqual(len(a["new_ads"]), 3)
        self.assertIn(("youtube-ads", 2), a["channels_they_use_you_dont"])
        self.assertIn("cost of duplicates", a["crowded"])
        self.assertIsNone(scan.analyze(self.enriched, self.rules)["new_ads"])
        self.assertEqual(scan.analyze(self.enriched, self.rules)["channels_they_use_you_dont"], [])

    def test_unlabeled_ads_are_counted_and_warned_about(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "log.csv"
            f.write_text("date_seen,competitor,channel,headline,url\n" + "".join(f"2026-12-14,A,linkedin-ads,Ad {i},https://a.example/{i}\n" for i in range(4)))
            problems, warnings, written = scan.build(f, Path(tmp) / "scan")
            self.assertEqual(problems, [])
            self.assertTrue(any("no message_theme" in w for w in warnings))
            self.assertIn("had no message label", (Path(tmp) / "scan.md").read_text())

    def test_build_writes_a_valid_word_file_with_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            problems, warnings, written = scan.build(DATA / "competitor-ads-sample.csv", Path(tmp) / "scan", "Fernhill Software")
            self.assertEqual(problems, [])
            self.assertEqual(sorted(p.suffix for p in written), [".docx", ".md"])
            z = zipfile.ZipFile(Path(tmp) / "scan.docx")
            ET.fromstring(z.read("word/document.xml"))
            rels = z.read("word/_rels/document.xml.rels").decode()
            ET.fromstring(rels)
            self.assertIn("https://linkedin.example/ad-library/1001", rels)
            md = (Path(tmp) / "scan.md").read_text()
            self.assertIn("What this scan does not tell you", md)
            self.assertIn("No public ad library has them", md)

    def test_build_stops_on_problems_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.csv"
            bad.write_text("date_seen,competitor,channel,headline,url\n2026-12-14,A,tiktok-ads,Hi,https://x.example\n")
            problems, _, written = scan.build(bad, Path(tmp) / "scan")
            self.assertTrue(problems)
            self.assertEqual(written, [])
            self.assertFalse((Path(tmp) / "scan.docx").exists())

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(cli.main(["check", str(DATA / "competitor-ads-sample.csv")]), 0)
            self.assertEqual(cli.main(["report", "--observations", str(DATA / "competitor-ads-sample.csv"), "--out", str(Path(tmp) / "r")]), 0)
            self.assertTrue((Path(tmp) / "r.docx").exists())

    def test_sample_log_is_made_up(self):
        for r in self.rows:
            self.assertIn(".example/", r["url"])


if __name__ == "__main__":
    unittest.main()
