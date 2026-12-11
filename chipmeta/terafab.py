# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
"""Perencana fabrikasi terintegrasi (Terafab).

Terafab = satu atap terintegrasi: desain chiplet -> wafer fab -> memori ->
pengemasan lanjut (2.5D/3D) -> pengujian, di bawah satu rantai kendali,
untuk mengurangi ketergantungan pada pemasok eksternal secara bertahap.

Modul ini menghitung: yield gabungan, wafer yang dibutuhkan, kapasitas
tool (bottleneck), waktu siklus, dan skor kemandirian per fase.
"""
from __future__ import annotations

from dataclasses import dataclass

from .simulator import dies_per_wafer, poisson_yield


@dataclass(frozen=True)
class FabStep:
    id: str
    name: str
    tool: str
    stage: str  # front_end | wafer_test | packaging | final_test
    yield_per_step: float
    hours_per_wafer_lot: float  # waktu pemrosesan kasar per lot setara wafer
    tools_needed_per_1000_wafers_month: float
    external_dependency: float  # 0 mandiri .. 1 eksternal penuh
    internal_from_phase: int  # fase Terafab mulai bisa internal
    note: str = ""


FAB_STEPS: list[FabStep] = [
    FabStep("mask_shop", "Mask shop / reticle", "Mask writer + inspector", "preparation", 0.998, 1.0, 2, 0.65, 2, "Mask set adalah prasyarat litografi; cacat mask ditolak di gerbang incoming."),
    FabStep("resist_track", "Resist coat / develop (track)", "Coater-developer track", "front_end", 0.998, 1.2, 4, 0.5, 1, "Pelapisan & pengembangan photoresist sebelum eksposur."),
    FabStep("litho_193i", "Litografi 193i (≥16 nm)", "193i scanner", "front_end", 0.995, 2.5, 6, 0.35, 1, "Cukup untuk node >=16nm; realistis internal mulai Fase 1."),
    FabStep("litho_euv", "Litografi EUV (<10 nm)", "EUV scanner", "front_end", 0.995, 2.5, 3, 1.0, 99, "Ketergantungan eksternal terberat; TIDAK diinternalisasi (Fase 99)."),
    FabStep("etch", "Etsa", "Plasma etcher", "front_end", 0.99, 4.0, 10, 0.5, 1),
    FabStep("depo", "Deposisi film tipis", "CVD/PVD tools", "front_end", 0.992, 5.0, 12, 0.55, 1),
    FabStep("implant", "Implantasi ion", "Ion implanter", "front_end", 0.995, 2.0, 4, 0.6, 1),
    FabStep("cmp", "CMP (planarisisasi)", "CMP polisher", "front_end", 0.99, 1.5, 5, 0.45, 1),
    FabStep("metal", "Metalisisasi & via", "PVD + plating", "front_end", 0.988, 3.5, 9, 0.5, 1),
    FabStep("metrology_inspection", "Metrologi & inspeksi (CD/overlay)", "CD-SEM + overlay metrology", "front_end", 0.997, 2.0, 6, 0.55, 1, "Hold point: lot menyimpang ditahan sebelum wafer sort."),
    FabStep("wafer_test", "Uji wafer (sort)", "Prober + ATE", "wafer_test", 0.99, 3.0, 8, 0.4, 1),
    FabStep("dice", "Dicing wafer", "Laser dicing saw", "packaging", 0.995, 0.8, 4, 0.3, 1),
    FabStep("backgrind_thin", "Backgrind / penipisan wafer", "Grinder + TSV reveal", "packaging", 0.992, 1.2, 4, 0.5, 2, "Hanya untuk jalur 2.5D/3D/HBM; inspeksi post-thinning di gerbang QC-PK."),
    FabStep("bump", "Bump / TSV", "Bump plating + TSV etch", "packaging", 0.98, 2.2, 6, 0.7, 2, "Syarat HBM dan interposer; dilewati untuk BGA/QFN polos."),
    FabStep("hybrid", "Hybrid bonding / attach", "Die bonder presisi", "packaging", 0.97, 3.0, 6, 0.75, 2, "Inti pengemasan 2.5D/3D Terafab."),
    FabStep("memory_singulation", "Singulasi + KGD test memori", "Wafer saw memori + tester", "packaging", 0.99, 1.5, 4, 0.8, 3, "Hanya HBM: die memori baik (known-good-die) sebelum stacking."),
    FabStep("hbm_stack", "Stacking HBM", "Stack bonder + test", "packaging", 0.96, 4.0, 5, 0.9, 3, "Hanya HBM; tetap eksternal sampai Fase 3 pilot."),
    FabStep("final_test", "Uji akhir + burn-in", "ATE + burn-in oven paralel", "final_test", 0.985, 6.0, 14, 0.4, 1),
    FabStep("qual_lab", "Lab kualifikasi reliabilitas (sampling)", "HTOL/TC/HAST chambers", "qualification", 1.0, 12.0, 4, 0.5, 4, "Uji sampel kualifikasi (bukan per-lot); yield langkah 1.0 karena tidak menyaring lot produksi."),
]

