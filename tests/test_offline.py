"""Offline tests: statistics, verifier logic, fault definitions and the trust reader.
No Flagsmith needed.   Run: python -m unittest discover -s tests
"""
import json
import math
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from canary import trust  # noqa: E402
from canary.config import DEFAULT_THRESHOLDS, Settings  # noqa: E402
from canary.faults import FAULTS  # noqa: E402
from canary.flagsmith_api import counts_from_results, declared_split  # noqa: E402
from canary.stats import chi2_sf, reconcile, srm_p_value  # noqa: E402
from canary.verify import verify  # noqa: E402

T = dict(DEFAULT_THRESHOLDS)


def results(control_n, treatment_n, control_conv=10, treatment_conv=10, chance=0.5, srm=None, error=None):
    return {"as_of": "2026-11-26T00:00:00Z", "last_error_at": error, "payload": {
        "srm_p_value": srm,
        "metrics": [{"variants": {"control": {"n": control_n, "sum": control_conv},
                                  "treatment": {"n": treatment_n, "sum": treatment_conv}},
                     "inference": {"treatment": {"chance_to_win": chance}}}]}}


def run(res, sent=None, aa=True, declared=None):
    counted, conv, inference = counts_from_results(res)
    return verify(declared or {"control": 50, "treatment": 50}, res, counted, conv, inference, T, sent=sent, aa=aa)


class Stats(unittest.TestCase):
    def test_chi2_known_values(self):
        # df=1: P(X > 3.841) = 0.05 ; df=2: sf(x) = exp(-x/2)
        self.assertAlmostEqual(chi2_sf(3.841458820694124, 1), 0.05, places=6)
        self.assertAlmostEqual(chi2_sf(5.0, 2), math.exp(-2.5), places=9)
        self.assertAlmostEqual(chi2_sf(30.0, 3), 1.3800570312932774e-06, delta=1e-10)

    def test_srm_matches_two_arm_closed_form(self):
        p = srm_p_value({"control": 100, "treatment": 50}, {"control": 50, "treatment": 50})
        chi = (100 - 75) ** 2 / 75 * 2
        self.assertAlmostEqual(p, math.erfc(math.sqrt(chi / 2)), places=12)

    def test_srm_uses_declared_split_not_50_50(self):
        p = srm_p_value({"control": 700, "treatment": 300}, {"control": 70, "treatment": 30})
        self.assertGreater(p, 0.9)
        p = srm_p_value({"control": 700, "treatment": 300}, {"control": 50, "treatment": 50})
        self.assertLess(p, 1e-30)

    def test_srm_empty_or_impossible(self):
        self.assertIsNone(srm_p_value({}, {"control": 50, "treatment": 50}))
        self.assertEqual(srm_p_value({"control": 10, "treatment": 5}, {"control": 100, "treatment": 0}), 0.0)

    def test_reconcile(self):
        rows = reconcile({"control": 100, "treatment": 100}, {"control": 100, "treatment": 75}, 0.02)
        self.assertEqual([r["ok"] for r in rows], [True, False])
        rows = reconcile({"control": 100}, {"control": 101}, 0.02, over_tolerance=0.0)
        self.assertFalse(rows[0]["ok"])


class Verifier(unittest.TestCase):
    sent = {"exposures": {"control": 200, "treatment": 200}, "conversions": {"control": 40, "treatment": 40}}

    def test_clean_window_is_trusted(self):
        out = run(results(200, 200, 40, 40), sent=self.sent)
        self.assertEqual(out["verdict"], "TRUSTED", out["failed"])

    def test_symmetric_loss_passes_srm_but_fails_reconciliation(self):
        out = run(results(150, 150, 30, 30), sent=self.sent)
        self.assertEqual(out["verdict"], "UNTRUSTED")
        self.assertNotIn("sample_ratio", out["failed"])
        self.assertIn("exposure_reconciliation", out["failed"])

    def test_skew_fails_srm(self):
        out = run(results(200, 120, 40, 24), sent=None, aa=False)
        self.assertIn("sample_ratio", out["failed"])

    def test_renamed_event_fails_conversion_reconciliation(self):
        out = run(results(200, 200, 0, 0), sent=self.sent)
        self.assertEqual(out["failed"], ["conversion_reconciliation"])

    def test_aa_false_winner(self):
        out = run(results(200, 200, 40, 40, chance=0.999), sent=self.sent)
        self.assertIn("aa_no_winner", out["failed"])

    def test_no_data_is_not_trusted(self):
        self.assertEqual(run({"payload": None}, sent=self.sent)["verdict"], "NO_DATA")
        self.assertEqual(run(results(200, 200, error="2026-11-26T00:00:00Z"), sent=self.sent)["verdict"], "NO_DATA")
        self.assertEqual(run(None, sent=self.sent)["verdict"], "NO_DATA")

    def test_flagsmith_null_srm_is_recorded_not_trusted_blindly(self):
        out = run(results(200, 120, 40, 24, srm=None), aa=False)
        self.assertIsNone(out["flagsmith_srm_p_value"])
        self.assertLess(out["own_srm_p_value"], 0.001)


