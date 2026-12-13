import tempfile
import unittest
from pathlib import Path

from budget_forecast import allocate, cli, history, plan, rates, report

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "sample-data" / "campaign-history-sample.csv"
RULES = rates.load_rules()


def row(month, channel, spend, impr=None, clicks=None, leads=None, mqls=None, sals=None, sqls=None, pipeline=None):
    return dict(month=month, channel=channel, spend=spend, impressions=impr, clicks=clicks, leads=leads, mqls=mqls, sals=sals, sqls=sqls, pipeline=pipeline)


def steady(channel, cost_per_mql, months=6, spend=10000, sal_rate=0.4, sql_rate=0.5):
    """A channel whose cost per MQL is exactly cost_per_mql every month."""
    out = []
    for i in range(months):
        mq = spend / cost_per_mql
        out.append(row(f"2026-{1 + i:02d}", channel, spend, spend * 100, spend * 2, spend * 0.05, mq, mq * sal_rate, mq * sal_rate * sql_rate))
    return out


class Load(unittest.TestCase):
    def write(self, text):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = Path(d.name) / "h.csv"
        p.write_text(text)
        return p

    def test_sample_loads_without_failures(self):
        rows, issues = history.load(SAMPLE)
        self.assertEqual(len(rows), 50)
        self.assertFalse([m for l, m in issues if l == "FAIL"])

    def test_header_names_are_forgiving(self):
        rows, _ = history.load(self.write("Month,Platform,Cost,Impressions,Clicks,Conversions,MQL,SAL,SQL\n2026-01,LinkedIn,\"$1,000\",1000,10,5,2,1,1\n"))
        self.assertEqual((rows[0]["channel"], rows[0]["spend"], rows[0]["mqls"]), ("linkedin", 1000.0, 2.0))

    def test_missing_required_column_is_an_error(self):
        with self.assertRaises(ValueError):
            history.load(self.write("month,channel,clicks\n2026-01,x,3\n"))

    def test_bad_numbers_and_months_fail(self):
        _, issues = history.load(self.write("month,channel,spend,mqls\nsoon,x,100,2\n2026-02,x,-5,2\n2026-03,x,abc,2\n"))
        self.assertEqual(len([1 for l, _ in issues if l == "FAIL"]), 3)

    def test_rows_for_the_same_month_and_channel_are_summed(self):
        rows, _ = history.load(self.write("month,channel,spend,mqls\n2026-01,x,100,2\n2026-01,x,50,1\n"))
        self.assertEqual((len(rows), rows[0]["spend"], rows[0]["mqls"]), (1, 150.0, 3.0))

    def test_impossible_funnels_warn(self):
        _, issues = history.load(self.write("month,channel,spend,impressions,clicks,leads,mqls\n2026-01,x,100,100,500,10,40\n"))
        self.assertTrue(any("clicks are more than impressions" in m for _, m in issues))
        self.assertTrue(any("mqls" in m and "more than leads" in m for _, m in issues))


class Rates(unittest.TestCase):
    def test_cost_per_mql_is_pooled_total_over_total(self):
        rr = rates.channel_rates(steady("a", 200), "a", "2026-06", RULES)
        self.assertAlmostEqual(rr["cost"]["mqls"]["base"], 200)

    def test_recent_months_are_left_out_of_sal_and_sql_rates(self):
        rows = steady("a", 200)
        rows[-1]["sals"] = 0
        rows[-2]["sals"] = 0
        rr = rates.channel_rates(rows, "a", "2026-06", RULES)
        self.assertAlmostEqual(rr["rates"]["m2s"], 0.4)
        self.assertEqual(rr["mature_months"]["sals"], 4)
        self.assertEqual(rr["mature_months"]["sqls"], 3)

    def test_percentile_scenarios_with_enough_months(self):
        rows = [row(f"2026-{i + 1:02d}", "a", c * 10, mqls=10, sals=5, sqls=3) for i, c in enumerate([100, 120, 140, 160, 180, 200])]
        co = rates.channel_rates(rows, "a", "2026-06", RULES)["cost"]["mqls"]
        self.assertFalse(co["thin"])
        self.assertLess(co["optimistic"], co["base"])
        self.assertGreater(co["conservative"], co["base"])

    def test_few_months_use_min_and_max_and_say_thin(self):
        rows = [row("2026-01", "a", 1000, mqls=10), row("2026-02", "a", 2000, mqls=10), row("2026-03", "a", 1500, mqls=10)]
        co = rates.channel_rates(rows, "a", "2026-03", RULES)["cost"]["mqls"]
        self.assertTrue(co["thin"])
        self.assertEqual((co["optimistic"], co["conservative"]), (100, 200))

    def test_eligibility_needs_months_and_outcomes(self):
        few = rates.channel_rates([row("2026-01", "a", 1000, mqls=20), row("2026-02", "a", 1000, mqls=20)], "a", "2026-02", RULES)
        self.assertFalse(rates.eligibility(few, "mqls", RULES)[0])
        small = rates.channel_rates([row(f"2026-0{i}", "a", 100, mqls=1) for i in (1, 2, 3)], "a", "2026-03", RULES)
        self.assertIn("needs", rates.eligibility(small, "mqls", RULES)[1])

    def test_lookback_ignores_old_months(self):
        rows = [row("2024-01", "a", 999999, mqls=1)] + steady("a", 200)
        rr = rates.channel_rates(rows, "a", "2026-06", RULES)
        self.assertAlmostEqual(rr["cost"]["mqls"]["base"], 200)


