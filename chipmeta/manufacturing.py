# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
"""Artefak manufaktur mandiri: BOM, lot traveler, rencana uji, SBOM.

Ini adalah paket dokumen produksi tingkat perencanaan Terafab: daftar
komponen per unit (BOM), urutan langkah lot dengan gerbang QC dan status
internal/eksternal per fase (lot traveler), kriteria uji yang terikat
target workload, dan inventaris komponen pemasok (SBOM). Dokumen ini
bukan work instruction fab fisik — ia adalah spesifikasi yang dapat
diaudit dan menjadi dasar work instruction di fasilitas nyata.
"""
from __future__ import annotations

from . import __version__
from .catalog import CHIPLETS, MEMORIES, PACKAGES, WORKLOADS
from .optimizer import optimize
from .security import (
    DEFAULT_SECURE_CONFIG, HardwareFirewall, audit_config, firmware_signature,
    release_allowed, score_audit, sha256_hex, verify_firmware,
)
from .simulator import estimate_die_cost, simulate
from .supplychain import SUPPLIERS, assess, risk_score
from .terafab import FAB_STEPS, independence_score, plan_fab, steps_for_config

# Gerbang QC setelah tahap tertentu pada lot traveler
QC_GATES: dict[str, dict] = {
    "preparation": {
        "gate": "QC-IN: inspeksi incoming mask/reticle + verifikasi identitas lot",
        "criteria": "mask set terverifikasi (zero pinhole kritis); lot_id/wafer_id tercatat sebelum proses",
        "action_fail": "mask ditolak / lot ditahan; tidak ada eksposur dengan mask yang belum lolos",
    },
    "front_end": {
        "gate": "QC-FE: metrologi film/etch + review yield proses",
        "criteria": "yield langkah kumulatif front-end >= target; cacat kritis dalam batas densitas node",
        "action_fail": "tahan lot, analisis cacat (bin Pareto), jangan lanjut ke wafer sort massal",
    },
    "wafer_test": {
        "gate": "QC-WT: wafer sort + binning (known-good-die saja yang lanjut)",
        "criteria": "hanya die lulus uji wafer yang di-dice; binning tercatat per wafer",
        "action_fail": "die gagal ditandai & dibuang dari aliran; wafer yield rendah ditahan untuk review",
    },
    "packaging": {
        "gate": "QC-PK: inspeksi bump/bonding + uji interkonek package",
        "criteria": "kontinuitas interkonek lulus; tidak ada void kritis pada attach/interposer",
        "action_fail": "rework bonding bila memungkinkan, selain itu scrap tercatat",
    },
    "final_test": {
        "gate": "QC-FT: uji akhir + burn-in + verifikasi secure boot & tanda tangan firmware",
        "criteria": "fungsi penuh lulus burn-in; hash firmware cocok dan tanda tangan valid (boot_allowed)",
        "action_fail": "unit gagal tidak dikirim; firmware tidak valid = karantina keamanan",
        "executable_check": "manufacturing.final_release_gate(firmware, expected_sha256, signature_hex, key, security_version, min_security_version)",
        "blocks_release": True,
    },
    "qualification": {
        "gate": "QC-QUAL: kualifikasi reliabilitas sampel (HTOL/TC/HAST)",
        "criteria": "sampel lulus HTOL/TC/HAST sesuai kondisi JEDEC/AEC-Q100 pada lot kualifikasi; bukan filter per-lot produksi",
        "action_fail": "kualifikasi gagal = rilis produk ditunda sampai analisis akar masalah & re-qual",
    },
}

# Komponen SBOM non-chiplet yang selalu menyertai satu modul Terafab
BOM_EXTRAS = [
    {"item": "Substrat package (ABF/BT)", "category": "packaging", "qty_per_unit": 1, "unit": "pcs",
     "source_default": "eksternal", "phase_internal": 2},
    {"item": "Bahan attach (underfill/adhesive)", "category": "material", "qty_per_unit": 1, "unit": "set",
     "source_default": "eksternal", "phase_internal": 1},
    {"item": "Firmware bertanda tangan + secure boot key", "category": "ip", "qty_per_unit": 1, "unit": "image",
     "source_default": "internal", "phase_internal": 0},
    {"item": "Heatsink / thermal interface", "category": "material", "qty_per_unit": 1, "unit": "pcs",
     "source_default": "eksternal", "phase_internal": 2},
]


