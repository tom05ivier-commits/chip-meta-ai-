# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
import json
import unittest

from chipmeta.cli import main


class TestCLI(unittest.TestCase):
    def run_main(self, argv):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(argv)
        return code, buf.getvalue()

    def test_catalog(self):
        code, out = self.run_main(["catalog"])
        self.assertEqual(code, 0)
        self.assertIn("AI Core S8", out)

    def test_simulate_json(self):
        code, out = self.run_main(["simulate", "--workload", "av-persepsi-l4", "--chiplet", "ai-core-s4",
                                    "--memory", "hbm3-16gb", "--package", "interposer-2.5d",
                                    "--count", "2", "--safety-mcu", "--json"])
        data = json.loads(out)
        self.assertTrue(data["feasible"], data)

    def test_optimize_robot(self):
        code, out = self.run_main(["optimize", "--workload", "robot-amr", "--top", "2"])
        self.assertEqual(code, 0)
        self.assertIn("skor=", out)

    def test_verify_perfect(self):
        code, out = self.run_main(["verify"])
        self.assertEqual(code, 0, out)
        self.assertIn("100.0", out)

    def test_terafab_and_security(self):
        code, out = self.run_main(["terafab", "--demand", "5000", "--phase", "2"])
        self.assertEqual(code, 0)
        self.assertIn("Terafab", out)
        code, out = self.run_main(["security"])
        self.assertEqual(code, 0)
        self.assertIn("100.0", out)


if __name__ == "__main__":
    unittest.main()