class Allocate(unittest.TestCase):
    def chans(self, **costs):
        return [dict(channel=k, cost=v, free_cap=1e9) for k, v in costs.items()]

    def test_cheaper_channel_gets_more_up_to_the_share_cap(self):
        sp, _ = allocate.allocate(100000, self.chans(a=100, b=300, c=500), RULES)
        self.assertAlmostEqual(sp["a"], 60000, delta=500)
        self.assertGreater(sp["b"], sp["c"])
        self.assertAlmostEqual(sum(sp.values()), 100000, delta=1)

    def test_min_share_floor_is_respected(self):
        sp, _ = allocate.allocate(100000, self.chans(a=100, b=300), RULES, min_share={"b": 0.3})
        self.assertGreaterEqual(sp["b"], 29999)

    def test_spending_past_the_tested_range_costs_more_per_outcome(self):
        o1 = allocate.outcomes(10000, 100, 10000, 0.5)
        o2 = allocate.outcomes(20000, 100, 10000, 0.5)
        self.assertAlmostEqual(o1, 100)
        self.assertLess(o2, 200)
        self.assertGreater(o2, o1)

    def test_allocation_avoids_a_saturated_channel(self):
        ch = [dict(channel="cheap", cost=100, free_cap=10000), dict(channel="dear", cost=130, free_cap=1e9)]
        sp, _ = allocate.allocate(60000, ch, dict(RULES, max_share=1.0))
        self.assertGreater(sp["dear"], 30000)

    def test_budget_for_goal_reaches_the_goal(self):
        ch = self.chans(a=100, b=200)
        b, sp, ok = allocate.budget_for_goal(500, ch, RULES)
        self.assertTrue(ok)
        self.assertGreaterEqual(allocate.total_outcomes(sp, ch, RULES), 499)
        self.assertGreater(allocate.budget_for_goal(1000, ch, RULES)[0], b)


