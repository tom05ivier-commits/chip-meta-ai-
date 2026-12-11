# Checklist Sign-off Kelayakan Fabrikasi (tingkat perangkat lunak/RTL)

Gerbang perangkat lunak sudah dieksekusi; tanda tangan manusia adalah
langkah organisasi terpisah dan TIDAK diberikan oleh dokumen ini.
Status di bawah mencatat hasil mesin apa adanya pada saat penulisan —
pembarui tanggal/bukti setiap kali `scripts/fab_gate.sh` dijalankan ulang.

| ID | Item | Hasil mesin | Bukti | Evaluator | Tanggal | Persetujuan manusia |
|---|---|---|---|---|---|---|
| SO-01 | Unit test Python (F1) | PASS — 68 tes | `python3 -m unittest discover -s tests` | gerbang otomatis | lihat manifest | BELUM DITANDATANGANI |
| SO-02 | Verifikasi internal 100/100 (F2) | PASS — 28/28 cek | `python3 -m chipmeta verify` | gerbang otomatis | lihat manifest | BELUM DITANDATANGANI |
| SO-03 | Golden systolic (F3) | PASS — `TB PASS` | `rtl/tb_systolic_4x4.v` via iverilog | gerbang otomatis | lihat manifest | BELUM DITANDATANGANI |
| SO-04 | Memory controller fungsional (F4) | PASS — `TB PASS` | `rtl/tb_memory.v` | gerbang otomatis | lihat manifest | BELUM DITANDATANGANI |
| SO-05 | NoC XY routing (F5) | PASS — `TB PASS` | `rtl/tb_noc.v` | gerbang otomatis | lihat manifest | BELUM DITANDATANGANI |
| SO-06 | Sintesis yosys 4 top, 0 problems, array >1000 sel (F6) | PASS | langkah [4/5] `fab_gate.sh` | gerbang otomatis | lihat manifest | BELUM DITANDATANGANI |
| SO-07 | Gerbang rilis keamanan (F8) | PASS pada ruleset bawaan; konfigurasi kosong & ruleset jahat DITAHAN | `python3 -m chipmeta security` | gerbang otomatis | lihat manifest | BELUM DITANDATANGANI |
| SO-08 | Paket manufaktur teregenerasi (F9) | PASS — 6 berkas di `output/` | `output/GENERATION_MANIFEST.md` (SHA-256) | gerbang otomatis | lihat manifest | BELUM DITANDATANGANI |
| SO-09 | Kualifikasi fisik HTOL/TC/HAST/ESD (TP-08..10) | BELUM ADA BUKTI (butuh fasilitas nyata) | — | — | — | BELUM |

Catatan: persetujuan manusia pada SO-01..SO-08 hanya mengesahkan cakupan
perangkat lunak/RTL sebagaimana didefinisikan di `docs/layak-fabrikasi.md`,
bukan tape-out atau produksi silicon.
