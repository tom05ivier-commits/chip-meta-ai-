# Paket Manufaktur Mandiri Terafab — Kendaraan Otonom L4 — Persepsi & Perencanaan

Dihasilkan oleh chip-meta-ai v1.2.0 (`python3 -m chipmeta manufacturing --workload av-persepsi-l4 --phase 2`). Manifest regenerasi: `output/GENERATION_MANIFEST.md`.

Fase: **2** · Kemandirian: **0.76** · Konfigurasi: `vision-dsp-v2x2` + `lpddr5-32gbx1` + `interposer-2.5d` + Safety MCU ASIL-D

> Dokumen perencanaan produksi (BOM + lot traveler + test plan + SBOM). Bukan work instruction fab fisik dan bukan bukti silicon.

## 1. Bill of Materials (per unit modul)

| Item | Kategori | Qty | Sumber @fase ini | Internal mulai fase | Biaya~USD |
|---|---|---|---|---|---|
| Vision DSP V2 | chiplet_ai | 2 die | internal | 2 | 55 |
| LPDDR5 32GB (2 kanal) | memory | 1 stack/module | eksternal | tetap eksternal | 155 |
| Interposer Silikon 2.5D (cold plate) | package | 1 pkg | internal | 2 | 180 |
| Safety MCU Lockstep | safety_mcu | 1 die | internal | 1 | 18 |
| Substrat package (ABF/BT) | packaging | 1 pcs | internal | 2 | — |
| Bahan attach (underfill/adhesive) | material | 1 set | internal | 1 | — |
| Firmware bertanda tangan + secure boot key | ip | 1 image | internal | 0 | — |
| Heatsink / thermal interface | material | 1 pcs | internal | 2 | — |

Total biaya komponen terukur katalog: **$463/unit** (satu sumber harga: simulator.estimate_die_cost (katalog pilot-volume, lantai model wafer) untuk chiplet; katalog untuk memori/package; ekstra tanpa harga katalog = None).

## 2. Lot Traveler (urutan proses + gerbang QC)

- Demand: 10000 unit · wafer dibutuhkan ≈ **5.4** · yield keseluruhan ≈ 83.6% · bottleneck: Mask shop / reticle

| # | Langkah | Tahap | Lokasi | Yield langkah | Yield kumulatif | Gerbang QC |
|---|---|---|---|---|---|---|
| 1 | Mask shop / reticle | preparation | internal Terafab | 99.8% | 99.8% | QC-IN |
| 2 | Resist coat / develop (track) | front_end | internal Terafab | 99.8% | 99.6% | — |
| 3 | Litografi 193i (≥16 nm) | front_end | internal Terafab | 99.5% | 99.1% | — |
| 4 | Etsa | front_end | internal Terafab | 99.0% | 98.11% | — |
| 5 | Deposisi film tipis | front_end | internal Terafab | 99.2% | 97.33% | — |
| 6 | Implantasi ion | front_end | internal Terafab | 99.5% | 96.84% | — |
| 7 | CMP (planarisisasi) | front_end | internal Terafab | 99.0% | 95.87% | — |
| 8 | Metalisisasi & via | front_end | internal Terafab | 98.8% | 94.72% | — |
| 9 | Metrologi & inspeksi (CD/overlay) | front_end | internal Terafab | 99.7% | 94.44% | QC-FE |
| 10 | Uji wafer (sort) | wafer_test | internal Terafab | 99.0% | 93.49% | QC-WT |
| 11 | Dicing wafer | packaging | internal Terafab | 99.5% | 93.03% | — |
| 12 | Backgrind / penipisan wafer | packaging | internal Terafab | 99.2% | 92.28% | — |
| 13 | Bump / TSV | packaging | internal Terafab | 98.0% | 90.44% | — |
| 14 | Hybrid bonding / attach | packaging | internal Terafab | 97.0% | 87.72% | QC-PK |
| 15 | Uji akhir + burn-in | final_test | internal Terafab | 98.5% | 86.41% | QC-FT |
| 16 | Lab kualifikasi reliabilitas (sampling) | qualification | eksternal (mitra/pemasok) | 100.0% | 86.41% | QC-QUAL |

Gerbang QC detail:
- **QC-IN: inspeksi incoming mask/reticle + verifikasi identitas lot** — kriteria: mask set terverifikasi (zero pinhole kritis); lot_id/wafer_id tercatat sebelum proses; bila gagal: mask ditolak / lot ditahan; tidak ada eksposur dengan mask yang belum lolos
- **QC-FE: metrologi film/etch + review yield proses** — kriteria: yield langkah kumulatif front-end >= target; cacat kritis dalam batas densitas node; bila gagal: tahan lot, analisis cacat (bin Pareto), jangan lanjut ke wafer sort massal
- **QC-WT: wafer sort + binning (known-good-die saja yang lanjut)** — kriteria: hanya die lulus uji wafer yang di-dice; binning tercatat per wafer; bila gagal: die gagal ditandai & dibuang dari aliran; wafer yield rendah ditahan untuk review
- **QC-PK: inspeksi bump/bonding + uji interkonek package** — kriteria: kontinuitas interkonek lulus; tidak ada void kritis pada attach/interposer; bila gagal: rework bonding bila memungkinkan, selain itu scrap tercatat
- **QC-FT: uji akhir + burn-in + verifikasi secure boot & tanda tangan firmware** — kriteria: fungsi penuh lulus burn-in; hash firmware cocok dan tanda tangan valid (boot_allowed); bila gagal: unit gagal tidak dikirim; firmware tidak valid = karantina keamanan
- **QC-QUAL: kualifikasi reliabilitas sampel (HTOL/TC/HAST)** — kriteria: sampel lulus HTOL/TC/HAST sesuai kondisi JEDEC/AEC-Q100 pada lot kualifikasi; bukan filter per-lot produksi; bila gagal: kualifikasi gagal = rilis produk ditunda sampai analisis akar masalah & re-qual

