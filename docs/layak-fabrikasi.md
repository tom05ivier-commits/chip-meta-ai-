# Kriteria Layak Fabrikasi (chip-meta-ai, tingkat perangkat lunak/RTL)

Dokumen ini mendefinisikan secara eksplisit arti "layak fabrikasi" dalam
cakupan repositori ini — dan apa yang secara sengaja TIDAK diklaim.

## Yang dimaksud "layak fabrikasi" di sini

Desain dinyatakan layak fabrikasi *tingkat perangkat lunak/RTL* bila
**seluruh** gerbang berikut lulus dalam satu perintah `scripts/fab_gate.sh`:

| # | Kriteria | Bukti (perintah) | Status |
|---|---|---|---|
| F1 | Unit test Python lolos | `python3 -m unittest discover -s tests` | PASS (68 tes) |
| F2 | Verifikasi internal (termasuk cek adversarial & nilai emas) | `python3 -m chipmeta verify` → 100/100, 28/28 | PASS |
| F3 | Array systolic self-checking benar secara aritmetika (semua psum vs formula harapan, `acc_clear`, valid drain, tanpa X) | testbench golden di `rtl/tb_systolic_4x4.v` via iverilog | PASS |
| F4 | Memory controller fungsional (tulis/baca, satu pulsa `rsp_valid`, paritas) | `rtl/tb_memory.v` | PASS |
| F5 | Router NoC XY fungsional (lokal/timur/barat/selatan dari satu node) | `rtl/tb_noc.v` | PASS |
| F6 | Sintesis generik yosys penuh per top (`systolic_array_4x4`, `memory_controller`, `noc_router_0`, `chiplet_top_4x4`) tanpa error/`check` problems, dan array tidak terdisolusi (>1000 sel; terukur ±18,4k sel) | langkah [4/5] `fab_gate.sh` | PASS |
| F7 | Model HW fisik konsisten: TOPS = turunan tile farm, termal worst-case ambient, lalu lintas ≥ footprint, margin radiasi ≥1,5×, redundansi ditegakkan | `tests/test_simulator.py`, cek verify | PASS |
| F8 | Keamanan: probe ruleset firewall nyata + gerbang rilis fail-closed (`release_allowed`), firmware terverifikasi hash+tanda tangan+anti-rollback | `chipmeta/security.py`, TP-04/TP-05 | PASS |
| F9 | Paket manufaktur terverifikasi identik dengan regenerasi (drift = gagal), termasuk sensitivitas | langkah [5/5] `fab_gate.sh` memakai `cmp`; `output/GENERATION_MANIFEST.md` + `output/SHA256SUMS` | PASS |

## Yang secara eksplisit TIDAK diklaim (di luar gerbang ini)

- **Tidak ada tape-out/silicon**: tidak ada PDK foundry, DRC/LVS, STA
  timing, atau pengukuran fisik. Sintesis yosys bersifat generik.
- **Tidak ada PHY**: LPDDR/HBM/UCIe, DLL/PLL, dan IO ring belum dimodelkan;
  `memory_controller` adalah SRAM-backed dan `noc_router` tanpa FIFO/backpressure.
- **Tidak ada DFT/qual fisik**: scan/MBIST belum ada; HTOL/TC/HAST/ESD
  (TP-08..TP-10) adalah rencana uji yang membutuhkan fasilitas nyata.
- **Angka TOPS/latensi/biaya** adalah estimasi model tingkat sistem dengan
  asumsi yang tertulis di `chipmeta/simulator.py` dan `catalog.py`
  (chiplet = tile farm; satu tile di-RTL-kan sebagai building block).

## Cara menjalankan gerbang

```bash
sh scripts/fab_gate.sh        # semua langkah F1..F9, berhenti pada kegagalan pertama
```

Tanda tangan manusia atas checklist di `docs/signoff.md` tetap merupakan
langkah tindak-lanjut organisasi — gerbang perangkat lunak tidak
menggantikannya.
