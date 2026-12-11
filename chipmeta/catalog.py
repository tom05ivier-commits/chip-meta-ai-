# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
"""Katalog komponen: chiplet AI, memori, kemasan, dan beban kerja.

Chiplet systolic di katalog adalah "tile farm": satu chiplet memuat
`tile_count` tile sebesar field `array` (RTL yang digenerate adalah SATU
tile). TOPS diturunkan eksplisit: 2*rows*cols*tile_count*clock_ghz/1000
(unit test menegakkan identitas ini). Field peak_fp16 adalah estimasi
arsitektur tingkat chiplet dan tidak memiliki datapath FP16 di RTL
(PE adalah INT8 MAC) — jangan pakai sebagai klaim RTL.

Dirancang untuk tiga domain target Terafab:
kendaraan otonom, robot, dan satelit.
Node yang dipilih sengaja berjenjang dari yang realistis dibuat mandiri
(28-40 nm) sampai node lanjut (7 nm) sebagai target Fase 3 Terafab.
"""
from __future__ import annotations

from .models import Chiplet, MemoryOption, PackageOption, Workload

CHIPLETS: dict[str, Chiplet] = {
    c.id: c
    for c in [
        Chiplet(
            id="ai-core-s4", name="AI Core S4 (4x4 systolic)", kind="ai_compute",
            array=(4, 4), peak_int8_tops=32.0, peak_fp16_tflops=4.0,
            peak_power_w=15.0, static_power_w=2.0, area_mm2=25.0, node_nm=28,
            max_temp_c=125, radiation_krad=0.0, safety="ASIL-B",
            cost_usd_est=38.0, external_dependency=0.45, tile_count=1000,
            description="Node matang 28nm, target produksi mandiri pertama Terafab.",
        ),
        Chiplet(
            id="ai-core-s8", name="AI Core S8 (8x8 systolic)", kind="ai_compute",
            array=(8, 8), peak_int8_tops=128.0, peak_fp16_tflops=16.0,
            peak_power_w=45.0, static_power_w=5.0, area_mm2=64.0, node_nm=16,
            max_temp_c=125, radiation_krad=0.0, safety="ASIL-B",
            cost_usd_est=145.0, external_dependency=0.65, tile_count=1000,
            description="Kelas kendaraan otonom dan robot humanoid.",
        ),
        Chiplet(
            id="ai-core-s16", name="AI Core S16 (16x16 systolic)", kind="ai_compute",
            array=(16, 16), peak_int8_tops=512.0, peak_fp16_tflops=64.0,
            peak_power_w=120.0, static_power_w=12.0, area_mm2=144.0, node_nm=7,
            max_temp_c=110, radiation_krad=0.0, safety="ASIL-B",
            cost_usd_est=620.0, external_dependency=0.92, tile_count=1000,
            description="Target lanjut Terafab Fase 3; saat ini bergantung foundry eksternal.",
        ),
        Chiplet(
            id="vision-dsp-v2", name="Vision DSP V2", kind="vision_dsp",
            array=(4, 8), peak_int8_tops=48.0, peak_fp16_tflops=6.0,
            peak_power_w=18.0, static_power_w=2.5, area_mm2=30.0, node_nm=22,
            max_temp_c=125, radiation_krad=0.0, safety="ASIL-B",
            cost_usd_est=55.0, external_dependency=0.5, tile_count=750,
            description="Inferensi kamera/lidar, pipeline vision deterministik.",
        ),
        Chiplet(
            id="safety-mcu-lockstep", name="Safety MCU Lockstep", kind="safety_mcu",
            array=(1, 1), peak_int8_tops=0.5, peak_fp16_tflops=0.05,
            peak_power_w=3.0, static_power_w=0.8, area_mm2=12.0, node_nm=40,
            max_temp_c=125, radiation_krad=0.0, safety="ASIL-D",
            cost_usd_est=18.0, external_dependency=0.3, tops_basis="CPU scalar (bukan systolic)",
            description="CPU lockstep redundan untuk fungsi keselamatan ASIL-D, 40nm mandiri.",
        ),
        Chiplet(
            id="radhard-cpu-r1", name="Rad-Hard CPU R1", kind="radhard_cpu",
            array=(2, 4), peak_int8_tops=12.0, peak_fp16_tflops=1.5,
            peak_power_w=10.0, static_power_w=2.0, area_mm2=36.0, node_nm=28,
            max_temp_c=125, radiation_krad=100.0, safety="space-grade",
            cost_usd_est=420.0, external_dependency=0.55, tops_basis="CPU scalar (bukan systolic)",
            description="Toleran radiasi 100 krad, SOI 28nm, untuk satelit orbit rendah-menengah.",
        ),
        Chiplet(
            id="radhard-ai-r1", name="Rad-Hard AI R1 (4x4 systolic)", kind="radhard_cpu",
            array=(4, 4), peak_int8_tops=28.0, peak_fp16_tflops=3.5,
            peak_power_w=16.0, static_power_w=3.0, area_mm2=49.0, node_nm=28,
            max_temp_c=125, radiation_krad=100.0, safety="space-grade",
            cost_usd_est=510.0, external_dependency=0.6, tile_count=875,
            description="Akselerator AI toleran radiasi dengan ECC penuh dan TMR pada jalur kendali.",
        ),
        Chiplet(
            id="sensor-hub-h1", name="Sensor Hub H1", kind="sensor_hub",
            array=(2, 2), peak_int8_tops=0.5, peak_fp16_tflops=0.06,
            peak_power_w=4.0, static_power_w=1.0, area_mm2=16.0, node_nm=40,
            max_temp_c=125, radiation_krad=0.0, safety="ASIL-B",
            cost_usd_est=22.0, external_dependency=0.35, tops_basis="DSP scalar (bukan systolic)",
            description="Fusi IMU/kamera/ultrasonik, selalu aktif daya rendah.",
        ),
    ]
}

