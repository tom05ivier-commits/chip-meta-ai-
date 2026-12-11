# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
import unittest

from chipmeta.rtl import generate_all, pe_module, systolic_array
from chipmeta.security import (
    DEFAULT_SECURE_CONFIG, FirewallRule, Flow, HardwareFirewall, audit_config,
    firmware_signature, release_allowed, scan_artifact, score_audit,
    sha256_hex, verify_firmware, verify_secure_boot,
)


class TestFirewall(unittest.TestCase):
    def test_internet_to_fab_denied(self):
        fw = HardwareFirewall()
        self.assertEqual(fw.evaluate(Flow("internet", "fab_ot", 443))["action"], "deny")

    def test_engineering_to_fab_443_allowed(self):
        fw = HardwareFirewall()
        self.assertEqual(fw.evaluate(Flow("engineering_eda", "fab_ot", 443))["action"], "allow")

    def test_default_deny_unknown(self):
        fw = HardwareFirewall()
        self.assertEqual(fw.evaluate(Flow("test_lab", "fab_ot", 9999))["action"], "deny")

    def test_all_evaluations_logged(self):
        fw = HardwareFirewall()
        fw.evaluate(Flow("internet", "fab_ot", 443))
        self.assertEqual(len(fw.log), 1)


class TestSecureBootAndScan(unittest.TestCase):
    def test_verify_ok(self):
        fw = b"firmware-ok"
        import hashlib
        h = hashlib.sha256(fw).hexdigest()
        self.assertTrue(verify_secure_boot(fw, h, True)["boot_allowed"])
        self.assertFalse(verify_secure_boot(fw, h, False)["boot_allowed"])
        self.assertFalse(verify_secure_boot(f"tamper".encode(), h, True)["boot_allowed"])

    def test_scan_detects_suspicious(self):
        findings = scan_artifact(b"run mimikatz then disable-windows-firewall")
        self.assertGreaterEqual(len(findings), 2)
        self.assertEqual(scan_artifact(b"clean firmware v1.0"), [])

    def test_audit_secure_config_perfect(self):
        findings = audit_config(DEFAULT_SECURE_CONFIG, firewall=HardwareFirewall())
        self.assertEqual(score_audit(findings), 100.0)
        self.assertTrue(release_allowed(findings))
        # Tanpa ruleset hidup, audit wajib gagal tertutup (FW-P0)
        no_fw = audit_config(DEFAULT_SECURE_CONFIG)
        self.assertFalse(release_allowed(no_fw))

    def test_audit_empty_config_fails(self):
        # Probe ruleset bawaan memang lulus, tetapi konfigurasi kosong gagal
        # dan gerbang rilis fail-closed menolak.
        findings = audit_config({})
        self.assertLess(score_audit(findings), 60)
        self.assertFalse(release_allowed(findings))

    def test_audit_strict_types(self):
        cfg = dict(DEFAULT_SECURE_CONFIG)
        cfg["internet_to_fab_ot_allowed"] = "true"  # string, bukan bool False
        findings = audit_config(cfg)
        fw02 = next(f for f in findings if f["code"] == "FW-02")
        self.assertFalse(fw02["ok"])
        self.assertFalse(release_allowed(findings))

    def test_release_gate_on_bad_ruleset(self):
        bad = HardwareFirewall([FirewallRule("BAD", "internet", "fab_ot", None, "any", "allow", 1)],
                               default_action="allow")
        findings = audit_config(DEFAULT_SECURE_CONFIG, firewall=bad)
        self.assertFalse(release_allowed(findings))
        self.assertLess(score_audit(findings), 100.0)


class TestFirewallHardening(unittest.TestCase):
    def test_deny_wins_priority_tie(self):
        fw = HardwareFirewall([
            FirewallRule("ALLOW", "internet", "fab_ot", 443, "tcp", "allow", 10),
            FirewallRule("DENY", "internet", "fab_ot", 443, "tcp", "deny", 10),
        ])
        self.assertEqual(fw.evaluate(Flow("internet", "fab_ot", 443))["action"], "deny")

    def test_uppercase_any_normalized(self):
        rule = FirewallRule("D", "internet", "fab_ot", None, "ANY", "deny", 10)
        self.assertEqual(rule.protocol, "any")
        fw = HardwareFirewall([rule], default_action="allow")
        self.assertEqual(fw.evaluate(Flow("internet", "fab_ot", 443))["action"], "deny")

    def test_invalid_protocol_rejected(self):
        with self.assertRaises(ValueError):
            FirewallRule("X", "internet", "fab_ot", 443, "sctp", "deny", 10)

    def test_tcp_flow_requires_port(self):
        with self.assertRaises(ValueError):
            Flow("engineering_eda", "fab_ot", None, "tcp")

    def test_log_only_is_non_terminal(self):
        fw = HardwareFirewall([
            FirewallRule("LOG", "fab_ot", "telemetry_link", 1883, "tcp", "log_only", 10),
            FirewallRule("DENY", "fab_ot", "telemetry_link", 1883, "tcp", "deny", 20),
        ])
        r = fw.evaluate(Flow("fab_ot", "telemetry_link", 1883))
        self.assertEqual(r["action"], "deny")
        self.assertEqual(r["matched_log_rules"], ["LOG"])


class TestVerifyFirmware(unittest.TestCase):
    KEY = b"test-key-not-for-production"
    FW = b"chiplet-firmware-v2"

    def test_happy_path(self):
        sig = firmware_signature(self.FW, self.KEY)
        r = verify_firmware(self.FW, sha256_hex(self.FW), sig, self.KEY,
                            security_version=3, min_security_version=2)
        self.assertTrue(r["boot_allowed"], r)

    def test_fail_closed_without_key_or_sig(self):
        self.assertFalse(verify_firmware(self.FW, sha256_hex(self.FW), None, self.KEY)["boot_allowed"])
        self.assertFalse(verify_firmware(self.FW, sha256_hex(self.FW), "ab" * 32, None)["boot_allowed"])

    def test_rollback_rejected(self):
        sig = firmware_signature(self.FW, self.KEY)
        r = verify_firmware(self.FW, sha256_hex(self.FW), sig, self.KEY,
                            security_version=1, min_security_version=2)
        self.assertFalse(r["boot_allowed"])
        self.assertTrue(any("rollback" in f for f in r["failures"]))

    def test_tamper_and_wrong_key(self):
        sig = firmware_signature(self.FW, self.KEY)
        self.assertFalse(verify_firmware(b"tampered", sha256_hex(self.FW), sig, self.KEY)["boot_allowed"])
        self.assertFalse(verify_firmware(self.FW, sha256_hex(self.FW), sig, b"wrong-key")["boot_allowed"])


class TestRTL(unittest.TestCase):
    def test_generate_all(self):
        files = generate_all(8, 8)
        self.assertIn("pe.v", files)
        self.assertIn("module systolic_array_8x8", files["systolic_array.v"])
        self.assertIn("module memory_controller", files["memory_controller.v"])
        self.assertIn("module noc_router_0", files["noc_router.v"])

    def test_pe_has_mac(self):
        self.assertIn("acc + prod", pe_module())

    def test_invalid_size(self):
        with self.assertRaises(ValueError):
            systolic_array(0, 4)


if __name__ == "__main__":
    unittest.main()
