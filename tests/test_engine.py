"""Run with: python -m unittest discover tests"""
import shutil
import tempfile
import unittest
from datetime import date
from pathlib import Path

from bellwether import briefs, copywriter, enrich, measure, research, signals
from bellwether.core import Ledger, load_json, normalize_domain, passes
from bellwether.pipeline import run
from bellwether.score import score

ROOT = Path(__file__).resolve().parent.parent
ICP = {
    "signals": {"req": {"label": "placement coordinator opening", "keywords": ["placement coordinator"]}},
    "research": {"keywords": ["simulation"], "online_keywords": ["online"]},
    "rubric": [
        {"name": "signal_present", "field": "signal_type", "test": "nonempty", "points": 40},
        {"name": "signal_recent", "field": "signal_age_days", "test": "lt", "value": 60, "points": 15},
        {"name": "verified_buyer", "field": "email_status", "test": "eq", "value": "verified", "points": 10},
        {"name": "cited_interest", "field": "research_quote", "test": "nonempty", "points": 10},
    ],
    "suppress": [
        {"reason": "customer", "field": "crm_match", "test": "nonempty"},
        {"reason": "no verified email", "field": "email_status", "test": "ne", "value": "verified"},
    ],
    "tiers": {"A": 70, "B": 45},
    "copy": {"quote_line": "Your page mentions {quote_topic}.", "signal_line": "I saw the {signal_label} at {account}.", "body": "Hi {first_name},\n\n{opening_line}\n\n{sender}"},
}
QA = {"max_words": 25, "banned_phrases": ["i came across"]}
PAGES = [{"url": "https://x.example/jobs", "date": "2026-11-28", "text": "We are hiring a Placement Coordinator. Students train in a simulation lab."}]


class Normalize(unittest.TestCase):
    def test_join_key(self):
        for raw in ["https://www.X.example/", "x.example", "WWW.x.example/path", " http://x.example "]:
            self.assertEqual(normalize_domain(raw), "x.example")


class Signals(unittest.TestCase):
    def test_trigger_with_receipt(self):
        s = signals.detect(PAGES, ICP, date(2026, 12, 8))
        self.assertEqual(s["signal_type"], "req")
        self.assertEqual(s["signal_age_days"], 10)
        self.assertEqual(s["signal_url"], "https://x.example/jobs")

    def test_no_trigger(self):
        s = signals.detect([{"url": "u", "date": "2026-01-01", "text": "nothing here"}], ICP, date(2026, 12, 8))
        self.assertEqual(s["signal_type"], "")


class Citations(unittest.TestCase):
    def test_real_quote_verifies(self):
        r = research.research(PAGES, ICP)
        self.assertEqual(r["citation_status"], "verified")
        self.assertIn("simulation", r["research_quote"].lower())

    def test_fabricated_quote_is_blanked(self):
        claim = {"research_quote": "We plan to buy a simulation platform.", "research_url": "https://x.example/jobs", "quote_topic": "simulation"}
        r = research.research(PAGES, ICP, claim)
        self.assertEqual(r["citation_status"], "rejected")
        self.assertEqual(r["research_quote"], "")

    def test_right_quote_wrong_url_is_rejected(self):
        claim = {"research_quote": "Students train in a simulation lab.", "research_url": "https://x.example/other"}
        self.assertEqual(research.research(PAGES, ICP, claim)["citation_status"], "rejected")


