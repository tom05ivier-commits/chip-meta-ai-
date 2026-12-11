# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
import unittest

from chipmeta.supplychain import assess, risk_score, SUPPLIERS, summary
from chipmeta.terafab import compound_yield, independence_score, plan_fab, roadmap


class TestTerafab(unittest.TestCase):
    def test_compound_yield_range(self):
        y = compound_yield()
        self.assertGreater(y, 0.5)
        self.assertLess(y, 1.0)

    def test_independence_increases_with_phase(self):
        scores = [independence_score(p) for p in range(5)]
        self.assertEqual(scores, sorted(scores))
        self.assertGreater(scores[-1], scores[0])

    def test_plan_fab_wafers(self):
        plan = plan_fab(10000, 64.0, 16, phase=2)
        self.assertGreater(plan["wafers_needed"], 0)
        self.assertGreater(plan["good_dies_per_wafer"], 0)
        # wafer lebih banyak untuk demand lebih besar
        plan2 = plan_fab(20000, 64.0, 16, phase=2)
        self.assertGreater(plan2["wafers_needed"], plan["wafers_needed"])

    def test_roadmap_phases(self):
        rm = roadmap()
        self.assertEqual(len(rm), 5)
        self.assertIn("28nm", rm[1]["node_nm"])


class TestSupply(unittest.TestCase):
    def test_risk_euv_highest(self):
        euv = next(s for s in SUPPLIERS if "EUV" in s.component)
        internal = next(s for s in SUPPLIERS if s.source == "internal")
        self.assertGreater(risk_score(euv), risk_score(internal))

    def test_assess_sorted_and_mitigated(self):
        rows = assess()
        self.assertEqual([r["risk_score"] for r in rows], sorted((r["risk_score"] for r in rows), reverse=True))
        self.assertTrue(all(r["mitigation"] for r in rows))
        s = summary()
        self.assertGreaterEqual(s["critical_count"], 1)


if __name__ == "__main__":
    unittest.main()
