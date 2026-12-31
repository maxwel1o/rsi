import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from replay import replay


class ReplayTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "references/demo.json").read_text(encoding="utf8"))
        self.policy = self.data["policy"]
        self.good = self.data["trials"][2]

    def outcome(self):
        self.data["trials"] = [self.good]
        return replay(self.data)

    def decision(self):
        result = self.outcome()
        self.assertEqual(result["retained"], "base")
        return result["rounds"][0]["decision"]

    def test_sequence(self):
        report = replay(self.data)
        rounds = report["rounds"]
        self.assertEqual([r["decision"] for r in rounds],
                         ["REJECT", "RETEST", "ACCEPT", "STALE", "REJECT", "ACCEPT"])
        self.assertEqual([r["retained"] for r in rounds],
                         ["base", "base", "c3", "c3", "c3", "c6"])
        self.assertEqual(rounds[4]["reason"], "regression: 4")
        self.assertTrue(report["ready_for_independent_validation"])

    def test_absolute_target(self):
        report = self.outcome()
        self.assertEqual(report["retained"], "c3")
        self.assertEqual(report["rounds"][0]["missed_targets"], ["4"])
        self.assertFalse(report["ready_for_independent_validation"])

    def test_tolerance_does_not_imply_exact(self):
        self.policy["required"].append("exact")
        self.assertEqual(self.decision(), "UNVERIFIED")

    def test_missing_group(self):
        del self.good["pairs"]["4"]
        self.assertEqual(self.decision(), "UNVERIFIED")

    def test_missing_evidence(self):
        del self.good["evidence"]
        self.assertEqual(self.decision(), "UNVERIFIED")

    def test_drift(self):
        for key in ("protocol", "reference"):
            self.good[key] = "other"
            self.assertEqual(self.decision(), "INVALID")
            self.good[key] = self.policy[key]

    def test_bad_measurement(self):
        for value in (True, 0, -1, float("nan"), float("inf"), "8"):
            self.good["pairs"]["1"][0][0] = value
            self.assertEqual(self.decision(), "INVALID")

    def test_noise_boundary(self):
        self.policy["min_gain_pct"] = 1
        self.good["pairs"]["1"] = [[10, 9.9]] * 3
        self.assertEqual(self.decision(), "RETEST")

    def test_minimum_gain(self):
        self.good["pairs"]["1"] = [[10, 9.85]] * 3
        self.assertEqual(self.decision(), "RETEST")

    def test_throughput(self):
        self.policy.update(direction="max", metric="throughput", unit="tokens/s",
                           targets={"load": 102})
        self.good["pairs"] = {"load": [[100, 102]] * 3}
        self.assertTrue(self.outcome()["ready_for_independent_validation"])

    def test_duplicate_id(self):
        self.data["trials"].append(self.good)
        with self.assertRaises(ValueError):
            replay(self.data)

    def test_empty_policy(self):
        self.policy["required"] = []
        with self.assertRaises(ValueError):
            self.outcome()
