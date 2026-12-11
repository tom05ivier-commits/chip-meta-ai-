# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
"""Simulator analitik tingkat sistem (roofline + termal + yield).

Model ini sengaja transparan: waktu eksekusi = max(waktu komputasi,
waktu memori) + overhead pipeline/NoC. Hasilnya estimasi perencanaan,
bukan pengukuran silicon.
"""
from __future__ import annotations

import math

from .catalog import (
    CHIPLETS, DEFECT_DENSITY_PER_CM2, MEMORIES, PACKAGES, WAFER_COST_USD, WORKLOADS,
)
from .models import SimResult, Workload

OVERHEAD_FRACTION = 0.08  # pipeline, NoC, sinkronisasi


def dies_per_wafer(area_mm2: float, wafer_diameter_mm: float = 300.0) -> float:
    """Formula DPW standar: pi*(D/2)^2/A - pi*D/sqrt(2A) (koreksi edge)."""
    gross = math.pi * (wafer_diameter_mm / 2) ** 2 / area_mm2
    edge = math.pi * wafer_diameter_mm / math.sqrt(2 * area_mm2)
    return max(1.0, gross - edge)


def derived_peak_tops(chip) -> float:
    """TOPS turunan eksplisit untuk chiplet systolic: 2*rows*cols*tiles*clock.
    Untuk basis CPU/scalar fungsi ini tidak dipakai (peak adalah estimasi CPU)."""
    rows, cols = chip.array
    return 2 * rows * cols * chip.tile_count * chip.clock_ghz / 1000.0


def poisson_yield(area_mm2: float, node_nm: int) -> float:
    d = DEFECT_DENSITY_PER_CM2.get(node_nm, 0.2)
    area_cm2 = area_mm2 / 100.0
    return math.exp(-area_cm2 * d)


def wafer_model_die_cost(chiplet_id: str) -> float:
    """Biaya die model wafer mentah pada volume tinggi (wafer / (dies × yield)).

    Angka ini sengaja TIDAK dipakai sebagai harga modul: pada volume pilot
    ia meremehkan biaya nyata (mask/NRE, test, screening rad-hard, margin).
    Dipakai hanya sebagai lantai biaya fabrikasi wafer.
    """
    c = CHIPLETS[chiplet_id]
    wafer = WAFER_COST_USD.get(c.node_nm, 5000.0)
    dpw = dies_per_wafer(c.area_mm2)
    y = poisson_yield(c.area_mm2, c.node_nm)
    return wafer / max(1.0, dpw * y)


def estimate_die_cost(chiplet_id: str) -> float:
    """Estimasi biaya die termuat untuk satu-satunya sumber harga di seluruh
    simulator/BOM/laporan: estimasi katalog pilot-volume (termasuk test &
    screening), tidak pernah di bawah lantai model wafer."""
    c = CHIPLETS[chiplet_id]
    return max(float(c.cost_usd_est), wafer_model_die_cost(chiplet_id))


def package_compatible(memory_id: str, package_id: str) -> bool:
    m = MEMORIES[memory_id]
    if m.requires_package:
        return package_id in m.requires_package
    return package_id != "stack-3d" or m.kind != "lpddr"


