# chip-meta-ai — Laporan Satelit LEO — AI Onboard Citra

Dihasilkan oleh chip-meta-ai v1.2.0 (`python3 -m chipmeta report --workload satelit-leo`). Manifest regenerasi: `output/GENERATION_MANIFEST.md`.

Domain: **satelit** · Klasifikasi citra bumi di orbit, daya dari panel surya, radiasi 50 krad.

| Parameter | Nilai |
|---|---|
| Operasi/task | 6e+11 |
| Lalu lintas memori/task | 4.20 GB |
| Jejak memori model | 4.0 GB |
| Target latensi | 500 ms |
| Target throughput | 2.0/s |
| Anggaran daya | 35 W |
| Rentang suhu | -55..85 °C |
| Radiasi wajib | 50 krad |
| Keselamatan wajib | space-grade |

## Ranking konfigurasi layak (skor 0-100)

| # | Skor | Chiplet | Memori | Package | Latensi ms | Daya W | Biaya $ | Yield % | Dep. ekst. |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 27.5 | radhard-ai-r1x2 | sram-lpddr-radx1 | keramik-hermetis-space | 28.4 | 30.8 | 1325 | 89.7 | 0.68 |
| 2 | 26.9 | radhard-cpu-r1x2 | sram-lpddr-radx1 | keramik-hermetis-space | 28.4 | 30.3 | 1145 | 91.6 | 0.67 |

Catatan per konfigurasi:
- #1 radhard-ai-r1: 2x chiplet (redundansi/paralel)
- #2 radhard-cpu-r1: compute-bound: mendekati puncak roofline
- #2 radhard-cpu-r1: 2x chiplet (redundansi/paralel)

## Rencana Terafab untuk konfigurasi teratas (10.000 unit, Fase 2)

- Chiplet: Rad-Hard AI R1 (4x4 systolic) (28nm, 49mm²)
- Yield keseluruhan estimasi: 79.0% (die 96.2% × proses 82.1%)
- Wafer dibutuhkan: 9.4 (>= 1063.9 dies baik/wafer)
- Bottleneck: Mask shop / reticle (0.4 tool-hours)
- Waktu siklus kasar: 23.4 hari
- Skor kemandirian Fase 2: 0.76 · masih eksternal: Singulasi + KGD test memori, Stacking HBM, Lab kualifikasi reliabilitas (sampling)

Roadmap ringkas:
- Fase 0 — Fabrikasi eksternal terkelola: 28-40 (foundry mitra), BGA/QFN, LPDDR, kemandirian 0.02 — Produk pertama jalan; ketergantungan tinggi tapi terkendali kontrak.
- Fase 1 — Pilot line mandiri node matang: 28nm, BGA, fan-out SiP, LPDDR, kemandirian 0.52 — Chiplet robot & parkir otonom diproduksi internal; litho 193i.
- Fase 2 — Pengemasan lanjut internal: 16-28nm, interposer 2.5D, bump/TSV, kemandirian 0.76 — Chiplet AI kendaraan otonom + HBM beli jadi terintegrasi internal.
- Fase 3 — Node lanjut & memori internal pilot: 7nm (EUV mitra terbatas), 2.5D + stack 3D, HBM pilot, kemandirian 0.85 — AI Core S16 dan HBM internal pilot; EUV tetap titik rawan eksternal.
- Fase 4 — Terafab penuh terintegrasi: 7-16nm balok, 2.5D/3D penuh, fan-out, chiplet hub, kemandirian 0.89 — Kemandirian maksimal: desain-fab-memori-kemas-uji satu atap + satelit rad-hard line.

## Risiko rantai pasok

- Komponen dipetakan: 16 · rata-rata dependensi eksternal 0.64
- Kritis (skor ≥70): 1 — Scanner EUV (<10nm)

| Komponen | Risiko | Mitigasi |
|---|---|---|
| Scanner EUV (<10nm) | 99 (kritis) | DUAL-SOURCE wajib: kualifikasi pemasok kedua + buffer stock kritis. Tetap eksternal terkelola (tidak realistis internalisasi penuh). |
| IP core PCIe/NoC | 65 (tinggi) | DUAL-SOURCE wajib: kualifikasi pemasok kedua + buffer stock kritis. Jalur internalisasi Fase 2. |
| HBM3 stack | 59 (tinggi) | Kualifikasi dua pemasok + safety stock 3 bulan. Jalur internalisasi Fase 3. |
| Sel surya & baterai satelit | 56 (tinggi) | Buffer stock 6-12 bulan + kontrak kapasitas jangka panjang. Tetap eksternal terkelola (tidak realistis internalisasi penuh). |
| Scanner 193i (28nm+) | 55 (tinggi) | Buffer stock 6-12 bulan + kontrak kapasitas jangka panjang. Jalur internalisasi Fase 1. |

> Estimasi analitik tingkat sistem (roofline). Verifikasi silicon, PDK foundry, dan pengujian fisik tetap diperlukan sebelum produksi.