_ADVANCED_PKG_KINDS = {"interposer_2_5d", "stack_3d"}


def steps_for_config(node_nm: int, package_kind: str | None = None,
                     memory_kind: str | None = None) -> list[FabStep]:
    """Langkah fab yang benar-benar berlaku untuk satu konfigurasi produk.

    - Litografi dipilih oleh node: >=16nm memakai 193i, <10nm memakai EUV
      (satu langkah, bukan dua). Node 10-15nm diperlakukan sebagai EUV.
    - backgrind/bump/hybrid hanya untuk package lanjut (interposer/3D);
      memory_singulation/hbm_stack hanya untuk memori HBM.
    - package_kind/memory_kind None = konfigurasi generik (semua langkah
      pengemasan lanjut ikut, untuk perencanaan kapasitas fab umum).
    """
    litho_id = "litho_193i" if node_nm >= 16 else "litho_euv"
    out: list[FabStep] = []
    for s in FAB_STEPS:
        if s.id in ("litho_193i", "litho_euv"):
            if s.id == litho_id:
                out.append(s)
            continue
        if s.id == "backgrind_thin":
            if package_kind is not None and memory_kind is None and package_kind not in _ADVANCED_PKG_KINDS:
                continue
            if package_kind is not None and package_kind not in _ADVANCED_PKG_KINDS and memory_kind != "hbm":
                continue
        if s.id in ("bump", "hybrid"):
            if package_kind is not None and package_kind not in _ADVANCED_PKG_KINDS:
                continue
        if s.id in ("memory_singulation", "hbm_stack"):
            if memory_kind is not None and memory_kind != "hbm":
                continue
        out.append(s)
    return out

PHASES: list[dict] = [
    {
        "phase": 0, "name": "Fase 0 — Fabrikasi eksternal terkelola",
        "node_nm": "28-40 (foundry mitra)", "packaging": "BGA/QFN, LPDDR",
        "internal": "desain chiplet, verifikasi, firewall OT internal",
        "goal": "Produk pertama jalan; ketergantungan tinggi tapi terkendali kontrak.",
    },
    {
        "phase": 1, "name": "Fase 1 — Pilot line mandiri node matang",
        "node_nm": "28nm", "packaging": "BGA, fan-out SiP, LPDDR",
        "internal": "front-end 28nm, wafer test, dicing, final test",
        "goal": "Chiplet robot & parkir otonom diproduksi internal; litho 193i.",
    },
    {
        "phase": 2, "name": "Fase 2 — Pengemasan lanjut internal",
        "node_nm": "16-28nm", "packaging": "interposer 2.5D, bump/TSV",
        "internal": "+ bump/TSV, hybrid bonding, interposer attach",
        "goal": "Chiplet AI kendaraan otonom + HBM beli jadi terintegrasi internal.",
    },
    {
        "phase": 3, "name": "Fase 3 — Node lanjut & memori internal pilot",
        "node_nm": "7nm (EUV mitra terbatas)", "packaging": "2.5D + stack 3D, HBM pilot",
        "internal": "+ stacking HBM pilot, 3D TSV penuh",
        "goal": "AI Core S16 dan HBM internal pilot; EUV tetap titik rawan eksternal.",
    },
    {
        "phase": 4, "name": "Fase 4 — Terafab penuh terintegrasi",
        "node_nm": "7-16nm balok", "packaging": "2.5D/3D penuh, fan-out, chiplet hub",
        "internal": "seluruh rantai kecuali EUV & bahan baku khusus (dual-source)",
        "goal": "Kemandirian maksimal: desain-fab-memori-kemas-uji satu atap + satelit rad-hard line.",
    },
]


LOT_WAFERS = 25  # ukuran lot standar untuk konversi jam/lot -> jam/wafer
TOOL_HOURS_PER_MONTH = 720 * 0.85  # 24x30 jam x OEE 0.85 per tool
QUEUE_BASE_DAYS = 14.0  # antrean antar-tool + hold metrologi (konstanta model eksplisit)
QUEUE_FACTOR = 4.0  # pengali waktu proses pada model antrean kasar


def compound_yield(steps: list[FabStep] | None = None) -> float:
    y = 1.0
    for s in (steps or FAB_STEPS):
        y *= s.yield_per_step
    return y


def independence_score(phase: int) -> float:
    """Skor kemandirian gabungan langkah fab + item rantai pasok (0..1).

    Bobot: setiap FabStep = 2, setiap item SUPPLIERS = 1. Item dihitung
    internal bila fase internalisasinya <= fase berjalan; item dengan fase
    None/99 (EUV, EDA, LPDDR, sel surya) tidak pernah internal. Karena lab
    kualifikasi dan beberapa item supplier berfase 4, skor Fase 4 selalu
    lebih tinggi dari Fase 3 (tidak ada plateau).
    """
    from .supplychain import SUPPLIERS

    total = 0.0
    internal = 0.0
    for s in FAB_STEPS:
        total += 2.0
        if s.internal_from_phase <= phase:
            internal += 2.0
    for item in SUPPLIERS:
        total += 1.0
        if item.phase_internal is not None and item.phase_internal <= phase:
            internal += 1.0
    return round(internal / total, 4) if total else 0.0


