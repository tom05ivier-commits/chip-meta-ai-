# chip-meta-ai — Chip AI, Memori & Manufaktur Mandiri (Terafab)

Platform perangkat lunak untuk merancang, mensimulasikan, mengoptimalkan, dan
merencanakan fabrikasi terintegrasi (*Terafab*) chip AI + memori + pengemasan
lanjut — untuk **kendaraan otonom, robot, dan satelit** — agar tidak terlalu
bergantung pada pemasok eksternal.

> **Kejujuran cakupan:** ini adalah model analitik tingkat sistem + templat RTL.
> Angka yield/biaya/latensi adalah *estimasi perencanaan*, bukan hasil silicon,
> bukan tape-out, dan bukan klaim sertifikasi. Fabrikasi fisik tetap butuh
> mitra foundry/PDK yang sah, tools EDA berlisensi, dan pengujian nyata.

## Mengapa Terafab?

Kebutuhan chip AI, memori bandwidth-tinggi, dan pengemasan 2.5D/3D untuk
kendaraan otonom, robot, dan satelit mendorong fabrikasi terintegrasi:
desain chiplet → wafer fab → memori → pengemasan lanjut → uji akhir dalam
satu rantai kendali. `chip-meta-ai` memodelkan rantai itu dan menghitung,
per fase, langkah mana yang realistis diinternalisasi dan mana yang tetap
eksternal (mis. EUV <10nm — titik yang tidak bisa dipalsukan mandiri).

## Arsitektur

```
workload (AV / robot / satelit)
      │
      ▼
katalog.py ── chiplet, memori, package, workload
      │
simulator.py ── roofline (komputasi vs memori), daya, termal, yield, biaya
      │
optimizer.py ── saring layak (latensi/daya/radiasi/keselamatan) → skor
      │
terafab.py ─── yield gabungan, wafer, bottleneck, skor kemandirian per fase
manufacturing.py ─ BOM + lot traveler (QC gate) + test plan + SBOM per konfigurasi
supplychain.py ─ risiko pemasok & mitigasi (dual-source, buffer, pilot internal)
security.py ─── firewall IT/OT zona, secure boot, audit konfigurasi
rtl.py ──────── generator Verilog: systolic array, memory controller, NoC
report.py ───── laporan Markdown per domain
```

## Mulai cepat

Tanpa dependensi eksternal (Python ≥3.10, hanya stdlib):

```bash
python3 -m chipmeta catalog
python3 -m chipmeta verify                      # 28 cek, skor 100/100
python3 -m chipmeta optimize --workload av-persepsi-l4 --top 3
python3 -m chipmeta optimize --workload satelit-leo --top 3
python3 -m chipmeta optimize --workload robot-humanoid --mandiri
python3 -m chipmeta terafab --demand 10000 --chiplet ai-core-s8 --phase 2
python3 -m chipmeta roadmap
python3 -m chipmeta supply
python3 -m chipmeta security
python3 -m chipmeta simulate --workload av-persepsi-l4 --chiplet ai-core-s4 \
    --memory hbm3-16gb --package interposer-2.5d --count 2 --safety-mcu
python3 -m chipmeta sensitivity                 # bukti silang LPDDR -> agregat ~800GB/s
python3 -m chipmeta security --config examples/config-keamanan.json   # audit deployment nyata (contoh)
python3 -m chipmeta rtl --size 4 --out rtl/
python3 -m chipmeta report --workload satelit-leo --out output/report-satelit.md
python3 -m chipmeta manufacturing --workload av-persepsi-l4 --phase 2 \
    --out output/manufaktur-kendaraan-otonom.md   # BOM + lot traveler + test plan + SBOM
python3 -m unittest discover -s tests -v       # 68 tes (termasuk simulasi golden + sintesis RTL nyata)
sh scripts/fab_gate.sh                         # GERBANG LAYAK FABRIKASI satu perintah (F1..F9)
```

Regenerasi ketujuh artefak `output/` persis (hash SHA-256 + versi tool di
`output/GENERATION_MANIFEST.md`; verifikasi cepat: `sha256sum -c output/SHA256SUMS`.
`fab_gate.sh` langkah [5/5] TIDAK menimpa artefak — ia meregenerasi ke direktori
sementara dan menggagalkan gerbang bila ada drift dari artefak committed):