def simulate(
    workload_id: str,
    chiplet_id: str,
    memory_id: str,
    package_id: str,
    chiplet_count: int = 1,
    memory_count: int = 1,
    ambient_c: float | None = None,
    safety_mcu: bool = False,
) -> SimResult:
    wl: Workload = WORKLOADS[workload_id]
    chip = CHIPLETS[chiplet_id]
    mem = MEMORIES[memory_id]
    pkg = PACKAGES[package_id]
    ambient = wl.ambient_c if ambient_c is None else ambient_c

    violations: list[str] = []
    if not package_compatible(memory_id, package_id):
        violations.append(
            f"memori {memory_id} tidak kompatibel dengan package {package_id} "
            f"(butuh {mem.requires_package or 'non-3D'})"
        )
    total_capacity = mem.capacity_gb * memory_count
    if total_capacity < wl.memory_footprint_gb:
        violations.append(
            f"kapasitas memori {total_capacity:.1f}GB < kebutuhan {wl.memory_footprint_gb:.1f}GB"
        )
    # Lalu lintas per task harus minimal dapat menampung bobot model yang
    # tidak muat di SRAM on-chip (SRAM katalog hanya 4MB): footprint GB
    # yang tidak resident wajib dialirkan dari memori eksternal per task.
    footprint_bytes = wl.memory_footprint_gb * 1e9
    if wl.bytes_per_task < footprint_bytes:
        violations.append(
            f"bytes_per_task {wl.bytes_per_task/1e9:.1f}GB < footprint model "
            f"{wl.memory_footprint_gb:.1f}GB: bobot tidak resident tidak mungkin "
            f"mengalir lebih kecil dari ukurannya"
        )
    if wl.redundancy_required and chiplet_count < 2:
        violations.append(
            "workload mensyaratkan redundansi: chiplet_count harus >= 2 "
            "(redundansi tidak boleh hanya berupa lebar pencarian optimizer)"
        )
    # Radiasi: margin desain >=1.5x kebutuhan misi untuk chiplet; memori
    # memakai field radiation_krad eksplisit (bukan whitelist nama); package
    # untuk misi radiasi wajib space-rated (hermetis).
    req_rad = wl.radiation_krad_required
    if req_rad > 0 and chip.radiation_krad < req_rad * 1.5:
        violations.append(
            f"toleransi radiasi chiplet {chip.radiation_krad:.0f}krad < margin desain "
            f"1.5x kebutuhan {req_rad:.0f}krad (butuh >= {req_rad*1.5:.0f}krad)"
        )
    if req_rad > 0 and mem.radiation_krad < req_rad:
        violations.append(
            f"memori {memory_id} toleransi radiasi {mem.radiation_krad:.0f}krad < "
            f"butuh {req_rad:.0f}krad (field radiation_krad memori)"
        )
    if req_rad >= 30 and not pkg.space_rated:
        violations.append(
            f"package {package_id} bukan space-rated/hermetis untuk misi radiasi {req_rad:.0f}krad"
        )
    if wl.safety_required == "ASIL-D" and chip.safety != "ASIL-D" and not safety_mcu:
        violations.append("butuh Safety MCU ASIL-D terpisah (safety_mcu=True)")
    if wl.safety_required == "space-grade" and chip.safety != "space-grade":
        violations.append(f"butuh chiplet space-grade, bukan {chip.safety}")

    peak_tops = chip.peak_int8_tops * chiplet_count
    mem_bw = mem.bandwidth_gbps * memory_count  # GB/s
    eff_bw = min(mem_bw, pkg.interconnect_bandwidth_gbps * max(1, memory_count))
    ai = wl.ops_per_task / wl.bytes_per_task if wl.bytes_per_task else 0.0
    # Roofline: TOPS tercapai dibatasi memori = bandwidth(Dbyte/s) * intensitas(ops/byte)
    mem_roofline_tops = (eff_bw * 1e9 * ai) / 1e12
    effective_tops = min(peak_tops, mem_roofline_tops) if mem_roofline_tops > 0 else peak_tops
    utilization = effective_tops / peak_tops if peak_tops else 0.0

    compute_s = wl.ops_per_task / (effective_tops * 1e12)
    memory_s = wl.bytes_per_task / (eff_bw * 1e9)
    latency_s = max(compute_s, memory_s) * (1.0 + OVERHEAD_FRACTION)
    latency_ms = latency_s * 1000.0
    throughput = 1.0 / latency_s if latency_s > 0 else 0.0

    safety = CHIPLETS["safety-mcu-lockstep"]
    safety_power = (safety.static_power_w + safety.peak_power_w * 0.4) if safety_mcu else 0.0
    power = (
        (chip.static_power_w + chip.peak_power_w * (0.25 + 0.75 * utilization)) * chiplet_count
        + mem.power_w * memory_count
        + safety_power
    )
    junction = ambient + power * pkg.thermal_resistance_c_per_w
    # Kelayakan termal dinilai pada ambient terburuk workload (temp_max_c),
    # bukan ambient nominal yang nyaman.
    junction_worst = wl.temp_max_c + power * pkg.thermal_resistance_c_per_w
    throttled = junction_worst > chip.max_temp_c
    if throttled:
        violations.append(
            f"suhu junction worst-case {junction_worst:.1f}C (ambient {wl.temp_max_c}C) > "
            f"maks chiplet {chip.max_temp_c}C (throttling pada kondisi terburuk)"
        )
    derated_pkg_max = min(pkg.max_power_w,
                           max(0.0, (chip.max_temp_c - wl.temp_max_c) / pkg.thermal_resistance_c_per_w))
    if power > derated_pkg_max:
        violations.append(
            f"daya {power:.1f}W > batas package ter-derating {derated_pkg_max:.1f}W "
            f"pada ambient {wl.temp_max_c}C (rating katalog {pkg.max_power_w:.0f}W)"
        )
    if power > wl.power_budget_w:
        violations.append(f"daya {power:.1f}W > anggaran workload {wl.power_budget_w:.0f}W")
    if latency_ms > wl.latency_target_ms:
        violations.append(
            f"latensi {latency_ms:.1f}ms > target {wl.latency_target_ms:.0f}ms"
        )
    if throughput < wl.throughput_target_per_s:
        violations.append(
            f"throughput {throughput:.2f}/s < target {wl.throughput_target_per_s}/s"
        )

    die_yield = poisson_yield(chip.area_mm2, chip.node_nm)
    pkg_yield = {"qfn-sederhana": 0.99, "bga-otomotif": 0.985, "fanout-sip": 0.97,
                 "keramik-hermetis-space": 0.98,
                 "interposer-2.5d": 0.92, "stack-3d": 0.88}.get(package_id, 0.95)
    mem_yield = {"hbm": 0.90, "lpddr": 0.99, "sram_onchip": 0.995}.get(mem.kind, 0.98) ** memory_count
    est_yield = (die_yield ** chiplet_count) * mem_yield * pkg_yield
    cost = (
        estimate_die_cost(chiplet_id) * chiplet_count
        + mem.cost_usd_est * memory_count
        + pkg.cost_usd_est
        + (estimate_die_cost("safety-mcu-lockstep") if safety_mcu else 0.0)
    )

    return SimResult(
        workload_id=wl.id, chiplet_id=chip.id, chiplet_count=chiplet_count,
        memory_id=mem.id, memory_count=memory_count, package_id=pkg.id,
        peak_tops=peak_tops, effective_tops=effective_tops,
        utilization=utilization, arithmetic_intensity=ai,
        compute_ms=compute_s * 1000.0, memory_ms=memory_s * 1000.0,
        latency_ms=latency_ms, throughput_per_s=throughput,
        power_w=power, junction_c=junction, junction_worst_c=junction_worst, throttled=throttled,
        estimated_yield=est_yield, estimated_cost_usd=cost,
        feasible=len(violations) == 0, violations=violations,
    )
