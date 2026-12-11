# Roadmap Kemandirian Terafab

Skor kemandirian = fraksi tertimbang (langkah fab bobot 2 + item rantai
pasok bobot 1) yang sudah internal per fase
(`chipmeta.terafab.independence_score`): Fase 0-4 = 0,02 / 0,52 / 0,76 /
0,85 / 0,89 — naik tegas di setiap fase. Nilainya sengaja tidak pernah
1,00: litografi EUV (<10 nm) tetap eksternal di semua fase — komponen
risiko tertinggi dalam peta pasokan (skor 99/100). Litografi kini dipecah
193i (≥16 nm, internal mulai Fase 1) vs EUV (<10 nm, tidak pernah penuh).

| Fase | Fokus | Node internal | Pengemasan internal | Masih eksternal |
|---|---|---|---|---|
| 0 | Produk jalan via mitra | — (28–40 mitra) | — | semua fab |
| 1 | Pilot line node matang | 28 nm front-end, uji wafer/akhir | BGA, fan-out, dicing | litografi lanjut, HBM, EDA |
| 2 | Pengemasan lanjut | +16 nm | bump/TSV, hybrid bonding, interposer attach | litografi EUV, stack HBM |
| 3 | Node lanjut + memori pilot | 7 nm (EUV mitra terbatas) | + stack HBM pilot, 3D TSV | EUV |
| 4 | Terafab penuh | 7–16 nm | 2.5D/3D penuh, rad-hard line satelit | EUV & bahan khusus (dual-source) |

## Urutan investasi yang disarankan

1. **Fase 1 dulu, node 28 nm.** Cukup untuk robot AMR, parkir otonom, dan
   satelit edge/LEO (rad-hard 28 nm). Yield cacat rendah, litografi 193i
   tersedia dari ≥2 sumber. Jangan mulai dari 7 nm.
2. **Pengemasan sebelum memori.** Bump/TSV + hybrid bonding (Fase 2)
   membuka interposer 2.5D sambil HBM tetap beli-jadi. Inilah langkah
   pengungkit terbesar per dolar.
3. **HBM internal terakhir.** Stacking HBM adalah yield terberat
   (0,96 per langkah pada model) dan pasarnya terkonsentrasi.
4. **Bottleneck adalah utilisasi armada tool tertinggi** (dihitung
   `plan_fab` dari jam/lot, ukuran lot 25 wafer, kapasitas wafer/bulan,
   dan jam tool per bulan pada OEE 0,85 — bukan jam terbesar semata).
   Rencanakan armada berdasarkan kolom `tool_hours_by_step` yang memuat
   `tools_needed` dan utilisasi per langkah, bukan tebakan.

## Mitigasi per titik kritis

- **EUV (kritis):** dual-source + jangan desain produk wajib-EUV sampai
  Fase 3; arsitektur chiplet justru mengurangi kebutuhan die raksasa monolitik.
- **HBM (tinggi):** safety stock + kualifikasi 2 pemasok; tetaplah di
  LPDDR5 bila lalu lintas masih dalam anggaran latensi (sapuan
  `python3 -m chipmeta sensitivity`: silang ke agregat ±800 GB/s pada
  ±22 GB/task untuk AV-L4).
- **EDA & IP (sedang-tinggi):** lisensi multi-vendor, audit SBOM,
  jalur internalisasi IP NoC/PCIe pada Fase 2.
- **Satelit:** sel surya/baterai tetap eksternal terkelola; rad-hard line
  internal mulai Fase 1 pada 28 nm SOI.

Perencanaan kuantitatif per fase:

```bash
python3 -m chipmeta terafab --demand 50000 --chiplet ai-core-s4 --phase 1
python3 -m chipmeta terafab --demand 50000 --chiplet ai-core-s16 --phase 3
python3 -m chipmeta supply --json
```
