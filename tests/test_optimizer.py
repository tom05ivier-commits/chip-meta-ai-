# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
import unittest

from chipmeta.catalog import WORKLOADS
from chipmeta.optimizer import optimize


class TestOptimizer(unittest.TestCase):
    def test_all_workloads_have_feasible(self):
        for wid in WORKLOADS:
            ranked = optimize(wid, top_n=3)
            self.assertGreaterEqual(len(ranked), 1, f"workload {wid} tanpa konfigurasi layak")
            self.assertTrue(all(c.result.feasible for c in ranked))

    def test_ranked_by_score_desc(self):
        ranked = optimize("av-persepsi-l4", top_n=5)
        scores = [c.score for c in ranked]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_max_power_filter(self):
        ranked = optimize("robot-amr", top_n=5, max_power_w=35)
        self.assertTrue(all(c.result.power_w <= 35 for c in ranked))

    def test_satellite_picks_radhard(self):
        ranked = optimize("satelit-leo", top_n=3)
        self.assertTrue(any("radhard" in c.result.chiplet_id for c in ranked))

    def test_mandiri_preference(self):
        normal = optimize("av-parkir", top_n=5)
        mandiri = optimize("av-parkir", top_n=5, prefer_mandiri=True)
        self.assertGreaterEqual(len(mandiri), 1)
        # skor mandiri mode boleh berbeda, tapi konfigurasi tetap layak
        self.assertTrue(all(c.result.feasible for c in mandiri))


if __name__ == "__main__":
    unittest.main()