## 3. Rencana Uji (test plan)

| ID | Uji | Metode | Kriteria lulus | Jenis bukti |
|---|---|---|---|---|
| TP-01 | Fungsional RTL systolic (iverilog testbench) | iverilog + vvp menjalankan tb_systolic pada rtl/ hasil generator | simulasi selesai tanpa error; gelombang psum diperiksa | simulasi (self-checking, scripts/fab_gate.sh) |
| TP-02 | Roofline latensi & throughput vs target workload | simulator chip-meta-ai pada konfigurasi terpilih (latensi estimasi 54.0 ms) | latensi <= 50 ms dan throughput >= 20.0/s | model |
| TP-03 | Daya & termal (soak test) | estimasi daya 36.5 W, Tj 76.0 °C pada ambient model | daya <= anggaran 150 W; Tj di bawah suhu maks chiplet; tanpa throttling | model |
| TP-04 | Secure boot & tanda tangan firmware (gerbang eksekutabel QC-FT) | manufacturing.final_release_gate -> security.verify_firmware: SHA-256 + HMAC signature + anti-rollback security_version | boot_allowed=True; hash mismatch, tanda tangan tidak valid, atau rollback = karantina (fail-closed) | model+proses (gerbang kode); kunci produksi wajib HSM/TPM, tanda tangan asimetris |
| TP-05 | Audit firewall IT/OT (probe ruleset + gerbang rilis) | audit_config dengan HardwareFirewall ruleset bawaan: 18/18 cek lulus, skor informatif 100.0/100 | release_allowed=True (semua critical+high lulus); internet->fab_ot ditolak pada probe ruleset | model (probe ruleset); deployment nyata wajib meneruskan firewall hidupnya |
| TP-06 | Keselamatan ASIL-D (Safety MCU lockstep terpisah) | uji lockstep dua inti + jalur fallback aman | kesalahan inti tunggal terdeteksi dan fungsi masuk safe-state | model |
| TP-08 | HTOL (High Temperature Operating Life) | uji umur operasi suhu tinggi pada sampel kualifikasi (kondisi JEDEC/AEC-Q100 otomotif; MIL-STD-883 ruang) | nol kegagalan atribut pada sampel kualifikasi; LTPD tercapai | fisik — wajib di fasilitas kualifikasi nyata (lab QC-QUAL Fase 4) |
| TP-09 | Temperature Cycling + HAST/THB | siklus suhu dan Highly Accelerated Stress Test pada sampel kualifikasi | nol kegagalan; tidak ada retak/delaminasi paket; ketahanan kelembaban lulus | fisik — wajib di fasilitas kualifikasi nyata |
| TP-10 | ESD (HBM/CDM) + latch-up (JESD78) | uji ESD dan latch-up JESD78 pada sampel kualifikasi | lulus kelas ESD target tanpa kerusakan fungsi; tidak ada latch-up pada tegangan uji | fisik — wajib di fasilitas kualifikasi nyata |

## 4. SBOM & risiko pemasok (ringkas)

Komponen terinventaris: 16. Risiko tertinggi:

- [kritis 99] Scanner EUV (<10nm) — DUAL-SOURCE wajib: kualifikasi pemasok kedua + buffer stock kritis. Tetap eksternal terkelola (tidak realistis internalisasi penuh).
- [tinggi 65] IP core PCIe/NoC — DUAL-SOURCE wajib: kualifikasi pemasok kedua + buffer stock kritis. Jalur internalisasi Fase 2.
- [tinggi 59] HBM3 stack — Kualifikasi dua pemasok + safety stock 3 bulan. Jalur internalisasi Fase 3.
- [tinggi 56] Sel surya & baterai satelit — Buffer stock 6-12 bulan + kontrak kapasitas jangka panjang. Tetap eksternal terkelola (tidak realistis internalisasi penuh).
- [tinggi 55] Scanner 193i (28nm+) — Buffer stock 6-12 bulan + kontrak kapasitas jangka panjang. Jalur internalisasi Fase 1.

## 5. Gerbang keamanan sebelum rilis

- Firmware ditandatangani; `final_release_gate` (QC-FT, memblokir rilis) harus `boot_allowed=True`.
- Firewall: internet → fab_ot selalu DENY; hanya engineering_eda → fab_ot:443 (mTLS).
- Audit konfigurasi keamanan harus 100/100 (`python3 -m chipmeta security`).

Rekomendasi fase: Investasi bump/TSV + hybrid bonding (2.5D). Bottleneck: Mask shop / reticle. HBM tetap beli, integrasikan internal.
