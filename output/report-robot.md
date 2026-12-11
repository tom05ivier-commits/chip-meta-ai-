# chip-meta-ai — Laporan Robot Humanoid — Kontrol & Persepsi

Dihasilkan oleh chip-meta-ai v1.2.0 (`python3 -m chipmeta report --workload robot-humanoid`). Manifest regenerasi: `output/GENERATION_MANIFEST.md`.

Domain: **robot** · Loop kontrol 50 Hz, persepsi tubuh penuh, redundansi sensor.

| Parameter | Nilai |
|---|---|
| Operasi/task | 9e+11 |
| Lalu lintas memori/task | 9.50 GB |
| Jejak memori model | 9.0 GB |
| Target latensi | 20 ms |
| Target throughput | 50.0/s |
| Anggaran daya | 80 W |
| Rentang suhu | -10..85 °C |
| Radiasi wajib | 0 krad |
| Keselamatan wajib | ASIL-B |

## Ranking konfigurasi layak (skor 0-100)

| # | Skor | Chiplet | Memori | Package | Latensi ms | Daya W | Biaya $ | Yield % | Dep. ekst. |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 27.6 | vision-dsp-v2x2 | lpddr5-32gbx2 | interposer-2.5d | 12.5 | 63.8 | 600 | 84.4 | 0.71 |
| 2 | 25.5 | vision-dsp-v2x2 | lpddr5-32gbx2 | fanout-sip | 12.5 | 63.8 | 448 | 89.0 | 0.61 |
| 3 | 24.0 | vision-dsp-v2x2 | hbm3-16gbx1 | interposer-2.5d | 12.5 | 57.8 | 670 | 77.5 | 0.77 |
| 4 | 23.5 | ai-core-s4x2 | lpddr5-32gbx2 | interposer-2.5d | 15.2 | 62.0 | 566 | 86.6 | 0.69 |
| 5 | 21.8 | ai-core-s4x2 | lpddr5-32gbx2 | fanout-sip | 15.2 | 62.0 | 414 | 91.3 | 0.59 |

Catatan per konfigurasi:
- #1 vision-dsp-v2: 2x chiplet (redundansi/paralel)
- #2 vision-dsp-v2: 2x chiplet (redundansi/paralel)
- #3 vision-dsp-v2: 2x chiplet (redundansi/paralel)
- #3 vision-dsp-v2: butuh interposer 2.5D/3D + HBM eksternal
- #4 ai-core-s4: compute-bound: mendekati puncak roofline
- #4 ai-core-s4: 2x chiplet (redundansi/paralel)
- #5 ai-core-s4: compute-bound: mendekati puncak roofline
- #5 ai-core-s4: 2x chiplet (redundansi/paralel)

## Rencana Terafab untuk konfigurasi teratas (10.000 unit, Fase 2)

- Chiplet: Vision DSP V2 (22nm, 30mm²)
- Yield keseluruhan estimasi: 79.5% (die 96.8% × proses 82.1%)
- Wafer dibutuhkan: 5.6 (>= 1775.4 dies baik/wafer)
- Bottleneck: Mask shop / reticle (0.2 tool-hours)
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
