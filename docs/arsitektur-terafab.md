# Arsitektur Terafab (chip-meta-ai)

## Prinsip

Satu rantai kendali terintegrasi: **desain chiplet → fabrikasi wafer →
memori → pengemasan lanjut (2.5D/3D) → uji akhir**, dengan firewall IT/OT
di antara zona-zonanya. Tujuannya mengurangi ketergantungan pemasok
eksternal secara bertahap dan terukur — bukan klaim mandiri instan.

## Lapisan

1. **Chiplet AI.** Array systolic takar-termodulasi (`ai-core-s4/s8/s16`,
   `vision-dsp-v2`) untuk kendaraan otonom dan robot; varian toleran
   radiasi (`radhard-cpu-r1`, `radhard-ai-r1`) untuk satelit; `safety-mcu-
   lockstep` ASIL-D terpisah untuk fungsi keselamatan kendaraan.
2. **Memori.** SRAM on-chip (bandwidth sangat tinggi, kapasitas kecil) →
   LPDDR5 (titik manis biaya/mandiri) → HBM3/3E (bandwidth tertinggi,
   wajib interposer 2.5D/3D, dependensi eksternal tertinggi).
   Satelit wajib memori toleran radiasi (`sram-lpddr-rad`) — ditegakkan
   simulator, bukan sekadar rekomendasi.
3. **Pengemasan.** QFN < BGA < fan-out SiP < interposer 2.5D < stack 3D:
   bandwidth interkonek naik, biaya & risiko yield juga naik.
4. **Fabrikasi.** 19 langkah master (`terafab.FAB_STEPS`): mask shop,
   resist track, litografi 193i/EUV (dipilih per node), etsa, deposisi,
   implantasi, CMP, metalisisasi, metrologi, uji wafer, dicing, backgrind,
   bump/TSV, hybrid bonding, singulasi memori, stacking HBM, uji akhir+
   burn-in, lab kualifikasi. Langkah per produk dipilih sadar konfigurasi
   (produk BGA/LPDDR tidak menjalani stacking HBM). Yield proses
   gabungan langkah yang berlaku ≈84-88% tergantung konfigurasi, sebelum
   yield die per-luas (Poisson) dan yield jumlah die.
5. **Keamanan.** Zona `internet | enterprise_it | engineering_eda |
   fab_ot | test_lab | telemetry_link`, default-deny, secure boot.

## Model evaluasi (roofline)

```
waktu = max(ops/TOPS-efektif, byte/BW-efektif) × (1 + overhead 8%)
TOPS-efektif = min(TOPS puncak, BW × intensitas aritmetika)
daya ≈ statis + dinamis(×utilisasi) + memori
Tjunction = Tambient + daya × Rth(package)
yield-die = exp(−luas × densitas cacat(node))   [Poisson]
```

Model ini transparan dan dapat diaudit — konstanta katalog ada di
`chipmeta/catalog.py`; konstanta model tersebar eksplisit di modulnya
(`OVERHEAD_FRACTION` di `simulator.py`, yield/tool di `terafab.py`,
bobot skor di `optimizer.py`, risiko di `supplychain.py`) — bukan angka
sulap di output.

## Alur kerja tipikal per produk

```bash
python3 -m chipmeta optimize --workload av-persepsi-l4        # pilih konfigurasi
python3 -m chipmeta optimize --workload av-persepsi-l4 --mandiri  # utamakan mandiri
python3 -m chipmeta terafab --chiplet ai-core-s8 --phase 2    # rencana fab
python3 -m chipmeta supply                                     # risiko pemasok
python3 -m chipmeta rtl --size 8 --out rtl/                    # titik awal RTL
python3 -m chipmeta report --workload av-persepsi-l4 --out output/report.md
```

## Batasan jujur

- Bukan model transistor/silicon; tidak menggantikan PDK foundry,
  simulasi SPICE, STA, atau DRC/LVS.
- Biaya wafer & yield adalah orde-besaran perencanaan.
- Node 7 nm dan HBM internal adalah *target fase lanjut*, bukan kemampuan
  yang sudah ada hari ini.
