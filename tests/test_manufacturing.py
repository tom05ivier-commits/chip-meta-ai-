# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
import json
import unittest

from chipmeta.manufacturing import (
    build_bom, lot_traveler, render_manufacturing_doc, resolve_config, sbom, test_plan,
)
from chipmeta.supplychain import SUPPLIERS
from chipmeta.terafab import FAB_STEPS, steps_for_config


class TestBOM(unittest.TestCase):
    def test_bom_satellite_default_optimizer(self):
        bom = build_bom("satelit-leo", phase=2)
        self.assertTrue(bom["config"]["feasible"], bom["result"]["violations"])
        self.assertIn("radhard", bom["config"]["chiplet"])
        self.assertGreater(bom["known_cost_per_unit_usd"], 0)
        ids = [i["id"] for i in bom["items"] if "id" in i]
        self.assertIn(bom["config"]["chiplet"], ids)
        self.assertIn(bom["config"]["memory"], ids)

    def test_bom_av_includes_safety_mcu(self):
        bom = build_bom("av-persepsi-l4", phase=1)
        self.assertTrue(bom["config"]["safety_mcu"])
        self.assertIn("safety-mcu-lockstep", [i.get("id") for i in bom["items"]])

    def test_bom_explicit_config_and_phase_source(self):
        bom = build_bom("robot-amr", phase=2, chiplet_id="vision-dsp-v2",
                        memory_id="hbm3-16gb", package_id="interposer-2.5d")
        self.assertTrue(bom["config"]["feasible"], bom["result"]["violations"])
        mem = next(i for i in bom["items"] if i.get("id") == "hbm3-16gb")
        self.assertEqual(mem["source"], "eksternal")  # HBM baru internal Fase 3
        bom3 = build_bom("robot-amr", phase=3, chiplet_id="vision-dsp-v2",
                         memory_id="hbm3-16gb", package_id="interposer-2.5d")
        mem3 = next(i for i in bom3["items"] if i.get("id") == "hbm3-16gb")
        self.assertEqual(mem3["source"], "internal")

    def test_partial_config_rejected(self):
        with self.assertRaises(ValueError):
            resolve_config("robot-amr", chiplet_id="ai-core-s4")


class TestTraveler(unittest.TestCase):
    def test_steps_order_and_locations(self):
        trav = lot_traveler("ai-core-s8", phase=2, demand_units=10000)
        self.assertEqual([s["step_id"] for s in trav["steps"]],
                         [s.id for s in steps_for_config(16)])
        by_id = {s["step_id"]: s for s in trav["steps"]}
        self.assertIn("litho_193i", by_id)  # node 16nm memakai 193i, bukan EUV
        self.assertTrue(by_id["litho_193i"]["location"].startswith("internal"))  # 193i internal mulai Fase 1 (Fase 2 >= 1)
        trav7 = lot_traveler("ai-core-s16", phase=2)
        euv = next(s for s in trav7["steps"] if s["step_id"] == "litho_euv")
        self.assertTrue(euv["location"].startswith("eksternal"))  # EUV tidak pernah penuh internal
        self.assertTrue(by_id["etch"]["location"].startswith("internal"))   # Fase 2 >= 1
        self.assertTrue(by_id["bump"]["location"].startswith("internal"))   # mulai Fase 2

    def test_cumulative_yield_monotonic(self):
        trav = lot_traveler("ai-core-s16", phase=3, demand_units=5000)
        cum = [s["cumulative_yield_pct"] for s in trav["steps"]]
        self.assertEqual(cum, sorted(cum, reverse=True))
        self.assertLess(cum[-1], 100.0)
        self.assertGreater(trav["plan"]["wafers_needed"], 0)

    def test_qc_gates_on_stage_ends(self):
        trav = lot_traveler("ai-core-s4", phase=1)
        gated = {s["stage"] for s in trav["steps"] if s["qc_gate"]}
        self.assertTrue({"front_end", "wafer_test", "packaging", "final_test"} <= gated)
        self.assertIn("preparation", gated)  # gerbang incoming mask (QC-IN)


class TestTestPlanSBOMDoc(unittest.TestCase):
    def test_test_plan_satellite_has_radiation(self):
        tp = test_plan("satelit-leo")
        ids = [t["id"] for t in tp["tests"]]
        self.assertIn("TP-07", ids)
        self.assertTrue(any("secure boot" in t["name"].lower() for t in tp["tests"]))

    def test_test_plan_av_has_safety(self):
        tp = test_plan("av-persepsi-l4")
        self.assertTrue(any("ASIL-D" in t["name"] for t in tp["tests"]))

    def test_sbom_matches_suppliers(self):
        self.assertEqual(sbom()["count"], len(SUPPLIERS))
        risks = [i["risk_score"] for i in sbom()["items"]]
        self.assertEqual(risks, sorted(risks, reverse=True))

    def test_render_doc_sections(self):
        doc = render_manufacturing_doc("robot-humanoid", phase=2, demand_units=5000)
        for needle in ["Bill of Materials", "Lot Traveler", "Rencana Uji", "SBOM", "secure boot", "QC-FT"]:
            self.assertIn(needle, doc)


class TestManufacturingCLI(unittest.TestCase):
    def run_main(self, argv):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            from chipmeta.cli import main
            code = main(argv)
        return code, buf.getvalue()

    def test_cli_json(self):
        code, out = self.run_main(["manufacturing", "--workload", "satelit-leo", "--json"])
        data = json.loads(out)
        self.assertEqual(code, 0)
        self.assertTrue(data["bom"]["config"]["feasible"])
        self.assertEqual(data["sbom"]["count"], len(SUPPLIERS))

    def test_cli_partial_config_rejected(self):
        code, _ = self.run_main(["manufacturing", "--workload", "robot-amr", "--chiplet", "ai-core-s4"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