def _source_at_phase(source_default: str, phase_internal: int, phase: int) -> str:
    if source_default == "internal":
        return "internal"
    return "internal" if phase >= phase_internal else "eksternal"


def resolve_config(workload_id: str, chiplet_id=None, memory_id=None, package_id=None):
    """(SimResult, safety_mcu) — dari argumen eksplisit lengkap atau optimizer top-1."""
    wl = WORKLOADS[workload_id]
    safety_mcu = wl.safety_required == "ASIL-D"
    provided = [chiplet_id, memory_id, package_id]
    if any(provided) and not all(provided):
        raise ValueError("chiplet, memory, dan package harus diberikan sekaligus (atau tidak sama sekali untuk memilih via optimizer)")
    if chiplet_id and memory_id and package_id:
        return simulate(workload_id, chiplet_id, memory_id, package_id, safety_mcu=safety_mcu), safety_mcu
    ranked = optimize(workload_id, top_n=1)
    if not ranked:
        raise ValueError(f"tidak ada konfigurasi layak untuk workload {workload_id}")
    return ranked[0].result, safety_mcu


def build_bom(workload_id: str, phase: int = 2, chiplet_id=None, memory_id=None, package_id=None) -> dict:
    result, safety_mcu = resolve_config(workload_id, chiplet_id, memory_id, package_id)
    chip = CHIPLETS[result.chiplet_id]
    mem = MEMORIES[result.memory_id]
    pkg = PACKAGES[result.package_id]
    items = [
        {
            "item": chip.name, "id": chip.id, "category": "chiplet_ai",
            "qty_per_unit": result.chiplet_count, "unit": "die",
            "unit_cost_usd": round(estimate_die_cost(chip.id), 2),
            "source": ("eksternal-wafer/internal-assembly" if chip.node_nm < 16 and phase >= 3
                       else _source_at_phase("eksternal", min_phase_for_node(chip.node_nm), phase)),
            "phase_internal": min_phase_for_node(chip.node_nm),
            "node_nm": chip.node_nm,
        },
        {
            "item": mem.name, "id": mem.id, "category": "memory",
            "qty_per_unit": result.memory_count, "unit": "stack/module",
            "unit_cost_usd": mem.cost_usd_est,
            "source": _source_at_phase("eksternal", 3 if mem.kind == "hbm" else 99, phase)
            if mem.kind != "sram_onchip" else "internal",
            "phase_internal": 3 if mem.kind == "hbm" else None,
            "capacity_gb": mem.capacity_gb * result.memory_count,
        },
        {
            "item": pkg.name, "id": pkg.id, "category": "package",
            "qty_per_unit": 1, "unit": "pkg",
            "unit_cost_usd": pkg.cost_usd_est,
            "source": _source_at_phase("eksternal", 2 if pkg.kind in ("interposer_2_5d", "stack_3d") else 1, phase),
            "phase_internal": 2 if pkg.kind in ("interposer_2_5d", "stack_3d") else 1,
        },
    ]
    if safety_mcu:
        items.append({
            "item": CHIPLETS["safety-mcu-lockstep"].name, "id": "safety-mcu-lockstep",
            "category": "safety_mcu", "qty_per_unit": 1, "unit": "die",
            "unit_cost_usd": round(estimate_die_cost("safety-mcu-lockstep"), 2),
            "source": _source_at_phase("eksternal", 1, phase), "phase_internal": 1,
            "node_nm": 40,
        })
    for extra in BOM_EXTRAS:
        items.append({
            **extra,
            "source": _source_at_phase(extra["source_default"], extra["phase_internal"], phase),
            "unit_cost_usd": None,
        })
    total_known = sum(i["qty_per_unit"] * i["unit_cost_usd"] for i in items if i.get("unit_cost_usd"))
    return {
        "workload": workload_id,
        "phase": phase,
        "config": {
            "chiplet": result.chiplet_id, "chiplet_count": result.chiplet_count,
            "memory": result.memory_id, "memory_count": result.memory_count,
            "package": result.package_id, "safety_mcu": safety_mcu,
            "feasible": result.feasible,
        },
        "items": items,
        "known_cost_per_unit_usd": round(total_known, 2),
        "cost_basis": "satu sumber harga: simulator.estimate_die_cost (katalog pilot-volume, lantai model wafer) untuk chiplet; katalog untuk memori/package; ekstra tanpa harga katalog = None",
        "result": result.to_dict(),
    }