class Plan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, _ = history.load(SAMPLE)

    def test_goal_mode_reaches_the_goal_and_orders_the_cases(self):
        sc = plan.run(self.rows, "mqls", goal=300, months=3)["scenarios"]
        self.assertTrue(all(s["reached"] for s in sc.values()))
        self.assertLess(sc["optimistic"]["budget"], sc["base"]["budget"])
        self.assertLess(sc["base"]["budget"], sc["conservative"]["budget"])
        self.assertAlmostEqual(sc["base"]["outcomes"], 300, delta=2)

    def test_channels_with_thin_history_are_left_out_not_forecast(self):
        r = plan.run(self.rows, "mqls", goal=300)
        self.assertIn("meta-ads", r["excluded"])
        self.assertNotIn("meta-ads", [t["channel"] for t in r["table"]])

    def test_budget_mode_returns_outcomes_and_a_range(self):
        r = plan.run(self.rows, "sals", budget=120000, months=3)
        self.assertGreater(r["fixed_split_outcomes"]["optimistic"], r["fixed_split_outcomes"]["conservative"])
        self.assertAlmostEqual(sum(t["spend"] for t in r["table"]), 120000, delta=200)

    def test_test_share_is_held_back_and_total_grows(self):
        a = plan.run(self.rows, "mqls", goal=300)["scenarios"]["base"]
        b = plan.run(self.rows, "mqls", goal=300, test_share=0.1)["scenarios"]["base"]
        self.assertAlmostEqual(b["budget"], a["budget"] / 0.9, delta=50)
        self.assertAlmostEqual(b["working"], a["working"], delta=50)

    def test_max_share_override(self):
        r = plan.run(self.rows, "mqls", budget=100000, max_share=0.4)
        self.assertLessEqual(max(t["share"] for t in r["table"]), 0.41)

    def test_funnel_is_worked_back_from_the_goal_stage(self):
        r = plan.run(self.rows, "mqls", goal=300)
        f = next(x for x in r["table"] if x["channel"] == "google-search")["funnel"]
        self.assertGreater(f["impressions"], f["clicks"])
        self.assertGreater(f["clicks"], f["leads"])
        self.assertGreater(f["leads"], f["mqls"])
        self.assertGreater(f["mqls"], f["sals"])

    def test_channel_that_sells_leads_has_no_impressions(self):
        r = plan.run(self.rows, "mqls", goal=300, min_share={"content-syndication": 0.2})
        t = next(x for x in r["table"] if x["channel"] == "content-syndication")
        self.assertIsNone(t["funnel"]["impressions"])
        self.assertIsNotNone(t["funnel"]["leads"])

    def test_no_eligible_channel_is_an_error(self):
        with self.assertRaises(ValueError):
            plan.run([row("2026-01", "a", 100, mqls=1)], "mqls", goal=10)

    def test_one_channel_cannot_leave_budget_unplaced(self):
        r = plan.run(steady("a", 200), "mqls", budget=30000, months=3)
        self.assertAlmostEqual(sum(t["spend"] for t in r["table"]), 30000, delta=100)
        self.assertTrue(r["notes"])

    def test_spend_above_the_tested_range_is_flagged(self):
        r = plan.run(steady("a", 200, spend=10000), "mqls", budget=100000, months=3)
        self.assertTrue(r["table"][0]["beyond"])
        self.assertLess(r["table"][0]["outcomes"], 100000 / 200)


class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows, cls.issues = history.load(SAMPLE)
        cls.res = plan.run(rows, "mqls", goal=300, test_share=0.1)
        cls.text = report.render(cls.res, cls.issues)

    def test_headline_answers_the_question(self):
        self.assertIn("To reach 300 MQLs in 3 month(s), plan about $", self.text)

    def test_report_names_the_limits(self):
        for s in ("not a promise", "What this does not tell you", "Assumptions you can change", "Channels left out", "Quality check", "Test reserve"):
            self.assertIn(s, self.text)

    def test_zero_budget_channels_are_explained(self):
        self.assertIn("No budget for", self.text)

    def test_report_is_repeatable(self):
        rows, issues = history.load(SAMPLE)
        self.assertEqual(report.render(plan.run(rows, "mqls", goal=300, test_share=0.1), issues), self.text)

    def test_csv_has_a_row_per_channel(self):
        self.assertEqual(len(report.csv_rows(self.res)), 1 + len(self.res["table"]))


class Cli(unittest.TestCase):
    def test_plan_writes_files(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(cli.main(["plan", "--history", str(SAMPLE), "--goal", "mqls=300", "--out-dir", d]), 0)
            self.assertTrue((Path(d) / "forecast.md").exists() and (Path(d) / "forecast.csv").exists())

    def test_budget_command(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(cli.main(["budget", "--history", str(SAMPLE), "--amount", "90000", "--stage", "sqls", "--out-dir", d]), 0)

    def test_bad_goal_is_refused(self):
        with self.assertRaises(SystemExit):
            cli.main(["plan", "--history", str(SAMPLE), "--goal", "leads=5"])

    def test_check_command_and_unreadable_history(self):
        self.assertEqual(cli.main(["check", "--history", str(SAMPLE)]), 0)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "h.csv"
            p.write_text("month,channel\n")
            self.assertEqual(cli.main(["check", "--history", str(p)]), 1)

    def test_unknown_channel_filter_cannot_forecast(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(cli.main(["plan", "--history", str(SAMPLE), "--goal", "mqls=100", "--channels", "tiktok", "--out-dir", d]), 1)


if __name__ == "__main__":
    unittest.main()