```bash
python3 -m chipmeta report --workload av-persepsi-l4 --out output/report-kendaraan-otonom.md
python3 -m chipmeta report --workload robot-humanoid --out output/report-robot.md
python3 -m chipmeta report --workload satelit-leo --out output/report-satelit.md
python3 -m chipmeta manufacturing --workload av-persepsi-l4 --phase 2 --out output/manufaktur-kendaraan-otonom.md
python3 -m chipmeta manufacturing --workload robot-humanoid --phase 2 --out output/manufaktur-robot.md
python3 -m chipmeta manufacturing --workload satelit-leo --phase 2 --out output/manufaktur-satelit.md
python3 -m chipmeta sensitivity --workload av-persepsi-l4 > output/sensitivitas-av.md
```

Instalasi opsional (entry point `chipmeta`): `python3 -m venv .venv && .venv/bin/pip install -e .`
atau `pip install --target <dir> .` lalu jalankan dengan
`PYTHONPATH=<dir> <dir>/bin/chipmeta ...` (mode --target membutuhkan PYTHONPATH).

Semua perintah menerima `--json` untuk otomasi.

## Hasil optimizer (konfigurasi teratas per workload, model roofline)

| Workload | Konfigurasi | Latensi | Daya | Biaya~ | Yield~ |
|---|---|---|---|---|---|
| Kendaraan otonom L4 | vision-dsp-v2 ×2 + LPDDR5-32GB + Interposer 2.5D (+Safety MCU) | 39,5 ms | 48,5 W | $463 | 85,3% |
| Parkir otonom | ai-core-s4 + LPDDR5-16GB + Fan-Out (+Safety MCU) | 32,7 ms | 19,2 W | $169 | 94,1% |
| Robot AMR | vision-dsp-v2 + LPDDR5-32GB + Fan-Out | 13,7 ms | 31,0 W | $238 | 92,9% |
| Robot humanoid | vision-dsp-v2 ×2 + LPDDR5-32GB ×2 + Interposer 2.5D | 12,5 ms | 63,8 W | $600 | 84,4% |
| Satelit LEO | radhard-ai-r1 ×2 + SRAM/LPDDR rad-tolerant + Keramik Hermetis | 28,4 ms | 30,8 W | $1325 | 89,7% |
| Satelit edge | radhard-cpu-r1 + SRAM/LPDDR rad-tolerant + Keramik Hermetis | 20,9 ms | 18,0 W | $725 | 94,3% |

Semua konfigurasi di atas lolos kelayakan TERMAL WORST-CASE (junction pada
ambient maksimum workload), redundansi wajib, dan lalu lintas memori yang
menutupi bobot model — bukan hanya latensi nominal.

Biaya adalah estimasi pilot-volume dari satu sumber harga katalog
(`simulator.estimate_die_cost`, termasuk test/screening) — lihat kolom
biaya BOM pada paket manufaktur per domain.

Temuan penting optimizer (bukti: `python3 -m chipmeta sensitivity`):
pada lalu lintas 15-18 GB/task LPDDR5-32GB masih menang; mulai +-22 GB/task
diperlukan bandwidth agregat +-800 GB/s (HBM atau LPDDR5 ganda). Itulah
gunanya Terafab berjenjang: jangan bangun HBM dulu bila LPDDR cukup —
dan jangan paksakan LPDDR tunggal bila sapuan menunjukkan silang.

## Roadmap kemandirian Terafab

| Fase | Node | Kemasan internal | Kemandirian |
|---|---|---|---|
| 0 — eksternal terkelola | 28–40 nm (mitra) | BGA/QFN | 0,02 |
| 1 — pilot line mandiri | 28 nm | BGA, fan-out, LPDDR | 0,52 |
| 2 — pengemasan lanjut | 16–28 nm | interposer 2.5D, bump/TSV | 0,76 |
| 3 — node lanjut + HBM pilot | 7 nm (EUV mitra terbatas) | 2.5D + 3D, stack HBM pilot | 0,85 |
| 4 — Terafab penuh (+lab kualifikasi) | 7–16 nm | 2.5D/3D penuh + rad-hard line | 0,89 |

Skor = gabungan langkah fab (bobot 2) + item rantai pasok (bobot 1) yang
sudah internal pada fase tersebut; naik tegas di setiap fase.

Skor tidak pernah 1,00 secara jujur: litografi EUV untuk <10 nm tetap
eksternal pada semua fase. Lihat `docs/roadmap-kemandirian.md`.