class DecisionRule(unittest.TestCase):
    def test_flagsmith_winner_rule(self):
        from canary.ship import decision_problems
        counted, conv = {"control": 500, "treatment": 500}, {"control": 40, "treatment": 70}
        good = {"treatment": {"chance_to_win": 0.99, "ci_low": 0.1}}
        self.assertEqual(decision_problems("treatment", counted, conv, good, T), [])
        self.assertEqual(decision_problems("control", counted, conv, {}, T), [])
        self.assertEqual(len(decision_problems("treatment", counted, conv,
                                               {"treatment": {"chance_to_win": 0.96, "ci_low": -0.02}}, T)), 1)
        self.assertEqual(len(decision_problems("treatment", counted, conv,
                                               {"treatment": {"chance_to_win": 0.84, "ci_low": -0.14}}, T)), 2)
        few = decision_problems("treatment", {"control": 40, "treatment": 500}, {"control": 3, "treatment": 70},
                                good, T)
        self.assertEqual(len(few), 1)
        self.assertIn("control has 40 identities", few[0])

    def test_srm_not_checked_below_100_identities(self):
        out = run(results(60, 30, 6, 3), aa=False)
        check = next(c for c in out["checks"] if c["check"] == "sample_ratio")
        self.assertFalse(check["blocking"])
        self.assertNotIn("sample_ratio", out["failed"])


class Confirmation(unittest.TestCase):
    def test_only_statistical_failures_are_confirmed(self):
        from canary.window import needs_confirmation
        on = dict(T, confirm_statistical_failures=True)
        self.assertTrue(needs_confirmation(["sample_ratio"], on))
        self.assertTrue(needs_confirmation(["sample_ratio", "aa_no_winner"], on))
        self.assertFalse(needs_confirmation(["exposure_reconciliation"], on))
        self.assertFalse(needs_confirmation(["aa_no_winner", "conversion_reconciliation"], on))
        self.assertFalse(needs_confirmation([], on))
        self.assertFalse(needs_confirmation(["sample_ratio"], T))


class FlagsmithShapes(unittest.TestCase):
    def test_declared_split_reads_option_labels(self):
        experiment = {"feature": {"multivariate_options": [{"id": 7, "string_value": "treatment"}]},
                      "experiment_rollout": {"multivariate_feature_state_values": [
                          {"multivariate_feature_option": 7, "percentage_allocation": 30.0}]}}
        self.assertEqual(declared_split(experiment), {"treatment": 30.0, "control": 70.0})

    def test_counts_fall_back_to_exposure_timeseries(self):
        payload = {"payload": {"exposures_timeseries": {"points": [
            {"new_identities": {"control": 3, "treatment": 4}}, {"new_identities": {"control": 1}}]}}}
        self.assertEqual(counts_from_results(payload)[0], {"control": 4, "treatment": 4})


class Faults(unittest.TestCase):
    def test_catalogue(self):
        self.assertIn("none", FAULTS)
        self.assertEqual(FAULTS["tiny_buffer"].buffer_items, 1)
        self.assertEqual(FAULTS["nonconverter_loss"].exposure_loss_for("control"), 0.0)
        self.assertTrue(FAULTS["nonconverter_loss"].loss_only_nonconverters)


class LossPlan(unittest.TestCase):
    def plan(self, fault, rate=0.5):
        from canary.traffic import _Plan
        plan = _Plan(fault, lambda arm: rate)
        plan.draws["a"] = {"conversion_0": 0.9, "exposure": 0.1, "conversion": 0.1, "pipeline_down": False}
        plan.draws["b"] = {"conversion_0": 0.1, "exposure": 0.1, "conversion": 0.1, "pipeline_down": False}
        plan.draws["c"] = {"conversion_0": 0.1, "exposure": 0.9, "conversion": 0.9, "pipeline_down": True}
        return plan

    def test_rules(self):
        from canary.faults import get_fault
        p = self.plan(get_fault("nonconverter_loss"))
        self.assertFalse(p.deliver("a", "exposure", "treatment"))   # non-converter in treatment: lost
        self.assertTrue(p.deliver("b", "exposure", "treatment"))    # converter: kept
        self.assertTrue(p.deliver("a", "exposure", "control"))      # control untouched
        p = self.plan(get_fault("conversion_loss"))
        self.assertFalse(p.deliver("b", "conversion", "control"))
        self.assertTrue(p.deliver("b", "conversion", "treatment"))
        p = self.plan(get_fault("stop_reporting"))
        self.assertFalse(p.deliver("c", "exposure", "control"))
        self.assertTrue(p.deliver("a", "exposure", "control"))
        p = self.plan(get_fault({"name": "sym", "exposure_loss": {"control": 0.2, "treatment": 0.2}}))
        self.assertFalse(p.deliver("a", "exposure", "control"))
        self.assertFalse(p.deliver("a", "exposure", "treatment"))
        self.assertTrue(p.deliver("unknown", "exposure", "control"))