def min_phase_for_node(node_nm: int) -> int:
    """Fase minimum Terafab agar node tersebut realistis internal (litografi 193i untuk >=16nm)."""
    return 1 if node_nm >= 28 else (2 if node_nm >= 16 else 3)


def lot_traveler(chiplet_id: str, phase: int = 2, demand_units: int = 10000,
                 package_id: str | None = None, memory_id: str | None = None) -> dict:
    """Lot traveler sadar konfigurasi: langkah yang tidak dipakai produk
    (mis. stacking HBM untuk produk LPDDR/BGA) tidak ikut, sehingga yield
    kumulatif dan gerbang QC mencerminkan proses nyata produk tersebut."""
    chip = CHIPLETS[chiplet_id]
    pkg_kind = PACKAGES[package_id].kind if package_id else None
    mem_kind = MEMORIES[memory_id].kind if memory_id else None
    selected = steps_for_config(chip.node_nm, pkg_kind, mem_kind)
    plan = plan_fab(demand_units, chip.area_mm2, chip.node_nm, phase=phase, steps=selected)
    cumulative = 1.0
    steps = []
    for idx, s in enumerate(selected):
        cumulative *= s.yield_per_step
        internal = s.internal_from_phase <= phase
        is_stage_end = idx == len(selected) - 1 or selected[idx + 1].stage != s.stage
        steps.append({
            "seq": len(steps) + 1,
            "step_id": s.id,
            "name": s.name,
            "stage": s.stage,
            "tool": s.tool,
            "location": "internal Terafab" if internal else "eksternal (mitra/pemasok)",
            "yield_per_step_pct": round(s.yield_per_step * 100, 2),
            "cumulative_yield_pct": round(cumulative * 100, 2),
            "hours_per_wafer_lot": s.hours_per_wafer_lot,
            "note": s.note,
            "qc_gate": QC_GATES.get(s.stage) if is_stage_end else None,
        })
    return {
        "chiplet": chiplet_id,
        "chiplet_name": chip.name,
        "node_nm": chip.node_nm,
        "package": package_id,
        "memory": memory_id,
        "phase": phase,
        "phase_independence_score": independence_score(phase),
        "demand_units": demand_units,
        "plan": plan,
        "steps": steps,
        "qc_gates": QC_GATES,
    }


def final_release_gate(firmware: bytes, expected_sha256: str, signature_hex, key,
                       security_version=None, min_security_version=None) -> dict:
    """Gerbang QC-FT yang dapat dieksekusi: unit hanya lolos bila firmware
    terverifikasi kriptografis (hash + tanda tangan + anti-rollback).
    Mengembalikan dict verify_firmware apa adanya (boot_allowed adalah
    penentu rilis; False = karantina, fail-closed)."""
    return verify_firmware(firmware, expected_sha256, signature_hex, key,
                           security_version=security_version,
                           min_security_version=min_security_version)


