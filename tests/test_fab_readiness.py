# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
"""Gerbang layak-fabrikasi tingkat RTL: simulasi golden + sintesis penuh.

Tes ini menjalankan tools nyata (iverilog/vvp, yosys) bila tersedia:
- tb_systolic: semua psum diperiksa terhadap formula harapan + acc_clear
- tb_memory: tulis/baca kembali + tepat satu pulsa rsp_valid
- tb_noc: routing XY ke empat arah
- yosys synth per top module; array 4x4 tidak boleh terdisolusi (sel > 1000)
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from chipmeta.rtl import generate_all

HAVE_IVERILOG = shutil.which("iverilog") is not None and shutil.which("vvp") is not None
HAVE_YOSYS = shutil.which("yosys") is not None


def _gen(tmp: Path) -> Path:
    files = generate_all(4, 4)
    for name, content in files.items():
        (tmp / name).write_text(content, encoding="utf-8")
    return tmp


def _run(cmd, cwd, timeout=120):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)


@unittest.skipUnless(HAVE_IVERILOG, "iverilog/vvp tidak tersedia")
class TestSimulationGolden(unittest.TestCase):
    def test_systolic_golden(self):
        with tempfile.TemporaryDirectory() as td:
            rtl = _gen(Path(td))
            r = _run(["iverilog", "-o", "tb.vvp", "pe.v", "systolic_array.v", "tb_systolic_4x4.v"], rtl)
            self.assertEqual(r.returncode, 0, r.stderr)
            v = _run(["vvp", "tb.vvp"], rtl, timeout=60)
            self.assertEqual(v.returncode, 0, v.stdout + v.stderr)
            self.assertIn("TB PASS", v.stdout)

    def test_memory_and_noc(self):
        with tempfile.TemporaryDirectory() as td:
            rtl = _gen(Path(td))
            r = _run(["iverilog", "-o", "tbm.vvp", "memory_controller.v", "tb_memory.v"], rtl)
            self.assertEqual(r.returncode, 0, r.stderr)
            v = _run(["vvp", "tbm.vvp"], rtl, timeout=60)
            self.assertIn("TB PASS", v.stdout, v.stdout + v.stderr)
            r = _run(["iverilog", "-o", "tbn.vvp", "noc_router.v", "tb_noc.v"], rtl)
            self.assertEqual(r.returncode, 0, r.stderr)
            v = _run(["vvp", "tbn.vvp"], rtl, timeout=60)
            self.assertIn("TB PASS", v.stdout, v.stdout + v.stderr)


@unittest.skipUnless(HAVE_IVERILOG, "iverilog/vvp tidak tersedia")
class TestScalability(unittest.TestCase):
    def test_8x8_golden_and_16x16_compile(self):
        with tempfile.TemporaryDirectory() as td:
            rtl = _gen(Path(td))  # 4x4 default; generateAll loop below overrides sizes
            for size, run_tb in ((8, True), (16, False), (1, False)):
                files = generate_all(size, size)
                for name, content in files.items():
                    (rtl / name).write_text(content, encoding="utf-8")
                r = _run(["iverilog", "-o", f"tb{size}.vvp", "pe.v", "systolic_array.v",
                          f"tb_systolic_{size}x{size}.v"], rtl, timeout=120)
                self.assertEqual(r.returncode, 0, r.stderr)
                if run_tb:
                    v = _run(["vvp", f"tb{size}.vvp"], rtl, timeout=120)
                    self.assertEqual(v.returncode, 0, v.stdout + v.stderr)
                    self.assertIn("TB PASS", v.stdout)


@unittest.skipUnless(HAVE_YOSYS, "yosys tidak tersedia")
class TestSynthesis(unittest.TestCase):
    def _synth_cells(self, rtl: Path, top: str, pre: str = "") -> int:
        files = " ".join(sorted(f.name for f in rtl.glob("chiplet_top_*.v") if f.name.startswith("chiplet_top_"))) \
            if list(rtl.glob("chiplet_top_*.v")) else "chiplet_top_4x4.v"
        script = (f"read_verilog pe.v systolic_array.v memory_controller.v noc_router.v {files}; "
                  f"{pre} synth -top {top}; check; stat")
        r = _run(["yosys", "-p", script], rtl, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])
        cells = 0
        for line in (r.stdout + r.stderr).splitlines():
            if "Number of cells" in line:
                try:
                    cells = int(line.rsplit(None, 1)[-1])  # ambil tahap terakhir sintesis
                except ValueError:
                    pass
        return cells

    def test_array_synthesizes_nonempty(self):
        with tempfile.TemporaryDirectory() as td:
            rtl = _gen(Path(td))
            cells = self._synth_cells(rtl, "systolic_array_4x4")
            self.assertGreater(cells, 1000, f"array terdisolusi: hanya {cells} sel")

    def test_8x8_cells_scale(self):
        with tempfile.TemporaryDirectory() as td:
            rtl = Path(td)
            for name, content in generate_all(8, 8).items():
                (rtl / name).write_text(content, encoding="utf-8")
            cells8 = self._synth_cells(rtl, "systolic_array_8x8")
            # 64 PE vs 16 PE pada 4x4 (18.448 sel): harus jauh lebih besar
            self.assertGreater(cells8, 40000, f"skala 8x8 tidak wajar: {cells8} sel")

    def test_memory_noc_chiplet_synthesize(self):
        with tempfile.TemporaryDirectory() as td:
            rtl = _gen(Path(td))
            # Memori diperkecil via chparam agar sintesis generik cepat;
            # yang dibuktikan adalah synthesizability, bukan ukuran penuh.
            cells = self._synth_cells(
                rtl, "memory_controller",
                pre="chparam -set DEPTH 16 -set DATA_W 32 memory_controller;")
            self.assertGreater(cells, 0)
            self.assertGreater(self._synth_cells(rtl, "noc_router_0"), 0)
            self.assertGreater(
                self._synth_cells(rtl, "chiplet_top_4x4",
                                  pre="chparam -set DEPTH 16 -set DATA_W 32 memory_controller;"), 0)


class TestFabGateScriptHardening(unittest.TestCase):
    """fab_gate.sh tidak boleh hijau palsu: tanpa pipeline penentu status,
    temp via mktemp+trap, timeout di semua tool eksternal, dan langkah [5/5]
    membandingkan artefak committed dengan regenerasi (drift = gagal)."""

    SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "fab_gate.sh"

    def test_script_hardened(self):
        text = self.SCRIPT.read_text(encoding="utf-8")
        self.assertIn("mktemp -d", text)
        self.assertIn("trap", text)
        self.assertIn("timeout 300 yosys", text)
        self.assertIn("timeout 120 vvp", text)
        self.assertNotIn("/tmp/opencode", text)
        self.assertIn('cmp -s "$WORK/gen/$f"', text)
        # status pipeline berbahaya (perintah | tail/tee) dilarang untuk langkah penentu
        for bad in ("2>&1 | tail", "2>&1 | tee", "verify | tail", "| tee"):
            self.assertNotIn(bad, text)

    def test_sha256sums_matches_manifest(self):
        import hashlib
        import re
        base = self.SCRIPT.resolve().parent.parent
        sums = (base / "output" / "SHA256SUMS").read_text(encoding="utf-8").strip().splitlines()
        self.assertGreaterEqual(len(sums), 7)
        for line in sums:
            digest, rel = line.split()
            actual = hashlib.sha256((base / rel).read_bytes()).hexdigest()
            self.assertEqual(actual, digest, rel)


if __name__ == "__main__":
    unittest.main()
