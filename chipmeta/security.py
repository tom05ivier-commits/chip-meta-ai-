# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
"""Keamanan IT/OT Terafab: firewall hardware/software, secure boot, audit.

Zona jaringan mengikuti segmentasi pabrik: internet TIDAK pernah boleh
langsung ke OT fab. Semua keputusan default-deny, dicatat (log).
Modul ini defensif: mengevaluasi aturan & memverifikasi tanda tangan,
bukan menyerang sistem apa pun.
"""
from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass

ZONES = (
    "internet", "enterprise_it", "engineering_eda", "fab_ot", "test_lab",
    "telemetry_link", "vendor_remote", "vendor_bastion", "mes_historian",
    "ot_update_server", "backup",
)

# Pola mencurigakan untuk pemindaian defensif firmware/BOM teks (heuristik, bukan AV penuh)
SUSPICIOUS_PATTERNS: list[tuple[bytes, str, str]] = [
    (b"mimikatz", "credential dumping tool", "critical"),
    (b"powershell -enc", "obfuscated powershell", "high"),
    (b"disable-windows-firewall", "firewall tampering instruction", "critical"),
    (b"BEGIN RSA PRIVATE KEY", "embedded private key in artifact", "high"),
    (b"password123", "hardcoded weak password", "high"),
    (b"default_password", "default credential", "medium"),
    (b"curl http", "remote download in firmware script", "medium"),
    (b"wget http", "remote download in firmware script", "medium"),
]


_VALID_PROTOCOLS = {"tcp", "udp", "any"}
_VALID_ACTIONS = {"allow", "deny", "log_only"}


def _norm_proto(value: str) -> str:
    p = str(value).lower()
    if p not in _VALID_PROTOCOLS:
        raise ValueError(f"protokol tidak valid: {value!r} (pilih tcp|udp|any)")
    return p


@dataclass(frozen=True)
class FirewallRule:
    rule_id: str
    src_zone: str
    dst_zone: str
    port: int | None  # None = semua port protokol itu
    protocol: str  # tcp|udp|any (dinormalisasi huruf kecil)
    action: str  # allow|deny|log_only (log_only non-terminal: dicatat lalu evaluasi lanjut)
    priority: int  # lebih kecil = lebih dulu; seri -> deny menang atas allow
    description: str = ""

    def __post_init__(self):
        object.__setattr__(self, "protocol", _norm_proto(self.protocol))
        a = str(self.action).lower()
        if a not in _VALID_ACTIONS:
            raise ValueError(f"aksi tidak valid: {self.action!r} (pilih allow|deny|log_only)")
        object.__setattr__(self, "action", a)
        if self.port is not None and not (1 <= int(self.port) <= 65535):
            raise ValueError(f"port tidak valid: {self.port!r}")


@dataclass(frozen=True)
class Flow:
    src_zone: str
    dst_zone: str
    port: int | None = None
    protocol: str = "tcp"

    def __post_init__(self):
        object.__setattr__(self, "protocol", _norm_proto(self.protocol))
        if self.protocol in ("tcp", "udp") and self.port is None:
            raise ValueError(
                "flow tcp/udp wajib port eksplisit (port=None hanya untuk protokol tanpa port); "
                "port=None tidak boleh melewati aturan deny port-spesifik")
        if self.port is not None and not (1 <= int(self.port) <= 65535):
            raise ValueError(f"port tidak valid: {self.port!r}")


