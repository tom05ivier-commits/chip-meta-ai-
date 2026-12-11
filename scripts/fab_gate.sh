#!/bin/sh
# fab_gate.sh — Gerbang kelayakan fabrikasi chip-meta-ai (tingkat perangkat lunak/RTL).
#
# Bukan tape-out fisik. Gerbang ini membuktikan, dalam satu perintah:
#   1. tes unit Python lolos
#   2. verifikasi internal 100/100
#   3. RTL hasil generate lolos simulasi iverilog dengan testbench MANDIRI (self-checking)
#   4. RTL lolos sintesis yosys penuh untuk setiap top module (bukan hanya cek parser)
#   5. artefak output/ yang ter-commit IDENTIK byte-per-byte dengan hasil
#      regenerasi saat ini (drift antara generator dan artefak = GAGAL;
#      perbarui artefak dengan perintah di output/GENERATION_MANIFEST.md)
#
# KEGAGALAN APA PUN membuat gate keluar non-nol pada langkah pertama yang
# gagal. Script ini sengaja TANPA pipeline penentu status (status pipeline
# di sh adalah status perintah terakhir) — setiap langkah menyimpan log ke
# file sementara dan memeriksa kode keluarnya secara eksplisit.
set -eu
command -v timeout >/dev/null 2>&1 || { echo "butuh GNU timeout" >&2; exit 1; }

SCRIPT_PATH=$(readlink -f "$0" 2>/dev/null || echo "$0")
cd "$(dirname "$SCRIPT_PATH")/.."

WORK=$(mktemp -d "${TMPDIR:-/tmp}/chipmeta-fabgate.XXXXXX")
trap 'rm -rf "$WORK"' EXIT INT TERM

fail() { echo "FAB GATE GAGAL: $1" >&2; exit 1; }

echo "== [1/5] Unit tests =="
if ! python3 -m unittest discover -s tests >"$WORK/tests.log" 2>&1; then
  tail -20 "$WORK/tests.log"; fail "langkah 1 unit tests"
fi
tail -3 "$WORK/tests.log"

echo "== [2/5] Verifikasi internal =="
if ! python3 -m chipmeta verify >"$WORK/verify.log" 2>&1; then
  cat "$WORK/verify.log"; fail "langkah 2 verifikasi internal"
fi
tail -2 "$WORK/verify.log"

echo "== [3/5] Regenerasi RTL + simulasi self-checking (iverilog) =="
python3 -m chipmeta rtl --size 4 --out rtl >/dev/null
timeout 120 iverilog -o "$WORK/tb.vvp" rtl/pe.v rtl/systolic_array.v rtl/tb_systolic_4x4.v \
  || fail "iverilog tb_systolic"
timeout 120 vvp "$WORK/tb.vvp" >"$WORK/tb.log" 2>&1 || fail "vvp tb_systolic"
grep -q "TB PASS" "$WORK/tb.log" || fail "tb_systolic tanpa TB PASS"
timeout 120 iverilog -o "$WORK/tbm.vvp" rtl/memory_controller.v rtl/tb_memory.v \
  || fail "iverilog tb_memory"
timeout 120 vvp "$WORK/tbm.vvp" >"$WORK/tbm.log" 2>&1 || fail "vvp tb_memory"
grep -q "TB PASS" "$WORK/tbm.log" || fail "tb_memory tanpa TB PASS"
timeout 120 iverilog -o "$WORK/tbn.vvp" rtl/noc_router.v rtl/tb_noc.v \
  || fail "iverilog tb_noc"
timeout 120 vvp "$WORK/tbn.vvp" >"$WORK/tbn.log" 2>&1 || fail "vvp tb_noc"
grep -q "TB PASS" "$WORK/tbn.log" || fail "tb_noc tanpa TB PASS"
grep -h "TB PASS" "$WORK"/tb*.log

echo "== [4/5] Sintesis yosys penuh per top module =="
ALLRTL="read_verilog rtl/pe.v rtl/systolic_array.v rtl/memory_controller.v rtl/noc_router.v rtl/chiplet_top_4x4.v"
for top in systolic_array_4x4 noc_router_0; do
  echo "-- synth $top"
  timeout 300 yosys -q -p "$ALLRTL; synth -top $top; check" \
    || fail "sintesis $top"
done
# Memori diperkecil via chparam (bukti synthesizability, bukan ukuran penuh)
for top in memory_controller chiplet_top_4x4; do
  echo "-- synth $top (mem diperkecil)"
  timeout 300 yosys -q -p "$ALLRTL; chparam -set DEPTH 16 -set DATA_W 32 memory_controller; synth -top $top; check" \
    || fail "sintesis $top"
done
# Array tidak boleh terdisolusi (output psum harus benar-benar terhubung):
# gerbang memakai ambang isi nyata 4x4 PE, bukan sekadar > 0.
timeout 300 yosys -p "read_verilog rtl/pe.v rtl/systolic_array.v; synth -top systolic_array_4x4; stat" \
  >"$WORK/stat.log" 2>&1 || fail "stat array"
CELLS=$(grep -E "Number of cells" "$WORK/stat.log" | tail -1 | awk '{print $NF}')
echo "sel array 4x4 hasil sintesis: $CELLS"
[ "$CELLS" -gt 1000 ] 2>/dev/null || fail "sintesis kosong/terdisolusi: hanya $CELLS sel"

echo "== [5/5] Verifikasi artefak committed identik dengan regenerasi =="
mkdir -p "$WORK/gen"
python3 -m chipmeta report --workload av-persepsi-l4 --out "$WORK/gen/report-kendaraan-otonom.md" >/dev/null
python3 -m chipmeta report --workload robot-humanoid --out "$WORK/gen/report-robot.md" >/dev/null
python3 -m chipmeta report --workload satelit-leo --out "$WORK/gen/report-satelit.md" >/dev/null
python3 -m chipmeta manufacturing --workload av-persepsi-l4 --phase 2 --out "$WORK/gen/manufaktur-kendaraan-otonom.md" >/dev/null
python3 -m chipmeta manufacturing --workload robot-humanoid --phase 2 --out "$WORK/gen/manufaktur-robot.md" >/dev/null
python3 -m chipmeta manufacturing --workload satelit-leo --phase 2 --out "$WORK/gen/manufaktur-satelit.md" >/dev/null
python3 -m chipmeta sensitivity --workload av-persepsi-l4 >"$WORK/gen/sensitivitas-av.md"
DRIFT=""
for f in report-kendaraan-otonom.md report-robot.md report-satelit.md \
         manufaktur-kendaraan-otonom.md manufaktur-robot.md manufaktur-satelit.md sensitivitas-av.md; do
  if ! cmp -s "$WORK/gen/$f" "output/$f"; then DRIFT="$DRIFT $f"; fi
done
[ -z "$DRIFT" ] || fail "artefak committed drift dari generator:$DRIFT (regenerasi dengan perintah di output/GENERATION_MANIFEST.md lalu perbarui manifest)"
echo "7 artefak output identik dengan hasil regenerasi"

echo "FAB GATE: PASS"