class Waterfall(unittest.TestCase):
    PROVIDERS = [{"provider": "a", "data_credits_on_hit": 1}, {"provider": "b", "data_credits_on_hit": 2}]

    def test_stops_on_first_verified(self):
        led = Ledger(100, 100)
        data = {"a": {"k": {"email": "e@a", "status": "verified"}}, "b": {"k": {"email": "e@b", "status": "verified"}}}
        r = enrich.waterfall("k", self.PROVIDERS, data, led)
        self.assertEqual((r["email_provider"], led.actions, led.credits), ("a", 1, 1))

    def test_catch_all_falls_through(self):
        led = Ledger(100, 100)
        data = {"a": {"k": {"email": "e@a", "status": "catch_all"}}, "b": {"k": {"email": "e@b", "status": "verified"}}}
        r = enrich.waterfall("k", self.PROVIDERS, data, led)
        self.assertEqual((r["email_provider"], led.actions, led.credits), ("b", 2, 3))

    def test_miss_costs_action_not_credit(self):
        led = Ledger(100, 100)
        enrich.waterfall("k", self.PROVIDERS, {}, led)
        self.assertEqual((led.actions, led.credits), (2, 0))

    def test_budget_cap_blocks(self):
        led = Ledger(1, 100)
        enrich.waterfall("k", self.PROVIDERS, {}, led)
        self.assertEqual((led.actions, led.blocked_by_budget), (1, 1))

    def test_run_conditions(self):
        screen = {"min_size": 50, "require_signal": True}
        self.assertTrue(enrich.run_condition_contact({"size": "80", "signal_type": "req"}, screen))
        self.assertFalse(enrich.run_condition_contact({"size": "40", "signal_type": "req"}, screen))
        self.assertFalse(enrich.run_condition_contact({"size": "80", "signal_type": ""}, screen))
        self.assertFalse(enrich.run_condition_contact({"size": "80", "signal_type": "req", "crm_match": "yes"}, screen))


class Scoring(unittest.TestCase):
    def test_additive_and_traceable(self):
        row = {"signal_type": "req", "signal_age_days": 10, "email_status": "verified", "research_quote": "q"}
        s = score(row, ICP)
        self.assertEqual((s["fit_score"], s["tier"]), (75, "A"))
        self.assertEqual(s["score_parts"], "signal_present+40; signal_recent+15; verified_buyer+10; cited_interest+10")

    def test_suppression_guard_scores_zero(self):
        row = {"signal_type": "req", "signal_age_days": 10, "email_status": "catch_all", "research_quote": "q"}
        s = score(row, ICP)
        self.assertEqual((s["fit_score"], s["tier"], s["suppress_reason"]), (0, "suppressed", "no verified email"))

    def test_customer_wins_over_everything(self):
        row = {"crm_match": "yes", "signal_type": "req", "email_status": "verified"}
        self.assertEqual(score(row, ICP)["suppress_reason"], "customer")

    def test_numeric_tests_ignore_blank(self):
        self.assertFalse(passes({"signal_age_days": ""}, {"field": "signal_age_days", "test": "lt", "value": 60}))


class Copy(unittest.TestCase):
    def test_ladder_prefers_quote(self):
        row = {"research_quote": "q", "quote_topic": "simulation", "signal_type": "req", "signal_label": "placement coordinator opening", "account": "X"}
        self.assertEqual(copywriter.opening_line(row, ICP, QA)["copy_rung"], "quote")

    def test_ladder_falls_to_signal(self):
        row = {"signal_type": "req", "signal_label": "placement coordinator opening", "account": "X"}
        self.assertEqual(copywriter.opening_line(row, ICP, QA)["copy_rung"], "signal")

    def test_ladder_never_ends_in_generic(self):
        self.assertEqual(copywriter.opening_line({"account": "X"}, ICP, QA)["copy_rung"], "none")

    def test_qa_checks(self):
        row = {"account": "X", "quote_topic": "simulation"}
        self.assertEqual(copywriter.qa("I came across X today.", row, QA), "banned phrase: i came across")
        self.assertEqual(copywriter.qa(" ".join(["word"] * 26) + " X", row, QA), "too long")
        self.assertEqual(copywriter.qa("Great program you have.", row, QA), "not grounded in the row")
        self.assertEqual(copywriter.qa("Your page mentions simulation.", row, QA), "")


