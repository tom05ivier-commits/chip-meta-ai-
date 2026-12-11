# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
"""Model data inti chip-meta-ai.

Semua angka di modul ini adalah estimasi tingkat sistem untuk perencanaan
fabrikasi terintegrasi (Terafab) -- bukan klaim hasil silicon / tape-out.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Chiplet:
    id: str
    name: str
    kind: str  # ai_compute | vision_dsp | safety_mcu | radhard_cpu | sensor_hub
    array: tuple[int, int]  # baris x kolom systolic
    peak_int8_tops: float
    peak_fp16_tflops: float
    peak_power_w: float
    static_power_w: float
    area_mm2: float
    node_nm: int
    max_temp_c: int
    radiation_krad: float  # total ionising dose yang ditoleransi (0 = tidak dirancang)
    safety: str  # none | ASIL-B | ASIL-D | DO-254-like | space-grade
    cost_usd_est: float  # estimasi pilot-volume die+test/screening; lihat simulator.estimate_die_cost
    external_dependency: float  # 0.0 mandiri penuh .. 1.0 sepenuhnya eksternal
    tile_count: int = 1  # jumlah tile systolic di dalam satu chiplet (1 tile = array pada field `array`)
    clock_ghz: float = 1.0  # clock target tile; TOPS systolic = 2*rows*cols*tile_count*clock_ghz/1000
    tops_basis: str = "systolic tile farm"
    description: str = ""


@dataclass(frozen=True)
class MemoryOption:
    id: str
    name: str
    kind: str  # sram_onchip | lpddr | hbm | mr_dram
    capacity_gb: float
    bandwidth_gbps: float  # GB/s
    power_w: float
    cost_usd_est: float
    requires_package: tuple[str, ...]  # package id yang kompatibel, kosong = semua kecuali 3d
    external_dependency: float
    radiation_krad: float = 0.0  # toleransi TID teruji; 0 = komersial tidak dirancang untuk radiasi
    stack_height_mm: float = 0.0


@dataclass(frozen=True)
class PackageOption:
    id: str
    name: str
    kind: str  # qfn | bga | fanout_sip | interposer_2_5d | stack_3d
    thermal_resistance_c_per_w: float  # junction->ambient sistem
    interconnect_bandwidth_gbps: float  # agregat chiplet<->memori di dalam package
    max_power_w: float
    cost_usd_est: float
    external_dependency: float
    space_rated: bool = False  # hermetis/kualifikasi ruang (bukan sekadar label duduk di satelit)
    description: str = ""


@dataclass(frozen=True)
class Workload:
    id: str
    name: str
    domain: str  # kendaraan_otonom | robot | satelit
    ops_per_task: float  # operasi per frame / inferensi / task
    bytes_per_task: float  # lalu lintas memori per task (byte)
    memory_footprint_gb: float  # model + buffer yang harus muat
    latency_target_ms: float
    throughput_target_per_s: float
    power_budget_w: float
    ambient_c: float
    temp_min_c: int
    temp_max_c: int
    radiation_krad_required: float
    safety_required: str
    redundancy_required: bool
    description: str = ""


@dataclass
class SimResult:
    workload_id: str
    chiplet_id: str
    chiplet_count: int
    memory_id: str
    memory_count: int
    package_id: str
    peak_tops: float
    effective_tops: float
    utilization: float
    arithmetic_intensity: float  # ops/byte
    compute_ms: float
    memory_ms: float
    latency_ms: float
    throughput_per_s: float
    power_w: float
    junction_c: float  # pada ambient nominal workload
    junction_worst_c: float  # pada ambient maksimum workload (temp_max_c) — penentu kelayakan termal
    throttled: bool
    estimated_yield: float
    estimated_cost_usd: float
    feasible: bool
    violations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "workload": self.workload_id,
            "chiplet": self.chiplet_id,
            "chiplet_count": self.chiplet_count,
            "memory": self.memory_id,
            "memory_count": self.memory_count,
            "package": self.package_id,
            "peak_tops_int8": round(self.peak_tops, 2),
            "effective_tops_int8": round(self.effective_tops, 2),
            "utilization_pct": round(self.utilization * 100, 1),
            "arithmetic_intensity_op_per_byte": round(self.arithmetic_intensity, 3),
            "compute_ms": round(self.compute_ms, 3),
            "memory_ms": round(self.memory_ms, 3),
            "latency_ms": round(self.latency_ms, 3),
            "throughput_per_s": round(self.throughput_per_s, 3),
            "power_w": round(self.power_w, 2),
            "junction_c": round(self.junction_c, 1),
            "junction_worst_c": round(self.junction_worst_c, 1),
            "throttled": self.throttled,
            "estimated_yield_pct": round(self.estimated_yield * 100, 1),
            "estimated_cost_usd": round(self.estimated_cost_usd, 2),
            "feasible": self.feasible,
            "violations": list(self.violations),
        }
