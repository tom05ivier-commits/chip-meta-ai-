# Manifest Regenerasi Artefak — chip-meta-ai

Versi paket: 1.2.0 · Lisensi: Metavier Proprietary (LICENSE) · Python: Python 3.12.3 · iverilog: Icarus Verilog version 12.0 (stable) () · yosys: Yosys 0.33 (git sha1 2584903a060)

Setiap baris dapat direproduksi persis dengan perintah pada kolomnya
(juga dijalankan `scripts/fab_gate.sh` langkah [5/5] untuk enam artefak pertama).
Verifikasi hash: `sha256sum -c` atas kolom SHA-256 di bawah.

| Artefak | Perintah regenerasi | SHA-256 |
|---|---|---|
| `output/report-kendaraan-otonom.md` | `python3 -m chipmeta report --workload av-persepsi-l4 --out output/report-kendaraan-otonom.md` | `0f0d134f0f8b43ba70015674605aca52c25d02a7968cb4726616727680de30b9` |
| `output/report-robot.md` | `python3 -m chipmeta report --workload robot-humanoid --out output/report-robot.md` | `8814f6ecd060130e094038d09d1c0b3dc52dfc319505770afc8f819bf5bfad8d` |
| `output/report-satelit.md` | `python3 -m chipmeta report --workload satelit-leo --out output/report-satelit.md` | `81520a0639d22d9015368d557fc4aafb4494b52c2ae2d006580a73916be1dc99` |
| `output/manufaktur-kendaraan-otonom.md` | `python3 -m chipmeta manufacturing --workload av-persepsi-l4 --phase 2 --out output/manufaktur-kendaraan-otonom.md` | `1cb67b7d98c8dd789a01706ffa88d2aefa25d8880eaa1be0c191f947d7bfa765` |
| `output/manufaktur-robot.md` | `python3 -m chipmeta manufacturing --workload robot-humanoid --phase 2 --out output/manufaktur-robot.md` | `355d1508b61c42ea629f17b6ac3262385dedb9d3b8e4344071eb4ede6eccc5ea` |
| `output/manufaktur-satelit.md` | `python3 -m chipmeta manufacturing --workload satelit-leo --phase 2 --out output/manufaktur-satelit.md` | `d8374caf456d225287c43757e40185fbfe6aecf0d1a9c5406faa68bbf97a1671` |
| `output/sensitivitas-av.md` | `python3 -m chipmeta sensitivity --workload av-persepsi-l4 > output/sensitivitas-av.md` | `c69dac738e29747fdc4c564680135ea05eb299537994853885bb3252b38243bf` |

Catatan: sensitivitas-av.md adalah keluaran mentah perintahnya (bukan Markdown terformat).