MEMORIES: dict[str, MemoryOption] = {
    m.id: m
    for m in [
        MemoryOption(
            id="sram-onchip-4mb", name="SRAM On-Chip 4MB", kind="sram_onchip",
            capacity_gb=0.004, bandwidth_gbps=2000.0, power_w=1.5,
            cost_usd_est=6.0, requires_package=(), external_dependency=0.35,
        ),
        MemoryOption(
            id="lpddr5-16gb", name="LPDDR5 16GB", kind="lpddr",
            capacity_gb=16.0, bandwidth_gbps=205.0, power_w=8.0,
            cost_usd_est=85.0, requires_package=(), external_dependency=0.78,
        ),
        MemoryOption(
            id="lpddr5-32gb", name="LPDDR5 32GB (2 kanal)", kind="lpddr",
            capacity_gb=32.0, bandwidth_gbps=410.0, power_w=14.0,
            cost_usd_est=155.0, requires_package=(), external_dependency=0.78,
        ),
        MemoryOption(
            id="hbm3-16gb", name="HBM3 16GB stack", kind="hbm",
            capacity_gb=16.0, bandwidth_gbps=819.0, power_w=22.0,
            cost_usd_est=380.0, requires_package=("interposer-2.5d", "stack-3d"),
            external_dependency=0.95, stack_height_mm=0.7,
        ),
        MemoryOption(
            id="hbm3e-24gb", name="HBM3E 24GB stack", kind="hbm",
            capacity_gb=24.0, bandwidth_gbps=1229.0, power_w=28.0,
            cost_usd_est=560.0, requires_package=("interposer-2.5d", "stack-3d"),
            external_dependency=0.97, stack_height_mm=0.8,
        ),
        MemoryOption(
            id="sram-lpddr-rad", name="SRAM Rad-Tolerant + LPDDR 8GB", kind="lpddr",
            capacity_gb=8.0, bandwidth_gbps=160.0, power_w=7.0,
            cost_usd_est=210.0, requires_package=("keramik-hermetis-space", "bga-otomotif", "fanout-sip"),
            external_dependency=0.65, radiation_krad=100.0,
        ),
    ]
}

PACKAGES: dict[str, PackageOption] = {
    p.id: p
    for p in [
        PackageOption(
            id="qfn-sederhana", name="QFN Sederhana", kind="qfn",
            thermal_resistance_c_per_w=1.45, interconnect_bandwidth_gbps=120.0,
            max_power_w=25.0, cost_usd_est=4.0, external_dependency=0.2,
            description="Termurah dan paling mandiri, tanpa HBM, termal terbatas.",
        ),
        PackageOption(
            id="bga-otomotif", name="BGA Otomotif", kind="bga",
            thermal_resistance_c_per_w=0.8, interconnect_bandwidth_gbps=300.0,
            max_power_w=60.0, cost_usd_est=12.0, external_dependency=0.4,
            description="Kelas otomotif/industri, LPDDR, rentang suhu lebar.",
        ),
        PackageOption(
            id="fanout-sip", name="Fan-Out SiP", kind="fanout_sip",
            thermal_resistance_c_per_w=0.62, interconnect_bandwidth_gbps=450.0,
            max_power_w=80.0, cost_usd_est=28.0, external_dependency=0.55,
            description="Sensor+prosesor+memori dalam satu paket tipis.",
        ),
        PackageOption(
            id="interposer-2.5d", name="Interposer Silikon 2.5D (cold plate)", kind="interposer_2_5d",
            thermal_resistance_c_per_w=0.30, interconnect_bandwidth_gbps=4000.0,
            max_power_w=220.0, cost_usd_est=180.0, external_dependency=0.85,
            description="Chiplet + HBM di atas interposer dengan cold plate; syarat bandwidth kendaraan otonom. Rth 0.30 C/W mensyaratkan cold plate aktif.",
        ),
        PackageOption(
            id="keramik-hermetis-space", name="Keramik Hermetis Space", kind="bga",
            thermal_resistance_c_per_w=0.7, interconnect_bandwidth_gbps=300.0,
            max_power_w=40.0, cost_usd_est=95.0, external_dependency=0.8, space_rated=True,
            description="Hermetis untuk satelit; pendinginan radiatif di vakum (bukan konveksi).",
        ),
        PackageOption(
            id="stack-3d", name="Stack 3D (TSV)", kind="stack_3d",
            thermal_resistance_c_per_w=0.95, interconnect_bandwidth_gbps=6000.0,
            max_power_w=150.0, cost_usd_est=260.0, external_dependency=0.9,
            description="Kepadatan tertinggi, risiko termal dan yield paling tinggi.",
        ),
    ]
}