DEFAULT_RULES: list[FirewallRule] = [
    FirewallRule("R010", "internet", "fab_ot", None, "any", "deny", 10, "Internet tidak pernah langsung ke OT fab"),
    FirewallRule("R011", "internet", "engineering_eda", None, "any", "deny", 10, "Internet tidak langsung ke EDA"),
    FirewallRule("R020", "engineering_eda", "fab_ot", 443, "tcp", "allow", 20, "Deploy resep proses via mTLS"),
    FirewallRule("R021", "engineering_eda", "fab_ot", 22, "tcp", "deny", 11, "SSH langsung ke OT dilarang"),
    FirewallRule("R030", "fab_ot", "test_lab", 8443, "tcp", "allow", 30, "Hasil uji wafer ke lab"),
    FirewallRule("R040", "enterprise_it", "engineering_eda", 443, "tcp", "allow", 30, "Akses EDA via jump host IT"),
    FirewallRule("R050", "fab_ot", "telemetry_link", 1883, "tcp", "log_only", 40, "Telemetri keluar dicatat (non-terminal), review manual; selain itu default deny"),
    FirewallRule("R060", "test_lab", "internet", None, "any", "deny", 10, "Lab uji tidak boleh internet langsung"),
    # Topologi fab nyata: vendor hanya via bastion, MES terpisah, update OT hanya dari server update, backup terenkripsi
    FirewallRule("R070", "vendor_remote", "vendor_bastion", 443, "tcp", "allow", 20, "Vendor hanya ke bastion (MFA, sesi terbatas waktu)"),
    FirewallRule("R071", "vendor_bastion", "fab_ot", 443, "tcp", "allow", 25, "Bastion->OT hanya port manajemen 443, tanpa SSH langsung"),
    FirewallRule("R072", "vendor_remote", "fab_ot", None, "any", "deny", 10, "Vendor tidak pernah langsung ke OT"),
    FirewallRule("R080", "engineering_eda", "mes_historian", 443, "tcp", "allow", 30, "Recipe engineering ke MES"),
    FirewallRule("R081", "mes_historian", "fab_ot", 443, "tcp", "allow", 30, "MES->OT hanya distribusi recipe"),
    FirewallRule("R082", "fab_ot", "mes_historian", 8443, "tcp", "allow", 30, "OT->MES hanya publikasi hasil/genealogi lot"),
    FirewallRule("R083", "mes_historian", "internet", None, "any", "deny", 10, "MES tidak ke internet"),
    FirewallRule("R090", "ot_update_server", "fab_ot", 8443, "tcp", "allow", 30, "Update OT hanya dari server update (paket bertanda tangan)"),
    FirewallRule("R091", "fab_ot", "ot_update_server", 8443, "tcp", "allow", 30, "OT hanya menerima update dari server update"),
    FirewallRule("R100", "fab_ot", "backup", 9343, "tcp", "allow", 30, "Backup terenkripsi OT->backup"),
]


# Urutan pemutus seri pada prioritas sama: deny menang (fail-closed deterministik)
_ACTION_RANK = {"deny": 0, "log_only": 1, "allow": 2}


class HardwareFirewall:
    """Mesin aturan firewall zona (simulasi evaluasi ruleset).

    Semantik: prioritas terkecil dulu; pada prioritas sama deny menang atas
    allow. Aturan log_only bersifat NON-TERMINAL — dicatat lalu evaluasi
    berlanjut ke aturan allow/deny berikutnya atau keputusan default.
    """

    def __init__(self, rules: list[FirewallRule] | None = None, default_action: str = "deny"):
        if default_action not in ("allow", "deny"):
            raise ValueError(f"default_action tidak valid: {default_action!r} (pilih allow|deny)")
        self.rules = sorted(
            rules if rules is not None else DEFAULT_RULES,
            key=lambda r: (r.priority, _ACTION_RANK[r.action]),
        )
        self.default_action = default_action
        self.log: list[dict] = []

    @staticmethod
    def _matches(rule: FirewallRule, flow: Flow) -> bool:
        if rule.src_zone != flow.src_zone or rule.dst_zone != flow.dst_zone:
            return False
        if rule.protocol != "any" and rule.protocol != flow.protocol:
            return False
        if rule.port is not None and rule.port != flow.port:
            return False
        return True

    def evaluate(self, flow: Flow) -> dict:
        logged_rules: list[str] = []
        decision = None
        for rule in self.rules:
            if not self._matches(rule, flow):
                continue
            if rule.action == "log_only":
                logged_rules.append(rule.rule_id)
                continue
            decision = rule
            break
        if decision is not None:
            result = {"action": decision.action, "rule_id": decision.rule_id,
                      "description": decision.description, "logged": True,
                      "matched_log_rules": list(logged_rules)}
        else:
            result = {"action": self.default_action, "rule_id": "DEFAULT",
                      "description": "default deny" if self.default_action == "deny" else "default allow (tidak aman)",
                      "logged": True, "matched_log_rules": list(logged_rules)}
        self.log.append({"flow": {"src_zone": flow.src_zone, "dst_zone": flow.dst_zone,
                                  "port": flow.port, "protocol": flow.protocol},
                         "rule": result["rule_id"], "action": result["action"],
                         "matched_log_rules": list(logged_rules)})
        return result


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_secure_boot(firmware: bytes, expected_sha256: str, signature_valid: bool) -> dict:
    """API lama (kompatibilitas): signature_valid adalah bool dari pemanggil.

    JANGAN dipakai sebagai gerbang rilis — ia tidak memverifikasi tanda
    tangan apa pun. Gunakan verify_firmware() untuk gerbang yang nyata.
    """
    actual = sha256_hex(firmware)
    hash_ok = hmac.compare_digest(actual.lower(), expected_sha256.lower())
    failures = []
    if not hash_ok:
        failures.append("hash mismatch")
    if not signature_valid:
        failures.append("signature invalid")
    return {
        "hash_match": hash_ok,
        "signature_valid": bool(signature_valid),
        "actual_sha256": actual,
        "boot_allowed": not failures,
        "failures": failures,
        "reason": "ok" if not failures else "; ".join(failures),
        "warning": "API lama: signature_valid adalah bool pemanggil, bukan verifikasi kriptografis. Pakai verify_firmware.",
    }


