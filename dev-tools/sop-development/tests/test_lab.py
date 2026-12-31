import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from lab import ROOT, load, simulate
from trace_report import build


class LabTest(unittest.TestCase):
    def setUp(self):
        self.data = load(ROOT / "demo.json")
        self.case = load(ROOT / "scenario.json")
        self.events = self.case["events"]
        self.controls = self.case["proposal"]["cases"]

    def run_lab(self, **kwargs):
        return simulate(self.data, self.case, **kwargs)

    def test_final_config_and_rollback(self):
        result = self.run_lab()
        self.assertEqual([r["operation"] for r in result["rounds"]],
                         ["RESTORED", "RESTORED", "PROMOTED", "SKIPPED", "RESTORED", "PROMOTED"])
        self.assertEqual(result["snapshot"]["last_confirmed"],
                         dict(self.case["initial_config"], fusion=True, overlap=True))
        self.assertEqual(result["snapshot"]["status"], "VALIDATE")
        self.assertTrue(all(a["state"] == "RELEASED" for a in result["actors"].values()))

    def test_requested_is_not_ready(self):
        self.events.pop(1)
        with self.assertRaisesRegex(ValueError, "not active"):
            self.run_lab()

    def test_no_shared_lease(self):
        self.events[5][2] = "lease-a"
        with self.assertRaisesRegex(ValueError, "lease"):
            self.run_lab()

    def test_no_submission_after_drain(self):
        self.events.insert(2, ["drain", "A", "handoff"])
        with self.assertRaisesRegex(ValueError, "not active"):
            self.run_lab()

    def test_release_without_idle(self):
        self.events[9][-1] = False
        result = self.run_lab()
        self.assertEqual(result["snapshot"]["status"], "QUARANTINED")
        self.assertEqual(result["snapshot"]["retained"], "c3")
        self.assertEqual(len(result["rounds"]), 4)

    def test_false_restore(self):
        result = self.run_lab(read_back=lambda cfg: dict(cfg, fast=True))
        self.assertEqual(len(result["rounds"]), 1)
        self.assertEqual(result["snapshot"]["status"], "QUARANTINED")
        self.assertIsNone(result["rule_review"])
        self.assertIn("停止并隔离", str(build(result)))

    def test_promotion_read_fault(self):
        def probe(cfg):
            if cfg["fusion"]:
                raise OSError("cannot read")
            return cfg
        result = self.run_lab(read_back=probe)
        self.assertEqual(result["snapshot"]["retained"], "base")
        self.assertEqual(result["rounds"][-1]["operation"], "QUARANTINED")

    def test_workflow_not_auto_published(self):
        rule = self.run_lab()["rule_review"]
        self.assertEqual(rule["active"], "v1")
        self.assertEqual(rule["status"], "REVIEW_REQUIRED")
        self.assertEqual(rule["saved"], 2)
        self.assertTrue(rule["cases"][1]["queued"])
        self.assertFalse(rule["cases"][1]["new"])

    def test_single_scene_not_enough(self):
        del self.controls[3:]
        self.assertEqual(self.run_lab()["rule_review"]["status"], "HOLD")

    def test_false_rejection_holds_rule(self):
        self.controls.append(["original", "v1", "v2", "v1", True])
        self.controls.append(["original", "v1", "v2", "v2", False])
        self.assertEqual(self.run_lab()["rule_review"]["status"], "HOLD")

    def test_view_and_snapshot_match_ledger(self):
        trace = self.run_lab()
        view = build(trace)
        self.assertEqual(len(view["sections"][0]["rows"]), len(trace["rounds"]))
        for row, summary, cells in zip(trace["rounds"], trace["snapshot"]["outcomes"],
                                        view["sections"][0]["rows"]):
            self.assertEqual(summary, {k: row[k] for k in summary})
            self.assertEqual((row["id"], row["retained"], row["next"]),
                             (cells[0], cells[5], cells[6]))
