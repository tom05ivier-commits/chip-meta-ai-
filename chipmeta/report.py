# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
"""Generator laporan Markdown untuk konfigurasi Terafab."""
from __future__ import annotations

from . import __version__
from .catalog import WORKLOADS
from .optimizer import ScoredConfig
from .terafab import plan_fab, roadmap
from .supplychain import summary as supply_summary


def workload_report(workload_id: str, ranked: list[ScoredConfig]) -> str:
    wl = WORKLOADS[workload_id]
    lines = [
        f"# chip-meta-ai — Laporan {wl.name}",
        "",
        f"Dihasilkan oleh chip-meta-ai v{__version__} "
        f"(`python3 -m chipmeta report --workload {wl.id}`). Manifest regenerasi: `output/GENERATION_MANIFEST.md`.",
        "",
        f"Domain: **{wl.domain}** · {wl.description}",
        "",
        "| Parameter | Nilai |",
        "|---|---|",
        f"| Operasi/task | {wl.ops_per_task:.3g} |",
        f"| Lalu lintas memori/task | {wl.bytes_per_task/1e9:.2f} GB |",
        f"| Jejak memori model | {wl.memory_footprint_gb:.1f} GB |",
        f"| Target latensi | {wl.latency_target_ms:.0f} ms |",
        f"| Target throughput | {wl.throughput_target_per_s}/s |",
        f"| Anggaran daya | {wl.power_budget_w:.0f} W |",
        f"| Rentang suhu | {wl.temp_min_c}..{wl.temp_max_c} °C |",
        f"| Radiasi wajib | {wl.radiation_krad_required:.0f} krad |",
        f"| Keselamatan wajib | {wl.safety_required} |",
        "",
        "## Ranking konfigurasi layak (skor 0-100)",
        "",
        "| # | Skor | Chiplet | Memori | Package | Latensi ms | Daya W | Biaya $ | Yield % | Dep. ekst. |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for i, c in enumerate(ranked, 1):
        r = c.result
        lines.append(
            f"| {i} | {c.score:.1f} | {r.chiplet_id}x{r.chiplet_count} | {r.memory_id}x{r.memory_count} "
            f"| {r.package_id} | {r.latency_ms:.1f} | {r.power_w:.1f} | {r.estimated_cost_usd:.0f} "
            f"| {r.estimated_yield*100:.1f} | {c.external_dependency:.2f} |"
        )
    lines += ["", "Catatan per konfigurasi:"]
    for i, c in enumerate(ranked, 1):
        for n in c.notes:
            lines.append(f"- #{i} {c.result.chiplet_id}: {n}")
    if not ranked:
        lines.append("- Tidak ada konfigurasi layak; longgarkan anggaran daya/latensi atau tambah chiplet.")
    lines += _fab_section(workload_id, ranked)
    lines += _supply_section()
    lines += [
        "",
        "> Estimasi analitik tingkat sistem (roofline). Verifikasi silicon, "
        "PDK foundry, dan pengujian fisik tetap diperlukan sebelum produksi.",
        "",
    ]
    return "\n".join(lines)


def _fab_section(workload_id: str, ranked: list[ScoredConfig]) -> list[str]:
    if not ranked:
        return []
    top = ranked[0].result
    from .catalog import CHIPLETS
    chip = CHIPLETS[top.chiplet_id]
    plan = plan_fab(demand_units=10000, area_mm2=chip.area_mm2, node_nm=chip.node_nm, phase=2)
    lines = [
        "",
        "## Rencana Terafab untuk konfigurasi teratas (10.000 unit, Fase 2)",
        "",
        f"- Chiplet: {chip.name} ({chip.node_nm}nm, {chip.area_mm2:.0f}mm²)",
        f"- Yield keseluruhan estimasi: {plan['overall_yield_pct']}% (die {plan['die_yield_pct']}% × proses {plan['process_yield_pct']}%)",
        f"- Wafer dibutuhkan: {plan['wafers_needed']} (>= {plan['good_dies_per_wafer']} dies baik/wafer)",
        f"- Bottleneck: {plan['bottleneck_step']} ({plan['bottleneck_tool_hours']} tool-hours)",
        f"- Waktu siklus kasar: {plan['cycle_days_est']} hari",
        f"- Skor kemandirian Fase 2: {plan['independence_score']:.2f} · masih eksternal: {', '.join(plan['external_steps_remaining']) or 'tidak ada'}",
        "",
        "Roadmap ringkas:",
    ]
    for p in roadmap():
        lines.append(f"- {p['name']}: {p['node_nm']}, {p['packaging']}, kemandirian {p['independence_score']:.2f} — {p['goal']}")
    return lines


def _supply_section() -> list[str]:
    s = supply_summary()
    lines = [
        "",
        "## Risiko rantai pasok",
        "",
        f"- Komponen dipetakan: {s['items']} · rata-rata dependensi eksternal {s['avg_external_dependency']:.2f}",
        f"- Kritis (skor ≥70): {s['critical_count']} — {', '.join(s['critical_components']) or '-'}",
        "",
        "| Komponen | Risiko | Mitigasi |",
        "|---|---|---|",
    ]
    for r in s["top_risks"]:
        lines.append(f"| {r['component']} | {r['risk_score']:.0f} ({r['risk_level']}) | {r['mitigation']} |")
    return lines