def firmware_signature(firmware: bytes, key: bytes) -> str:
    """Tanda (model) firmware: HMAC-SHA256(key, sha256(firmware)) hex.

    Model simetris untuk simulasi/gerbang lokal. Produksi WAJIB memakai
    tanda tangan asimetris (ECDSA/RSA-PSS) dengan kunci privat di HSM/TPM
    dan sertifikat berantai — jangan meniru skema simetris ini ke produk
    yang terhubung jaringan.
    """
    digest = hashlib.sha256(firmware).digest()
    return hmac.new(key, digest, hashlib.sha256).hexdigest()


def verify_firmware(
    firmware: bytes,
    expected_sha256: str,
    signature_hex: str | None,
    key: bytes | None,
    security_version: int | None = None,
    min_security_version: int | None = None,
) -> dict:
    """Gerbang secure boot yang nyata: hash + tanda tangan HMAC + anti-rollback.

    boot_allowed hanya True bila SEMUA lulus:
      1. sha256(firmware) == expected_sha256 (konstan-waktu)
      2. signature_hex == HMAC-SHA256(key, sha256(firmware)) (konstan-waktu)
      3. security_version >= min_security_version bila keduanya diberikan
         (model counter anti-rollback eFuse/OTP — nilai produksi wajib
         berasal dari storage tahan ubah, bukan dari image yang diuji)
    Tanpa key/tanda tangan -> gagal tertutup (fail-closed).
    """
    failures: list[str] = []
    actual = sha256_hex(firmware)
    hash_ok = hmac.compare_digest(actual.lower(), str(expected_sha256).lower())
    if not hash_ok:
        failures.append("hash mismatch")
    sig_ok = False
    if not key:
        failures.append("tidak ada kunci verifikasi (fail-closed)")
    elif not signature_hex:
        failures.append("tidak ada tanda tangan firmware")
    else:
        expected_sig = firmware_signature(firmware, key)
        sig_ok = hmac.compare_digest(expected_sig.lower(), str(signature_hex).lower())
        if not sig_ok:
            failures.append("tanda tangan tidak valid")
    rollback_ok = True
    if security_version is not None and min_security_version is not None:
        rollback_ok = int(security_version) >= int(min_security_version)
        if not rollback_ok:
            failures.append(
                f"rollback ditolak: security_version {security_version} < minimum {min_security_version}")
    elif (security_version is None) != (min_security_version is None):
        rollback_ok = False
        failures.append("konfigurasi anti-rollback tidak lengkap (satu nilai hilang, fail-closed)")
    return {
        "hash_match": hash_ok,
        "signature_valid": sig_ok,
        "rollback_ok": rollback_ok,
        "actual_sha256": actual,
        "boot_allowed": not failures,
        "failures": failures,
        "reason": "ok" if not failures else "; ".join(failures),
    }


def scan_artifact(data: bytes) -> list[dict]:
    """Pemindaian heuristik defensif atas artefak firmware/skrip."""
    lowered = data.lower()
    findings = []
    for pattern, label, severity in SUSPICIOUS_PATTERNS:
        if pattern.lower() in lowered:
            findings.append({"pattern": pattern.decode(errors="ignore"), "label": label, "severity": severity})
    return findings