Risiko rantai pasok tertinggi hasil analisis: **scanner EUV (kritis)**,
lalu IP core dan HBM. Mitigasi per komponen: `python3 -m chipmeta supply`.

## Keamanan IT/OT (malware, firewall, agen IT)

`chipmeta/security.py` menyediakan firewall zona *default-deny* 11 zona
(internet → OT fab selalu ditolak; vendor hanya via bastion; update OT
hanya dari server update), audit berbasis probe ke ruleset nyata dengan
gerbang rilis fail-closed `release_allowed` (skor % hanya informatif),
verifikasi firmware kriptografis (hash + tanda tangan + anti-rollback,
gerbang QC-FT yang dapat dieksekusi), dan pemindaian heuristik defensif.
Audit deployment nyata: `python3 -m chipmeta security --config config.json`
(config kosong/ruleset jahat wajib DITAHAN — ada cek adversarialnya).
Detail: `docs/keamanan-firewall.md`.

## RTL

`python3 -m chipmeta rtl --size 4 --out rtl/` menghasilkan `pe.v` (dengan
`acc_clear` + rantai valid), `systolic_array.v` (bus datar Verilog-2001,
output `psum_flat`/`valid_flat`), `memory_controller.v` (SRAM-backed
fungsional), `noc_router.v` (routing XY nyata), `chiplet_top_4x4.v`
(integrasi), dan tiga testbench GOLDEN self-checking. TOPS katalog adalah
tile farm (1000 tile/chiplet) — RTL ini satu tile building-block; FP16
katalog tidak memiliki datapath RTL. Terverifikasi nyata dengan:

```bash
iverilog -o /tmp/tb.vvp rtl/pe.v rtl/systolic_array.v rtl/memory_controller.v \
    rtl/noc_router.v rtl/tb_systolic_4x4.v && vvp /tmp/tb.vvp
iverilog -o /tmp/tbm.vvp rtl/memory_controller.v rtl/tb_memory.v && vvp /tmp/tbm.vvp
iverilog -o /tmp/tbn.vvp rtl/noc_router.v rtl/tb_noc.v && vvp /tmp/tbn.vvp
yosys -q -p "read_verilog rtl/pe.v rtl/systolic_array.v rtl/memory_controller.v rtl/noc_router.v rtl/chiplet_top_4x4.v; synth -top systolic_array_4x4; check"
sh scripts/fab_gate.sh   # seluruh gerbang F1..F9 dalam satu perintah
```

## Struktur proyek

```
chipmeta/   simulator, optimizer, terafab, manufacturing, supplychain, security, rtl, cli, report, verify
tests/      64 unittest (termasuk simulasi golden iverilog + sintesis yosys nyata)
rtl/        RTL hasil generate (4×4) + 3 testbench golden
scripts/    fab_gate.sh — gerbang layak fabrikasi F1..F9
output/     laporan + paket manufaktur ketiga domain + GENERATION_MANIFEST.md (SHA-256)
docs/       arsitektur-terafab.md, roadmap-kemandirian.md, keamanan-firewall.md,
            layak-fabrikasi.md, traceability.md, signoff.md
examples/   contoh konfigurasi JSON per domain
```

## Lisensi — Metavier (Tomi Vier, Owner & CEO)

Copyright © 2026 **Tomi Vier / Metavier** — Owner & CEO, pencipta dan
pembuat chip. Karya ini dilindungi **Lisensi Proprietary Metavier**
(lihat `LICENSE`), identifier SPDX: `LicenseRef-Metavier-Proprietary`.
Seluruh hak dilindungi undang-undang; tidak ada lisensi tersirat.

- **Uji coba:** hanya dengan alokasi token uji coba **1B–10B token**
  (1 miliar–10 miliar token) dari Metavier, untuk evaluasi saja.
- **Fabrikasi / penggunaan komersial:** wajib memperoleh **surat izin
  persetujuan resmi tertulis** terlebih dahulu dari Tomi Vier /
  Metavier. Kontak lisensi & izin fabrikasi:
  **tom05ivier@gmail.com** (alamat lengkap tercantum di `LICENSE`).

Komponen pihak ketiga (bila ditambahkan nanti) wajib mempertahankan
pemberitahuan lisensinya. Perubahan lisensi ini berlaku mulai versi
1.2.0; salinan versi sebelumnya yang telah terdistribusi dengan lisensi
lama mempertahankan syarat lisensi saat salinan itu diterbitkan
(lihat `CHANGELOG.md`).