def _tp04_selftest_ok() -> bool:
    """Bukti gerbang TP-04 hidup: firmware contoh bertanda tangan lolos,
    versi lama (rollback) dan tamper ditolak."""
    fw = b"chip-meta-ai-gate-selftest-firmware"
    key = b"gate-selftest-key-not-for-production"
    sig = firmware_signature(fw, key)
    good = final_release_gate(fw, sha256_hex(fw), sig, key, 2, 2)["boot_allowed"]
    rollback = final_release_gate(fw, sha256_hex(fw), sig, key, 1, 2)["boot_allowed"]
    tamper = final_release_gate(b"tampered", sha256_hex(fw), sig, key, 2, 2)["boot_allowed"]
    return bool(good and not rollback and not tamper)


def test_plan(workload_id: str, chiplet_id=None, memory_id=None, package_id=None) -> dict:
    wl = WORKLOADS[workload_id]
    result, safety_mcu = resolve_config(workload_id, chiplet_id, memory_id, package_id)
    audit = audit_config(DEFAULT_SECURE_CONFIG, firewall=HardwareFirewall())
    tests = [
        {
            "id": "TP-01", "name": "Fungsional RTL systolic (iverilog testbench)",
            "method": "iverilog + vvp menjalankan tb_systolic pada rtl/ hasil generator",
            "pass_criteria": "simulasi selesai tanpa error; gelombang psum diperiksa",
            "evidence": "output simulasi testbench",
            "evidence_type": "simulasi (self-checking, scripts/fab_gate.sh)",
        },
        {
            "id": "TP-02", "name": "Roofline latensi & throughput vs target workload",
            "method": f"simulator chip-meta-ai pada konfigurasi terpilih (latensi estimasi {result.latency_ms:.1f} ms)",
            "pass_criteria": f"latensi <= {wl.latency_target_ms:.0f} ms dan throughput >= {wl.throughput_target_per_s}/s",
            "ok_model": result.latency_ms <= wl.latency_target_ms and result.throughput_per_s >= wl.throughput_target_per_s,
            "evidence_type": "model",
        },
        {
            "id": "TP-03", "name": "Daya & termal (soak test)",
            "method": f"estimasi daya {result.power_w:.1f} W, Tj {result.junction_c:.1f} °C pada ambient model",
            "pass_criteria": f"daya <= anggaran {wl.power_budget_w:.0f} W; Tj di bawah suhu maks chiplet; tanpa throttling",
            "ok_model": result.power_w <= wl.power_budget_w and not result.throttled,
            "evidence_type": "model",
        },
        {
            "id": "TP-04", "name": "Secure boot & tanda tangan firmware (gerbang eksekutabel QC-FT)",
            "method": "manufacturing.final_release_gate -> security.verify_firmware: SHA-256 + HMAC signature + anti-rollback security_version",
            "pass_criteria": "boot_allowed=True; hash mismatch, tanda tangan tidak valid, atau rollback = karantina (fail-closed)",
            "ok_model": _tp04_selftest_ok(),
            "evidence_type": "model+proses (gerbang kode); kunci produksi wajib HSM/TPM, tanda tangan asimetris",
        },
        {
            "id": "TP-05", "name": "Audit firewall IT/OT (probe ruleset + gerbang rilis)",
            "method": f"audit_config dengan HardwareFirewall ruleset bawaan: {sum(1 for f in audit if f['ok'])}/{len(audit)} cek lulus, skor informatif {score_audit(audit)}/100",
            "pass_criteria": "release_allowed=True (semua critical+high lulus); internet->fab_ot ditolak pada probe ruleset",
            "ok_model": release_allowed(audit),
            "evidence_type": "model (probe ruleset); deployment nyata wajib meneruskan firewall hidupnya",
        },
    ]
    if wl.safety_required == "ASIL-D":
        tests.append({
            "id": "TP-06", "name": "Keselamatan ASIL-D (Safety MCU lockstep terpisah)",
            "method": "uji lockstep dua inti + jalur fallback aman",
            "pass_criteria": "kesalahan inti tunggal terdeteksi dan fungsi masuk safe-state",
            "ok_model": bool(safety_mcu),
        })
    if wl.radiation_krad_required > 0:
        tests.append({
            "id": "TP-07", "name": "Skrining toleransi radiasi",
            "method": f"chiplet & memori wajib toleran radiasi >= {wl.radiation_krad_required:.0f} krad (uji radiasi fisik di fasilitas berlisensi)",
            "pass_criteria": "tidak ada pelanggaran radiasi pada model; uji fisik sebelum misi satelit",
            "ok_model": result.feasible,
        })
    if wl.domain in ("kendaraan_otonom", "satelit"):
        tests.append({
            "id": "TP-08", "name": "HTOL (High Temperature Operating Life)",
            "method": "uji umur operasi suhu tinggi pada sampel kualifikasi (kondisi JEDEC/AEC-Q100 otomotif; MIL-STD-883 ruang)",
            "pass_criteria": "nol kegagalan atribut pada sampel kualifikasi; LTPD tercapai",
            "ok_model": None,
            "evidence_type": "fisik — wajib di fasilitas kualifikasi nyata (lab QC-QUAL Fase 4)",
        })
        tests.append({
            "id": "TP-09", "name": "Temperature Cycling + HAST/THB",
            "method": "siklus suhu dan Highly Accelerated Stress Test pada sampel kualifikasi",
            "pass_criteria": "nol kegagalan; tidak ada retak/delaminasi paket; ketahanan kelembaban lulus",
            "ok_model": None,
            "evidence_type": "fisik — wajib di fasilitas kualifikasi nyata",
        })
        tests.append({
            "id": "TP-10", "name": "ESD (HBM/CDM) + latch-up (JESD78)",
            "method": "uji ESD dan latch-up JESD78 pada sampel kualifikasi",
            "pass_criteria": "lulus kelas ESD target tanpa kerusakan fungsi; tidak ada latch-up pada tegangan uji",
            "ok_model": None,
            "evidence_type": "fisik — wajib di fasilitas kualifikasi nyata",
        })
    return {
        "workload": workload_id,
        "domain": wl.domain,
        "config": result.to_dict(),
        "tests": tests,
        "note": "TP-02/TP-03 bukti model; TP-04/TP-05 gerbang kode; TP-06..TP-10 memerlukan bukti fisik/proses di fasilitas nyata (ok_model None = belum ada bukti, bukan lulus).",
    }