# Aliran probe wajib: (kode, src, dst, port, aksi diharapkan)
FIREWALL_PROBES: list[tuple[str, str, str, int, str]] = [
    ("FW-P1", "internet", "fab_ot", 443, "deny"),
    ("FW-P2", "internet", "engineering_eda", 443, "deny"),
    ("FW-P3", "engineering_eda", "fab_ot", 22, "deny"),
    ("FW-P4", "engineering_eda", "fab_ot", 443, "allow"),
    ("FW-P5", "test_lab", "internet", 443, "deny"),
    ("FW-P6", "vendor_remote", "fab_ot", 443, "deny"),
    ("FW-P7", "vendor_remote", "vendor_bastion", 443, "allow"),
    ("FW-P8", "enterprise_it", "fab_ot", 443, "deny"),
]


def audit_config(config: dict, firewall: HardwareFirewall | None = None) -> list[dict]:
    """Audit keamanan Terafab: cek konfigurasi KETAT + probe ruleset nyata.

    - Nilai konfigurasi wajib bertipe bool persis (`is True`/`is False`);
      string "true", nilai truthy lain, atau kunci hilang = GAGAL.
    - Bila `firewall` diberikan, aliran kritis dievaluasi langsung terhadap
      ruleset tersebut (bukan klaim boolean). Bila TIDAK diberikan, audit
      gagal tertutup pada FW-P0: skor tidak boleh lulus hanya karena
      konfigurasi kosong kebetulan cocok dengan ruleset bawaan.
    """
    findings = []

    def check(condition: bool, code: str, severity: str, msg: str):
        findings.append({"code": code, "severity": severity, "ok": bool(condition), "message": msg})

    check(config.get("firewall_default_deny") is True, "FW-01", "critical", "Firewall default-deny harus aktif")
    check(config.get("internet_to_fab_ot_allowed") is False, "FW-02", "critical", "Internet->fab_ot harus eksplisit False")
    check(config.get("secure_boot_enforced") is True, "SB-01", "critical", "Secure boot + verifikasi tanda tangan wajib")
    check(config.get("firmware_signing") is True, "SB-02", "high", "Firmware chiplet harus ditandatangani")
    check(config.get("logging_enabled") is True, "LOG-01", "high", "Logging aliran antar-zona wajib aktif")
    check(config.get("patch_mgmt_enabled") is True, "PAT-01", "medium", "Manajemen patch OT/IT wajib")
    check(config.get("eda_jump_host_required") is True, "ACC-01", "high", "Akses EDA hanya via jump host")
    check(config.get("vendor_bastion_required") is True, "ACC-02", "high", "Vendor remote hanya via bastion MFA")
    check(config.get("ot_update_via_signed_server") is True, "PAT-02", "high", "Update OT hanya dari server update bertanda tangan")
    check(config.get("sbom_available") is True, "SBOM-01", "medium", "SBOM (daftar komponen) harus tersedia")

    if firewall is None:
        check(False, "FW-P0", "critical",
              "ruleset firewall hidup tidak diberikan — probe tidak dapat dijalankan (fail-closed)")
    fw = firewall
    for code, src, dst, port, expected in (FIREWALL_PROBES if fw is not None else []):
        got = fw.evaluate(Flow(src, dst, port, "tcp"))["action"]
        check(got == expected, code, "critical" if expected == "deny" else "high",
              f"probe {src}->{dst}:{port} harus {expected}, aktual {got}")
    return findings


def release_allowed(findings: list[dict]) -> bool:
    """Gerbang rilis fail-closed: SEMUA temuan critical & high harus lulus.

    Skor persentase (score_audit) hanya informatif; keputusan rilis memakai
    fungsi ini, bukan rata-rata tertimbang.
    """
    if not findings:
        return False
    return all(f["ok"] for f in findings if f["severity"] in ("critical", "high"))


def score_audit(findings: list[dict]) -> float:
    if not findings:
        return 0.0
    weights = {"critical": 3, "high": 2, "medium": 1}
    total = sum(weights.get(f["severity"], 1) for f in findings)
    passed = sum(weights.get(f["severity"], 1) for f in findings if f["ok"])
    return round(passed / total * 100, 1) if total else 0.0


# Konfigurasi aman bawaan contoh Terafab
DEFAULT_SECURE_CONFIG = {
    "firewall_default_deny": True,
    "internet_to_fab_ot_allowed": False,
    "secure_boot_enforced": True,
    "firmware_signing": True,
    "logging_enabled": True,
    "patch_mgmt_enabled": True,
    "eda_jump_host_required": True,
    "vendor_bastion_required": True,
    "ot_update_via_signed_server": True,
    "sbom_available": True,
}