class _Flag:
    def __init__(self, enabled, value, is_default=False):
        self.enabled, self.value, self.is_default = enabled, value, is_default


class _SDK:
    def __init__(self, flag=None, error=None):
        self.flag, self.error = flag, error

    def get_environment_flags(self):
        if self.error:
            raise self.error
        return self

    def get_flag(self, _name):
        return self.flag


class TrustReader(unittest.TestCase):
    settings = Settings(url="http://x", admin_key="k", project_id=1, environment_key="e")

    def doc(self, verdict="TRUSTED", minutes_old=1):
        at = (datetime.now(timezone.utc) - timedelta(minutes=minutes_old)).isoformat(timespec="seconds")
        return json.dumps({"verdict": verdict, "checked_at": at, "window": "w1", "summary": {"failed": []}})

    def test_green(self):
        self.assertTrue(trust.read(self.settings, _SDK(_Flag(True, self.doc())))[0])

    def test_every_failure_closes_the_gate(self):
        cases = [
            _SDK(error=ConnectionError("down")),
            _SDK(_Flag(False, None, is_default=True)),
            _SDK(_Flag(True, "not json")),
            _SDK(_Flag(True, self.doc(minutes_old=500))),
            _SDK(_Flag(False, self.doc("UNTRUSTED"))),
            _SDK(_Flag(True, self.doc("NO_DATA"))),
            _SDK(_Flag(True, json.dumps({"verdict": "TRUSTED"}))),
        ]
        for sdk in cases:
            self.assertFalse(trust.read(self.settings, sdk)[0])

    def test_experiment_started_before_last_red_is_tainted(self):
        doc = {"last_untrusted_at": "2026-11-27T10:00:00+00:00"}
        self.assertTrue(trust.tainted_by_red_canary("2026-11-27T09:00:00.123Z", doc))
        self.assertFalse(trust.tainted_by_red_canary("2026-11-27T10:30:00Z", doc))
        self.assertFalse(trust.tainted_by_red_canary("2026-11-27T09:00:00Z", {}))
        self.assertFalse(trust.tainted_by_red_canary(None, doc))

    def test_flagsmith_unreachable_closes_the_gate(self):
        # Delete-Flagsmith test: nothing listens on port 9, so the real SDK call fails.
        down = Settings(url="http://127.0.0.1:9", admin_key="k", project_id=1, environment_key="e")
        trusted, why, _ = trust.read(down)
        self.assertFalse(trusted)
        self.assertIn("cannot read trust flag", why)


class Message(unittest.TestCase):
    def test_lost_conversions_are_spelled_out(self):
        record = json.loads((Path(__file__).resolve().parent.parent / "results/dev/w20261128083620.json").read_text(encoding="utf-8"))
        text = trust.describe(record["verdict"], record["checks"])
        self.assertTrue(text.startswith("UNTRUSTED: control conversions: 29 sent, 21 counted (-28%)"))
        self.assertIn("Don't ship", text)

    def test_other_failures_and_green(self):
        checks = [{"check": "sample_ratio", "ok": False, "blocking": True,
                   "detail": {"counted": {"control": 235, "treatment": 165}, "p_value": 0.00047}},
                  {"check": "aa_no_winner", "ok": False, "blocking": True,
                   "detail": {"chance_to_win": {"treatment": 0.0028}}}]
        text = trust.describe("UNTRUSTED", checks)
        self.assertIn("split 235/165", text)
        self.assertIn("treatment 0.3%", text)
        self.assertIn("could not finish (Timeout)", trust.describe("NO_DATA", error="Timeout"))
        self.assertTrue(trust.describe("TRUSTED").startswith("TRUSTED"))


class Replay(unittest.TestCase):
    def test_fake_win_passes_own_checks_and_fails_reconciliation(self):
        from canary.replay import replay
        lines = []
        self.assertEqual(replay(log=lines.append), 0)
        text = " | ".join(lines)
        self.assertIn("99.3% chance to win", text)
        self.assertIn("verdict TRUSTED", text)
        self.assertIn("UNTRUSTED: control conversions: 94 sent, 71 counted", text)


if __name__ == "__main__":
    unittest.main()
