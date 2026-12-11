# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
import unittest

from chipmeta.simulator import dies_per_wafer, poisson_yield, simulate, package_compatible


class TestSimulator(unittest.TestCase):
    def test_hbm_requires_advanced_package(self):
        r = simulate("av-persepsi-l4", "ai-core-s8", "hbm3-16gb", "bga-otomotif", safety_mcu=True)
        self.assertFalse(r.feasible)
        self.assertTrue(any("tidak kompatibel" in v for v in r.violations))

    def test_av_feasible_config(self):
        # Konfigurasi redundan yang lolos termal WORST-CASE (ambient 105C):
        # 2x ai-core-s4 (node matang) + HBM + interposer cold plate.
        r = simulate("av-persepsi-l4", "ai-core-s4", "hbm3-16gb", "interposer-2.5d",
                     chiplet_count=2, memory_count=1, safety_mcu=True)
        self.assertTrue(r.feasible, r.violations)
        self.assertGreater(r.effective_tops, 50)
        self.assertLess(r.latency_ms, 50)
        self.assertLessEqual(r.junction_worst_c, 125)

    def test_worst_case_ambient_rejects_hot_config(self):
        r = simulate("av-persepsi-l4", "ai-core-s8", "hbm3-16gb", "interposer-2.5d",
                     chiplet_count=2, safety_mcu=True)
        self.assertFalse(r.feasible)
        self.assertTrue(any("worst-case" in v for v in r.violations))

    def test_traffic_must_cover_footprint(self):
        from chipmeta.catalog import WORKLOADS
        for wl in WORKLOADS.values():
            self.assertGreaterEqual(wl.bytes_per_task, wl.memory_footprint_gb * 1e9, wl.id)

    def test_systolic_tops_identity(self):
        from chipmeta.catalog import CHIPLETS
        from chipmeta.simulator import derived_peak_tops
        for c in CHIPLETS.values():
            if c.tops_basis == "systolic tile farm":
                self.assertAlmostEqual(derived_peak_tops(c), c.peak_int8_tops, places=6, msg=c.id)

    def test_satellite_needs_radhard(self):
        bad = simulate("satelit-leo", "ai-core-s8", "lpddr5-16gb", "bga-otomotif")
        self.assertTrue(any("radiasi" in v for v in bad.violations))
        good = simulate("satelit-leo", "radhard-ai-r1", "sram-lpddr-rad", "keramik-hermetis-space",
                        chiplet_count=2)
        self.assertTrue(good.feasible, good.violations)
        # Package non-space untuk misi radiasi wajib ditolak
        bad_pkg = simulate("satelit-leo", "radhard-ai-r1", "sram-lpddr-rad", "fanout-sip", chiplet_count=2)
        self.assertTrue(any("space-rated" in v for v in bad_pkg.violations))

    def test_robot_power_budget(self):
        r = simulate("robot-amr", "ai-core-s16", "hbm3e-24gb", "interposer-2.5d")
        self.assertTrue(any("anggaran" in v or "package" in v for v in r.violations))

    def test_dies_and_yield(self):
        self.assertGreater(dies_per_wafer(25), dies_per_wafer(144))
        self.assertGreater(poisson_yield(25, 28), poisson_yield(144, 7))
        self.assertLess(poisson_yield(100, 28), 1.0)

    def test_package_compatible_helper(self):
        self.assertTrue(package_compatible("hbm3-16gb", "interposer-2.5d"))
        self.assertFalse(package_compatible("hbm3-16gb", "qfn-sederhana"))
        self.assertTrue(package_compatible("lpddr5-16gb", "bga-otomotif"))


if __name__ == "__main__":
    unittest.main()