# Nama lama dipertahankan sebagai alias internal
def _independence_simple(phase: int) -> float:
    return independence_score(phase)


def plan_fab(
    demand_units: int,
    area_mm2: float,
    node_nm: int,
    phase: int = 2,
    wafers_per_month_capacity: int = 1000,
    steps: list[FabStep] | None = None,
) -> dict:
    """Rencana kapasitas fab untuk satu node (langkah dipilih per node;
    panggil manufacturing.lot_traveler untuk langkah per konfigurasi produk).
    Kapasitas dihitung dari utilisasi tool, bukan jam terbesar semata:
    tools_needed = ceil(jam_per_wafer x wafer/bulan / jam_tool_per_bulan),
    utilisasi = tools_needed / armada pada kapasitas tersebut."""
    import math as _math

    selected = steps if steps is not None else steps_for_config(node_nm)
    die_yield = poisson_yield(area_mm2, node_nm)
    process_yield = compound_yield(selected)
    overall = die_yield * process_yield
    dpw = dies_per_wafer(area_mm2)
    good_per_wafer = dpw * overall
    wafers = demand_units / good_per_wafer if good_per_wafer > 0 else float("inf")
    months = wafers / wafers_per_month_capacity if wafers_per_month_capacity else 0.0

    bottleneck = None  # (id, name, total_hours, utilisation)
    step_loads = []
    for s in selected:
        hours_per_wafer = s.hours_per_wafer_lot / LOT_WAFERS
        total_hours = hours_per_wafer * wafers
        monthly_hours = hours_per_wafer * wafers_per_month_capacity
        tools_needed = max(1, _math.ceil(monthly_hours / TOOL_HOURS_PER_MONTH)) if monthly_hours > 0 else 0
        fleet = max(1.0, s.tools_needed_per_1000_wafers_month * wafers_per_month_capacity / 1000.0)
        utilisation = tools_needed / fleet if fleet else 0.0
        step_loads.append((s.id, s.name, round(total_hours, 1), tools_needed, round(utilisation, 3)))
        cand = (s.id, s.name, total_hours, utilisation)
        if bottleneck is None or (cand[3], cand[2]) > (bottleneck[3], bottleneck[2]):
            bottleneck = cand
    cycle_hours = sum(s.hours_per_wafer_lot for s in selected)
    external_steps = [s.name for s in selected if s.internal_from_phase > phase]

    return {
        "demand_units": demand_units,
        "area_mm2": area_mm2,
        "node_nm": node_nm,
        "dies_per_wafer_gross": round(dpw, 1),
        "die_yield_pct": round(die_yield * 100, 1),
        "process_yield_pct": round(process_yield * 100, 1),
        "overall_yield_pct": round(overall * 100, 1),
        "good_dies_per_wafer": round(good_per_wafer, 1),
        "wafers_needed": round(wafers, 1),
        "months_at_capacity": round(months, 2),
        "capacity_wafers_per_month": wafers_per_month_capacity,
        "cycle_hours_sum_per_lot25": round(cycle_hours, 1),
        "cycle_hours_sum": round(cycle_hours, 1),  # kompatibilitas pembaca lama
        "cycle_days_est": round(QUEUE_BASE_DAYS + cycle_hours / 24.0 * QUEUE_FACTOR, 1),
        "bottleneck_step": bottleneck[1] if bottleneck else None,
        "bottleneck_tool_hours": round(bottleneck[2], 1) if bottleneck else 0,
        "bottleneck_utilisation": round(bottleneck[3], 3) if bottleneck else 0,
        "steps_applied": [s.id for s in selected],
        "tool_hours_by_step": step_loads,
        "phase": phase,
        "independence_score": _independence_simple(phase),
        "external_steps_remaining": external_steps,
        "recommendation": _recommendation(phase, bottleneck[1] if bottleneck else ""),
    }


def _recommendation(phase: int, bottleneck: str) -> str:
    if phase <= 1:
        return (f"Mulai pilot line 28nm; jangan bangun HBM dulu. Bottleneck awal: {bottleneck}. "
                "Fokus yield wafer test & final test.")
    if phase == 2:
        return (f"Investasi bump/TSV + hybrid bonding (2.5D). Bottleneck: {bottleneck}. "
                "HBM tetap beli, integrasikan internal.")
    return (f"Fase lanjut: pilot stack HBM & node lanjut, bottleneck {bottleneck}. "
            "EUV tetap dual-source; bangun buffer stock wafer & interposer.")


def roadmap() -> list[dict]:
    out = []
    for p in PHASES:
        row = dict(p)
        row["independence_score"] = _independence_simple(p["phase"])
        row["external_dependency_pct"] = round((1 - row["independence_score"]) * 100, 1)
        out.append(row)
    return out