class Measurement(unittest.TestCase):
    def test_wilson_bounds(self):
        lo, hi = measure.wilson(3, 20)
        self.assertTrue(0 < lo < 0.15 < hi < 0.4)
        self.assertEqual(measure.wilson(0, 0), (0.0, 0.0))

    def test_by_tier_and_lift(self):
        rows = [{"domain": "a", "tier": "A", "score_parts": "signal_present+40; cited_interest+10"},
                {"domain": "b", "tier": "A", "score_parts": "signal_present+40"},
                {"domain": "c", "tier": "B", "score_parts": "signal_present+40"}]
        out = {"a": {"replied": "1"}, "b": {"replied": "0"}, "c": {"replied": "0"}}
        t = {x["tier"]: x for x in measure.by_tier(rows, out)}
        self.assertEqual((t["A"]["n"], t["A"]["replies"], t["B"]["replies"]), (2, 1, 0))
        lift = {x["component"]: x for x in measure.component_lift(rows, out, ICP["rubric"])}
        self.assertEqual(lift["cited_interest"]["lift_pts"], 100.0)


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_clinical_sample(self):
        res = run("clinical_programs", out_dir=self.tmp)
        by = {r["domain"]: r for r in res["rows"]}
        self.assertEqual(len(by), 14)  # 15 rows in, one duplicate merged
        self.assertEqual(by["northfield-state.example"]["fit_score"], 100)
        self.assertEqual(by["harbor-college.example"]["email_provider"], "provider_b")
        self.assertEqual(by["lakeshore-u.example"]["tier"], "suppressed")
        self.assertEqual(by["lakeshore-u.example"]["contact_name"], "")  # no enrichment spent on a customer
        self.assertEqual(by["granite-u.example"]["citation_status"], "rejected")
        self.assertEqual(by["granite-u.example"]["copy_rung"], "signal")
        self.assertEqual(by["bayside-u.example"]["suppress_reason"], "no verified email after waterfall")
        self.assertEqual(res["ledger"]["actions_used"], 44)
        self.assertEqual(res["ledger"]["credits_used"], 14)
        self.assertTrue((self.tmp / "worklist.csv").exists())

    def test_repoint_to_second_icp(self):
        res = run("seed_ai_startups", out_dir=self.tmp)
        tiers = {r["account"]: r["tier"] for r in res["rows"]}
        self.assertEqual(tiers["Lumen Ledger"], "A")
        self.assertEqual(tiers["Tessellate"], "suppressed")


class Briefs(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.res = run("clinical_programs", out_dir=self.tmp)
        self.by = {r["domain"]: r for r in self.res["rows"]}

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_one_brief_per_contacted_account_plus_index(self):
        contacted = [r for r in self.res["rows"] if r["tier"] in ("A", "B")]
        self.assertEqual(len(self.res["briefs"]), len(contacted))
        index = (self.tmp / "briefs" / "index.md").read_text(encoding="utf-8")
        for r in contacted:
            self.assertIn(r["account"], index)
        self.assertNotIn("Lakeshore", index)  # suppressed accounts get no brief

    def test_brief_carries_receipts_and_score(self):
        text = next(p for p in self.res["briefs"] if "northfield" in p.name).read_text(encoding="utf-8")
        self.assertIn("https://northfield-state.example/jobs/4412", text)
        self.assertIn("practicum sites", text)
        self.assertIn("online_track | +15", text)
        self.assertIn("confirmed at https://northfield-state.example/counseling", text)
        self.assertIn("**Total** | **100**", text)

    def test_dont_say_flags_what_research_could_not_confirm(self):
        c = briefs.cautions(self.by["granite-u.example"], load_json(ROOT / "config/icp/clinical_programs.json"))
        joined = " ".join(c)
        self.assertIn("rejected", joined)                 # fabricated quote surfaced, not reused
        self.assertIn("120 days old", joined)              # stale trigger
        self.assertIn("No online or hybrid track", joined)

    def test_clean_account_has_only_the_standing_rule(self):
        icp = load_json(ROOT / "config/icp/clinical_programs.json")
        self.assertEqual(briefs.cautions(self.by["northfield-state.example"], icp),
                         ["Do not state any fact that is not linked in this brief."])


if __name__ == "__main__":
    unittest.main()
