# Ketertelusuran Persyaratan (Requirements Traceability)

Setiap kebutuhan objektif dipetakan ke modul, perintah CLI, tes, dan
artefak keluaran. Versi paket: lihat `chipmeta/__init__.py` (saat ini 1.2.0).

| ID | Kebutuhan | Modul | Perintah | Tes | Artefak |
|---|---|---|---|---|---|
| REQ-01 | Chiplet AI untuk AV/robot/satelit (termasuk rad-hard & safety) | `catalog.py`, `rtl.py` | `catalog`, `rtl` | `test_simulator`, `test_fab_readiness` | `rtl/*.v` |
| REQ-02 | Memori (SRAM/LPDDR/HBM) sesuai bandwidth & footprint | `catalog.py`, `simulator.py` | `simulate`, `sensitivity` | `test_simulator` (cek traffic≥footprint) | `docs/sensitivitas` di README |
| REQ-03 | Pengemasan (QFN/BGA/fan-out/2.5D/3D/space) + termal worst-case | `catalog.py`, `simulator.py` | `simulate --ambient` | `test_worst_case_ambient_rejects_hot_config` | laporan per domain |
| REQ-04 | Optimizer konfigurasi layak per domain dengan skor terdokumentasi (yield & margin termal ikut) | `optimizer.py` | `optimize [--mandiri]`, `sensitivity` | `test_optimizer`, cek golden di `verify.py` | `output/report-*.md` |
| REQ-05 | Fabrikasi terintegrasi Terafab & kemandirian bertahap (bukan klaim mandiri penuh) | `terafab.py` | `terafab`, `roadmap` | `test_terafab_supply` | `docs/roadmap-kemandirian.md` |
| REQ-06 | Manufaktur mandiri yang dapat dieksekusi: BOM, lot traveler per konfigurasi, test plan, SBOM | `manufacturing.py` | `manufacturing` | `test_manufacturing` | `output/manufaktur-*.md` |
| REQ-07 | Keamanan IT/OT: firewall zona default-deny + gerbang rilis, secure boot kriptografis, audit | `security.py` | `security [--config]` | `test_security_rtl` (termasuk adversarial) | `docs/keamanan-firewall.md` |
| REQ-08 | Rantai pasok tidak bergantung tunggal: risiko & mitigasi per komponen | `supplychain.py` | `supply` | `test_terafab_supply` | `output/manufaktur-*.md` §4 |
| REQ-09 | Layak fabrikasi tingkat RTL: sim golden mandiri + sintesis penuh tidak terdisolusi | `rtl.py`, `scripts/fab_gate.sh` | `sh scripts/fab_gate.sh` | `test_fab_readiness` | `docs/layak-fabrikasi.md` |
| REQ-10 | Kejujuran cakupan: estimasi model ≠ silicon/tape-out/sertifikasi | semua modul + README | — | cek adversarial `verify.py` | catatan di setiap laporan |

Manifest regenerasi (perintah persis + versi tool + SHA-256 tiap artefak):
`output/GENERATION_MANIFEST.md`.
