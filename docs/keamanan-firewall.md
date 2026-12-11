# Keamanan IT/OT Terafab: firewall, secure boot, agen IT

Konteks: pabrik chip (fab OT) adalah target bernilai tinggi — resep proses,
desain chiplet, dan firmware adalah aset yang harus dilindungi dari internet
dan dari pergerakan lateral antar-zona.

## Zona jaringan

`internet` · `enterprise_it` · `engineering_eda` · `fab_ot` · `test_lab` ·
`telemetry_link` · `vendor_remote` · `vendor_bastion` · `mes_historian` ·
`ot_update_server` · `backup` — dievaluasi oleh `HardwareFirewall` di
`chipmeta/security.py` (semua keputusan tercatat di log).

## Aturan kunci (default-deny)

| Arah | Port | Keputusan |
|---|---|---|
| internet → fab_ot / engineering_eda | semua | **DENY** |
| engineering_eda → fab_ot | 443/tcp | ALLOW (deploy resep via mTLS) |
| engineering_eda → fab_ot | 22/tcp (SSH) | DENY |
| fab_ot → test_lab | 8443/tcp | ALLOW (hasil uji wafer) |
| test_lab → internet | semua | DENY |
| fab_ot → telemetry_link | 1883/tcp | LOG_ONLY non-terminal (dicatat, evaluasi lanjut; default DENY bila tak ada allow) |
| vendor_remote → fab_ot | semua | DENY; hanya vendor_remote → vendor_bastion:443 ALLOW, bastion → fab_ot:443 ALLOW |
| engineering_eda ↔ mes_historian; mes_historian → fab_ot | 443/tcp | ALLOW (recipe); fab_ot → mes_historian:8443 ALLOW (hasil/genealogi) |
| ot_update_server ↔ fab_ot | 8443/tcp | ALLOW (hanya paket update bertanda tangan yang lewat jalur ini) |
| fab_ot → backup | 9343/tcp | ALLOW (backup terenkripsi) |
| aliran tak dikenal | — | DENY (default) |

Semantik mesin aturan: prioritas terkecil dulu, seri -> **deny menang**;
protokol dinormalisasi huruf kecil (`ANY` sah); flow tcp/udp wajib port
eksplisit (port kosong tidak boleh melewati deny port-spesifik).

```bash
python3 -m chipmeta security
```

## Secure boot & integritas firmware

`verify_firmware(firmware, expected_sha256, signature_hex, key,
security_version, min_security_version)` (dipakai gerbang QC-FT
`manufacturing.final_release_gate`) hanya mengizinkan boot bila hash
SHA-256 cocok **dan** tanda tangan HMAC-SHA256 valid **dan** versi
keamanan tidak rollback — gagal tertutup bila kunci/tanda tangan absen.
Model ini simetris untuk simulasi; produksi wajib tanda tangan asimetris
(ECDSA/RSA-PSS) dengan kunci privat di HSM/TPM. `verify_secure_boot`
lama (bool dari pemanggil) dinyatakan usang dan bukan gerbang.
`scan_artifact` melakukan
pemindaian heuristik defensif atas artefak (pola kredensial tertanam,
instruksi mematikan firewall, tool dumping kredensial) — ini pelengkap
audit, bukan pengganti antivirus/EDR produksi.

## Audit konfigurasi

`audit_config(config, firewall)` memeriksa konfigurasi KETAT (bool
persis `True`/`False`; string "true" atau kunci hilang = gagal) DAN
memprobe aliran kritis terhadap ruleset firewall yang diberikan
(`FIREWALL_PROBES`). Tanpa ruleset hidup, audit gagal tertutup (FW-P0).
`score_audit` hanya informatif berbobot; keputusan rilis adalah
`release_allowed` (semua temuan critical+high lulus, fail-closed) —
skor 100 tanpa gerbang itu bukan bukti apa pun. CLI deployment nyata:

```bash
python3 -m chipmeta security --config examples/config-keamanan.json   # exit 1 bila gerbang rilis menolak
```

## Agen IT

Peran agen IT di Terafab bersifat operasional-defensif: memantau log
firewall antar-zona, memverifikasi rantai boot chiplet sebelum uji akhir,
memelihara SBOM pemasok, dan menaikkan temuan audit — bukan mengakses
sistem di luar kewenangannya. Semua aksi agen tetap tercatat (audit trail).