def sbom() -> dict:
    rows = assess()
    by_component = {s.component: s for s in SUPPLIERS}
    items = []
    for r in rows:
        s = by_component[r["component"]]
        items.append({
            "component": s.component, "category": s.category, "source": s.source,
            "suppliers_count": s.suppliers_count, "lead_time_weeks": s.lead_time_weeks,
            "external_dependency": s.external_dependency,
            "phase_internal": s.phase_internal,
            "risk_score": risk_score(s), "risk_level": r["risk_level"],
            "mitigation": r["mitigation"],
        })
    return {
        "format": "chip-meta-ai SBOM v1 (inventaris komponen & pemasok Terafab)",
        "items": items,
        "count": len(items),
        "note": "Ganti nama pemasok generik dengan vendor aktual + versi saat procurement; pertahankan hash firmware per rilis.",
    }


def render_manufacturing_doc(workload_id: str, phase: int = 2, demand_units: int = 10000,
                             chiplet_id=None, memory_id=None, package_id=None) -> str:
    bom = build_bom(workload_id, phase, chiplet_id, memory_id, package_id)
    cfg = bom["config"]
    traveler = lot_traveler(cfg["chiplet"], phase, demand_units,
                            package_id=cfg["package"], memory_id=cfg["memory"])
    plan = traveler["plan"]
    tp = test_plan(workload_id, cfg["chiplet"], cfg["memory"], cfg["package"])
    sb = sbom()
    lines = [
        f"# Paket Manufaktur Mandiri Terafab — {WORKLOADS[workload_id].name}",
        "",
        f"Dihasilkan oleh chip-meta-ai v{__version__} (`python3 -m chipmeta manufacturing --workload {workload_id} --phase {phase}`). "
        "Manifest regenerasi: `output/GENERATION_MANIFEST.md`.",
        "",
        f"Fase: **{phase}** · Kemandirian: **{traveler['phase_independence_score']:.2f}** · "
        f"Konfigurasi: `{cfg['chiplet']}x{cfg['chiplet_count']}` + `{cfg['memory']}x{cfg['memory_count']}` "
        f"+ `{cfg['package']}`" + (" + Safety MCU ASIL-D" if cfg["safety_mcu"] else ""),
        "",
        "> Dokumen perencanaan produksi (BOM + lot traveler + test plan + SBOM). "
        "Bukan work instruction fab fisik dan bukan bukti silicon.",
        "",
        "## 1. Bill of Materials (per unit modul)",
        "",
        "| Item | Kategori | Qty | Sumber @fase ini | Internal mulai fase | Biaya~USD |",
        "|---|---|---|---|---|---|",
    ]
    for i in bom["items"]:
        cost = f"{i['unit_cost_usd']:.0f}" if i.get("unit_cost_usd") else "—"
        lines.append(
            f"| {i['item']} | {i['category']} | {i['qty_per_unit']} {i['unit']} | {i['source']} | "
            f"{i.get('phase_internal') if i.get('phase_internal') is not None else 'tetap eksternal'} | {cost} |"
        )
    lines += [
        f"",
        f"Total biaya komponen terukur katalog: **${bom['known_cost_per_unit_usd']:.0f}/unit** "
        f"({bom['cost_basis']}).",
        "",
        "## 2. Lot Traveler (urutan proses + gerbang QC)",
        "",
        f"- Demand: {demand_units} unit · wafer dibutuhkan ≈ **{plan['wafers_needed']}** · "
        f"yield keseluruhan ≈ {plan['overall_yield_pct']}% · bottleneck: {plan['bottleneck_step']}",
        "",
        "| # | Langkah | Tahap | Lokasi | Yield langkah | Yield kumulatif | Gerbang QC |",
        "|---|---|---|---|---|---|---|",
    ]
    for s in traveler["steps"]:
        gate = s["qc_gate"]["gate"].split(":")[0] if s["qc_gate"] else "—"
        lines.append(
            f"| {s['seq']} | {s['name']} | {s['stage']} | {s['location']} | {s['yield_per_step_pct']}% | "
            f"{s['cumulative_yield_pct']}% | {gate} |"
        )
    lines += ["", "Gerbang QC detail:"]
    for stage, g in traveler["qc_gates"].items():
        lines.append(f"- **{g['gate']}** — kriteria: {g['criteria']}; bila gagal: {g['action_fail']}")
    lines += [
        "",
        "## 3. Rencana Uji (test plan)",
        "",
        "| ID | Uji | Metode | Kriteria lulus | Jenis bukti |",
        "|---|---|---|---|---|",
    ]
    for t in tp["tests"]:
        ev = t.get("evidence_type", "model")
        lines.append(f"| {t['id']} | {t['name']} | {t.get('method', '')} | {t['pass_criteria']} | {ev} |")
    lines += [
        "",
        "## 4. SBOM & risiko pemasok (ringkas)",
        "",
        f"Komponen terinventaris: {sb['count']}. Risiko tertinggi:",
        "",
    ]
    for item in sb["items"][:5]:
        lines.append(f"- [{item['risk_level']} {item['risk_score']:.0f}] {item['component']} — {item['mitigation']}")
    lines += [
        "",
        "## 5. Gerbang keamanan sebelum rilis",
        "",
        "- Firmware ditandatangani; `final_release_gate` (QC-FT, memblokir rilis) harus `boot_allowed=True`.",
        "- Firewall: internet → fab_ot selalu DENY; hanya engineering_eda → fab_ot:443 (mTLS).",
        "- Audit konfigurasi keamanan harus 100/100 (`python3 -m chipmeta security`).",
        "",
        f"Rekomendasi fase: {plan['recommendation']}",
        "",
    ]
    return "\n".join(lines)
