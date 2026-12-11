# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
"""Optimizer konfigurasi chiplet + memori + package per workload.

Saringan keras (feasibility) lalu skor tertimbang yang terdokumentasi:
latensi (28), daya (24), biaya harapan per unit baik = biaya/yield (16),
dependensi eksternal (22), luas total die (6 per 300mm2), penalti termal
worst-case dan penalti utilisasi >85% (tanpa headroom). Skor 0..100, lebih
tinggi lebih baik. Safety MCU wajib TIDAK ikut rata-rata dependensi agar
penambahan komponen keselamatan tidak menaikkan skor kemandirian semu.
"""
from __future__ import annotations

from dataclasses import dataclass

from .catalog import CHIPLETS, MEMORIES, PACKAGES, WORKLOADS
from .models import SimResult
from .simulator import package_compatible, simulate


@dataclass
class ScoredConfig:
    result: SimResult
    score: float
    external_dependency: float
    notes: list[str]


def _dependency(chiplet_id: str, memory_id: str, package_id: str, safety_mcu: bool = False) -> float:
    # Safety MCU sengaja dikeluarkan dari rata-rata: ia komponen wajib
    # keselamatan, bukan pilihan kemandirian (mengeluarkannya mencegah
    # skor naik hanya karena menambah komponen).
    vals = [
        CHIPLETS[chiplet_id].external_dependency,
        MEMORIES[memory_id].external_dependency,
        PACKAGES[package_id].external_dependency,
    ]
    return sum(vals) / len(vals)


def score_result(result: SimResult, workload_id: str, dep: float) -> float:
    wl = WORKLOADS[workload_id]
    latency_ratio = min(result.latency_ms / wl.latency_target_ms, 2.0)
    power_ratio = min(result.power_w / wl.power_budget_w, 2.0)
    # Biaya harapan per unit BAIK (yield ikut menentukan biaya efektif)
    expected_cost = result.estimated_cost_usd / max(result.estimated_yield, 0.05)
    cost_norm = min(expected_cost / 600.0, 2.0)
    chip = CHIPLETS[result.chiplet_id]
    area_ratio = min((chip.area_mm2 * result.chiplet_count) / 300.0, 2.0)
    # Margin termal worst-case: 0 di batas Tjmax, negatif bila melampaui
    thermal_margin_c = chip.max_temp_c - result.junction_worst_c
    score = 100.0
    score -= latency_ratio * 28.0
    score -= power_ratio * 24.0
    score -= cost_norm * 16.0
    score -= dep * 22.0
    score -= area_ratio * 6.0
    if result.utilization > 0.85:
        score -= (result.utilization - 0.85) * 20.0  # tanpa headroom = risiko, bukan bonus
    score -= max(0.0, 20.0 - thermal_margin_c) * 0.5  # margin <20C dihukum bertingkat
    if result.throttled:
        score -= 25.0
    return max(0.0, min(100.0, score))