WORKLOADS: dict[str, Workload] = {
    w.id: w
    for w in [
        Workload(
            id="av-persepsi-l4", name="Kendaraan Otonom L4 — Persepsi & Perencanaan",
            domain="kendaraan_otonom",
            ops_per_task=2.4e12, bytes_per_task=1.5e10, memory_footprint_gb=14.0,
            latency_target_ms=50.0, throughput_target_per_s=20.0,
            power_budget_w=150.0, ambient_c=65.0, temp_min_c=-40, temp_max_c=105,
            radiation_krad_required=0.0, safety_required="ASIL-D",
            redundancy_required=True,
            description="Fusion kamera/lidar/radar 20 fps, latensi persepsi <50 ms, redundansi ganda.",
        ),
        Workload(
            id="av-parkir", name="Kendaraan Otonom — Parkir & Jalan Pelan",
            domain="kendaraan_otonom",
            ops_per_task=3.0e11, bytes_per_task=6.2e9, memory_footprint_gb=6.0,
            latency_target_ms=100.0, throughput_target_per_s=10.0,
            power_budget_w=60.0, ambient_c=55.0, temp_min_c=-40, temp_max_c=105,
            radiation_krad_required=0.0, safety_required="ASIL-D",
            redundancy_required=False,
            description="Parkir otomatis daya rendah, cukup BGA + LPDDR.",
        ),
        Workload(
            id="robot-amr", name="Robot AMR Gudang",
            domain="robot",
            ops_per_task=4.5e11, bytes_per_task=5.2e9, memory_footprint_gb=5.0,
            latency_target_ms=33.0, throughput_target_per_s=30.0,
            power_budget_w=45.0, ambient_c=35.0, temp_min_c=-10, temp_max_c=85,
            radiation_krad_required=0.0, safety_required="ASIL-B",
            redundancy_required=False,
            description="Navigasi otonom gudang 30 fps, SLAM + hindari rintangan.",
        ),
        Workload(
            id="robot-humanoid", name="Robot Humanoid — Kontrol & Persepsi",
            domain="robot",
            ops_per_task=9.0e11, bytes_per_task=9.5e9, memory_footprint_gb=9.0,
            latency_target_ms=20.0, throughput_target_per_s=50.0,
            power_budget_w=80.0, ambient_c=40.0, temp_min_c=-10, temp_max_c=85,
            radiation_krad_required=0.0, safety_required="ASIL-B",
            redundancy_required=True,
            description="Loop kontrol 50 Hz, persepsi tubuh penuh, redundansi sensor.",
        ),
        Workload(
            id="satelit-leo", name="Satelit LEO — AI Onboard Citra",
            domain="satelit",
            ops_per_task=6.0e11, bytes_per_task=4.2e9, memory_footprint_gb=4.0,
            latency_target_ms=500.0, throughput_target_per_s=2.0,
            power_budget_w=35.0, ambient_c=25.0, temp_min_c=-55, temp_max_c=85,
            radiation_krad_required=50.0, safety_required="space-grade",
            redundancy_required=True,
            description="Klasifikasi citra bumi di orbit, daya dari panel surya, radiasi 50 krad.",
        ),
        Workload(
            id="satelit-edge", name="Satelit Edge — Pemrosesan Sinyal",
            domain="satelit",
            ops_per_task=2.0e11, bytes_per_task=3.1e9, memory_footprint_gb=3.0,
            latency_target_ms=200.0, throughput_target_per_s=5.0,
            power_budget_w=20.0, ambient_c=20.0, temp_min_c=-55, temp_max_c=85,
            radiation_krad_required=30.0, safety_required="space-grade",
            redundancy_required=False,
            description="Pemrosesan sinyal payload daya sangat rendah.",
        ),
    ]
}

# Biaya wafer 300mm per node (USD, estimasi perencanaan kasar)
WAFER_COST_USD: dict[int, float] = {40: 2200.0, 28: 3200.0, 22: 4800.0, 16: 9000.0, 7: 22000.0}
DEFECT_DENSITY_PER_CM2: dict[int, float] = {40: 0.05, 28: 0.08, 22: 0.11, 16: 0.16, 7: 0.30}
