# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
"""Verifikasi mandiri chip-meta-ai: katalog konsisten, optimizer feasible
untuk semua domain, Terafab waras, RTL terwujud, firewall default-deny."""
from __future__ import annotations

from .catalog import CHIPLETS, MEMORIES, PACKAGES, WORKLOADS
from .manufacturing import build_bom, lot_traveler, sbom
from .optimizer import optimize
from .rtl import generate_all
from .security import DEFAULT_RULES, DEFAULT_SECURE_CONFIG, FirewallRule, HardwareFirewall, Flow, audit_config, release_allowed, score_audit
from .simulator import derived_peak_tops, package_compatible
from .terafab import plan_fab, roadmap


def run_checks() -> tuple[float, list[dict]]:
    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str = ""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    check("katalog chiplet tidak kosong", len(CHIPLETS) >= 5, f"{len(CHIPLETS)} chiplet")
    check("katalog memori tidak kosong", len(MEMORIES) >= 4, f"{len(MEMORIES)} memori")
    check("katalog package tidak kosong", len(PACKAGES) >= 4, f"{len(PACKAGES)} package")
    bad_pkg = [(m, p) for m in MEMORIES.values() if m.requires_package for p in m.requires_package if p not in PACKAGES]
    check("package wajib memori ada di katalog", not bad_pkg, str(bad_pkg))

    for wid in WORKLOADS:
        ranked = optimize(wid, top_n=1)
        check(f"optimizer menemukan konfigurasi layak: {wid}", len(ranked) >= 1,
              f"skor {ranked[0].score}" if ranked else "tidak ada")

    # Jembatan katalog<->RTL: TOPS systolic wajib sama dengan turunan eksplisit
    # 2*rows*cols*tiles*clock (menangkap slip satuan orde-1000x).
    bad_tops = [c.id for c in CHIPLETS.values()
                if c.tops_basis == "systolic tile farm"
                and abs(derived_peak_tops(c) - c.peak_int8_tops) > 0.01]
    check("Katalog: TOPS systolic = turunan tile farm", not bad_tops, str(bad_tops))

    # Nilai emas AV-L4 (golden): konfigurasi teratas harus persis ini;
    # perubahan model apa pun wajib memperbarui cek ini secara sadar.
    av_top = optimize("av-persepsi-l4", top_n=1)
    if av_top:
        ar = av_top[0].result
        check("Golden AV-L4: vision-dsp-v2x2 + LPDDR5-32GB + interposer, 39.5ms",
              ar.chiplet_id == "vision-dsp-v2" and ar.chiplet_count == 2
              and ar.memory_id == "lpddr5-32gb" and ar.package_id == "interposer-2.5d"
              and abs(ar.latency_ms - 39.5) < 0.3 and ar.estimated_cost_usd == 463.0,
              f"{ar.chiplet_id}x{ar.chiplet_count} {ar.latency_ms:.1f}ms ${ar.estimated_cost_usd:.0f}")

    plan = plan_fab(10000, 64.0, 16, phase=2)
    check("Terafab: yield gabungan masuk akal", 0.05 < plan["overall_yield_pct"] / 100 < 0.99,
          f"{plan['overall_yield_pct']}%")
    check("Terafab: wafer_needed positif", plan["wafers_needed"] > 0, f"{plan['wafers_needed']}")
    rm = roadmap()
    check("Terafab: kemandirian naik TEGAS per fase", all(rm[i]["independence_score"] < rm[i+1]["independence_score"] for i in range(len(rm)-1)),
          ", ".join(f"{r['independence_score']:.2f}" for r in rm))

    files = generate_all(4, 4)
    check("RTL: pe.v terwujud", "module pe" in files["pe.v"])
    check("RTL: systolic_array terwujud", "systolic_array_4x4" in files["systolic_array.v"])
    check("RTL: memory_controller terwujud", "module memory_controller" in files["memory_controller.v"])

    fw = HardwareFirewall(DEFAULT_RULES)
    check("FW: internet->fab_ot ditolak", fw.evaluate(Flow("internet", "fab_ot", 443, "tcp"))["action"] == "deny")
    check("FW: engineering->fab_ot:443 diizinkan", fw.evaluate(Flow("engineering_eda", "fab_ot", 443, "tcp"))["action"] == "allow")
    check("FW: default deny aliran tak dikenal", fw.evaluate(Flow("test_lab", "fab_ot", 9999, "tcp"))["action"] == "deny")

    audit = audit_config(DEFAULT_SECURE_CONFIG, firewall=HardwareFirewall())
    check("Security audit konfigurasi aman lulus", score_audit(audit) == 100.0 and release_allowed(audit), f"skor {score_audit(audit)}")
    # Adversarial: konfigurasi kosong dan ruleset berbahaya wajib DITAHAN gerbang rilis
    empty_audit = audit_config({}, firewall=HardwareFirewall())
    check("Security adversarial: config kosong ditahan gerbang rilis",
          not release_allowed(empty_audit), f"skor {score_audit(empty_audit)}")
    bad_fw = HardwareFirewall([FirewallRule("BAD", "internet", "fab_ot", None, "any", "allow", 1)],
                              default_action="allow")
    check("Security adversarial: ruleset internet->fab_ot ALLOW ditahan",
          not release_allowed(audit_config(DEFAULT_SECURE_CONFIG, firewall=bad_fw)))

    bom = build_bom("satelit-leo", phase=2)
    check("Manufaktur: BOM satelit feasible & berbiaya terukur",
          bom["config"]["feasible"] and bom["known_cost_per_unit_usd"] > 0,
          f"${bom['known_cost_per_unit_usd']:.0f}/unit, {len(bom['items'])} item")
    trav = lot_traveler("ai-core-s8", phase=2, demand_units=10000)
    litho193i = next(s for s in trav["steps"] if s["step_id"] == "litho_193i")
    trav7 = lot_traveler("ai-core-s16", phase=2, demand_units=10000)
    litho_euv = next(s for s in trav7["steps"] if s["step_id"] == "litho_euv")
    gates = [s for s in trav["steps"] if s["qc_gate"]]
    check("Manufaktur: traveler 193i internal @Fase2 (16nm), EUV eksternal @Fase2 (7nm), QC lengkap",
          trav["steps"][0]["step_id"] == "mask_shop"
          and litho193i["location"].startswith("internal")
          and litho_euv["location"].startswith("eksternal") and len(gates) >= 5,
          f"{len(trav['steps'])} langkah, {len(gates)} gerbang QC")
    # Traveler sadar konfigurasi: produk BGA+LPDDR tidak menjalani stacking HBM
    trav_bga = lot_traveler("radhard-cpu-r1", phase=2, package_id="keramik-hermetis-space",
                            memory_id="sram-lpddr-rad")
    ids_bga = [s["step_id"] for s in trav_bga["steps"]]
    check("Manufaktur: traveler BGA/LPDDR melewati bump/hybrid/HBM stacking",
          "hbm_stack" not in ids_bga and "bump" not in ids_bga and "memory_singulation" not in ids_bga,
          f"{len(ids_bga)} langkah berlaku")
    check("Manufaktur: SBOM memuat semua komponen pemasok", sbom()["count"] >= 10, f"{sbom()['count']} komponen")

    total = len(checks)
    passed = sum(1 for c in checks if c["ok"])
    score = round(passed / total * 100, 1) if total else 0.0
    return score, checks