def sensitivity_sweep(base_workload_id: str = "av-persepsi-l4") -> list[dict]:
    """Bukti klaim LPDDR-vs-HBM: sapukan lalu lintas memori per task.

    Untuk setiap pengali bytes_per_task dan target latensi, workload tiruan
    di_optimizer-kan dan pemenang dicatat. Ini artefak yang dapat
    direproduksi untuk pernyataan "HBM menang hanya pada AI rendah".
    """
    from dataclasses import replace

    base = WORKLOADS[base_workload_id]
    rows = []
    # Sapuan absolut GB/task pada target latensi dasar workload: LPDDR
    # (410 GB/s) layak sampai memori mendominasi anggaran latensi, lalu
    # HBM (819 GB/s) mengambil alih — titik silang adalah buktinya.
    for bytes_gb in (15.0, 18.0, 22.0, 26.0, 30.0):
        lat = base.latency_target_ms
        tmp_id = f"__sens_{base_workload_id}_{int(bytes_gb)}"
        wl2 = replace(base, id=tmp_id, bytes_per_task=bytes_gb * 1e9)
        WORKLOADS[tmp_id] = wl2
        try:
            ranked = optimize(tmp_id, top_n=1)
        finally:
            del WORKLOADS[tmp_id]
        if ranked:
            r = ranked[0].result
            rows.append({
                "bytes_per_task_gb": bytes_gb, "latency_target_ms": lat,
                "arithmetic_intensity": round(wl2.ops_per_task / wl2.bytes_per_task, 1),
                "winner_chiplet": r.chiplet_id, "winner_memory": r.memory_id,
                "winner_package": r.package_id, "memory_kind": MEMORIES[r.memory_id].kind,
                "latency_ms": round(r.latency_ms, 1), "score": ranked[0].score,
            })
        else:
            rows.append({"bytes_per_task_gb": bytes_gb, "latency_target_ms": lat,
                         "arithmetic_intensity": round(wl2.ops_per_task / wl2.bytes_per_task, 1),
                         "winner_chiplet": None, "memory_kind": None})
    return rows


def optimize(
    workload_id: str,
    top_n: int = 5,
    max_power_w: float | None = None,
    max_cost_usd: float | None = None,
    prefer_mandiri: bool = False,
) -> list[ScoredConfig]:
    wl = WORKLOADS[workload_id]
    candidates: list[ScoredConfig] = []
    safety_mcu = wl.safety_required == "ASIL-D"
    counts = [1, 2, 4] if wl.redundancy_required else [1, 2]
    #Untuk workload daya besar, 4 chiplet relevan; yang lain dibatasi anggaran daya di saringan.
    for chiplet_id, chip in CHIPLETS.items():
        if chip.kind in ("safety_mcu", "sensor_hub"):
            continue
        for count in counts:
            for memory_id, mem in MEMORIES.items():
                mem_counts = [1, 2] if mem.capacity_gb >= 4 else [1]
                for mem_count in mem_counts:
                    if mem.capacity_gb * mem_count < wl.memory_footprint_gb:
                        continue
                    for package_id in PACKAGES:
                        if not package_compatible(memory_id, package_id):
                            continue
                        try:
                            r = simulate(
                                workload_id, chiplet_id, memory_id, package_id,
                                chiplet_count=count, memory_count=mem_count,
                                safety_mcu=safety_mcu,
                            )
                        except Exception:
                            continue
                        if not r.feasible:
                            continue
                        if max_power_w is not None and r.power_w > max_power_w:
                            continue
                        if max_cost_usd is not None and r.estimated_cost_usd > max_cost_usd:
                            continue
                        dep = _dependency(chiplet_id, memory_id, package_id, safety_mcu)
                        sc = score_result(r, workload_id, dep)
                        if prefer_mandiri:
                            sc = max(0.0, sc - dep * 18.0)
                        notes = []
                        if r.utilization < 0.35:
                            notes.append("memori-bound: tambah bandwidth / kurangi chiplet")
                        elif r.utilization > 0.85:
                            notes.append("compute-bound: mendekati puncak roofline")
                        if count > 1:
                            notes.append(f"{count}x chiplet (redundansi/paralel)")
                        if mem.kind == "hbm":
                            notes.append("butuh interposer 2.5D/3D + HBM eksternal")
                        if dep < 0.45:
                            notes.append("relatif mandiri (node matang)")
                        candidates.append(ScoredConfig(r, round(sc, 1), round(dep, 3), notes))
    candidates.sort(key=lambda c: c.score, reverse=True)
    # De-duplikasi: satu per kombinasi chiplet+memori+package terbaik
    seen: set[tuple] = set()
    uniq: list[ScoredConfig] = []
    for c in candidates:
        key = (c.result.chiplet_id, c.result.memory_id, c.result.package_id)
        if key in seen:
            continue
        seen.add(key)
        uniq.append(c)
        if len(uniq) >= top_n:
            break
    return uniq
