# Changelog

## 1.2.0 — Lisensi proprietary Metavier

- **Lisensi diganti dari MIT menjadi Lisensi Proprietary Metavier.**
  Pemilik dan pembuat chip: Tomi Vier, Owner & CEO Metavier
  (lihat `LICENSE`; SPDX `LicenseRef-Metavier-Proprietary`).
  Uji coba mensyaratkan alokasi token uji coba 1B–10B dari Metavier;
  fabrikasi/penggunaan komersial mensyaratkan surat izin persetujuan
  resmi tertulis (kontak lisensi di `LICENSE`). Perubahan ini berlaku
  mulai 1.2.0; salinan versi ≤1.1.0 yang telah terdistribusi dengan
  lisensi MIT mempertahankan syarat MIT sebagaimana diterbitkan.
- Header SPDX seluruh sumber diperbarui, `NOTICE` dan bagian lisensi
  README diperbarui mengikuti lisensi baru.

## 1.1.0 — Perbaikan audit multi-agent & gerbang layak fabrikasi

Hasil enam audit spesialis (chip/RTL, hardware, firewall, arsitektur fab,
analyst, auditor) yang diterapkan pada rilis ini:

- **RTL layak fabrikasi**: array kini mengekspos `psum_flat`/`valid_flat`
  (sebelumnya sintesis terdisolusi ke 0 sel), `acc_clear` + rantai valid
  per-hop, testbench golden self-checking untuk systolic/memory/NoC,
  memory controller SRAM-backed fungsional, router NoC XY nyata, dan
  kerangka `chiplet_top`. Gerbang satu perintah: `scripts/fab_gate.sh`.
- **Model HW fisik**: TOPS diturunkan eksplisit dari tile farm
  (`2*rows*cols*tiles*clock`, diuji identitasnya); kelayakan termal pada
  ambient terburuk workload dengan derating package; lalu lintas wajib
  ≥ footprint model; margin radiasi chiplet ≥1,5× + package space-rated
  hermetis baru; redundansi ditegakkan; yield memperhitungkan jumlah die
  dan stack memori; skor optimizer memakai biaya harapan `/yield`,
  margin termal, dan luas.
- **Terafab**: litografi dipecah 193i (≥16 nm) vs EUV (<10 nm, tetap
  eksternal); langkah baru mask shop, resist track, metrologi, backgrind,
  singulasi memori, lab kualifikasi; lot traveler sadar konfigurasi;
  bottleneck berbasis utilisasi tool; skor kemandirian gabungan fab +
  rantai pasok naik tegas Fase 0→4 (0,02 → 0,89).
- **Keamanan**: audit kini memprobe ruleset nyata dan gagal tertutup tanpa
  ruleset hidup; prioritas seri deny-menang; protokol dinormalisasi;
  `log_only` non-terminal; zona vendor bastion/MES/update server/backup;
  `verify_firmware` (hash + tanda tangan HMAC + anti-rollback) dengan
  gerbang rilis `release_allowed` dan QC-FT/TP-04 yang dapat dieksekusi.
- **Traceability**: `docs/traceability.md`, `docs/signoff.md`,
  `docs/layak-fabrikasi.md`, `output/GENERATION_MANIFEST.md`, `--json`
  untuk semua perintah, opsi `--config` pada `security`, perintah
  `sensitivity`.

## 1.0.0 — Rilis awal

Platform chip-meta-ai: katalog chiplet/memori/package/workload,
simulator roofline, optimizer, perencana Terafab, analisis rantai pasok,
firewall zona + secure boot model, generator RTL awal, laporan per domain,
46 unit test.
