# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
"""Analisis ketergantungan pemasok & risiko rantai pasok Terafab.

Tujuan: peta titik single-source, lalu mitigasi konkret per komponen
(dual-source, stok penyangga, pilot internal, substitusi node).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SupplierItem:
    component: str
    category: str
    source: str  # internal | eksternal | campuran
    suppliers_count: int
    lead_time_weeks: int
    substitutability: float  # 0 sulit .. 1 mudah diganti
    external_dependency: float
    phase_internal: int | None  # fase saat diharapkan internal, None = tetap eksternal


SUPPLIERS: list[SupplierItem] = [
    SupplierItem("Scanner EUV (<10nm)", "litho", "eksternal", 1, 120, 0.05, 1.0, None),
    SupplierItem("Scanner 193i (28nm+)", "litho", "campuran", 2, 52, 0.4, 0.7, 1),
    SupplierItem("Wafer silikon 300mm", "material", "eksternal", 3, 16, 0.6, 0.6, 2),
    SupplierItem("HBM3 stack", "memory", "eksternal", 2, 26, 0.15, 0.95, 3),
    SupplierItem("LPDDR5", "memory", "eksternal", 3, 12, 0.65, 0.75, None),
    SupplierItem("Interposer silikon", "packaging", "campuran", 2, 20, 0.35, 0.8, 2),
    SupplierItem("Substrat ABF/BT", "packaging", "eksternal", 2, 14, 0.4, 0.7, 2),
    SupplierItem("Bahan kimia fab (etch/depo)", "material", "eksternal", 4, 8, 0.7, 0.55, 1),
    SupplierItem("Tools etch/depo lokal rakit", "fab_tool", "campuran", 3, 30, 0.45, 0.55, 1),
    SupplierItem("IP core PCIe/NoC", "ip", "eksternal", 1, 8, 0.3, 0.65, 2),
    SupplierItem("Tools EDA (synthesis/P&R)", "eda", "eksternal", 2, 4, 0.25, 0.8, None),
    SupplierItem("ATE tester & handler", "test", "eksternal", 2, 24, 0.35, 0.6, 1),
    SupplierItem("Sensor MEMS (IMU/kamera)", "sensor", "eksternal", 3, 10, 0.6, 0.6, 2),
    SupplierItem("Sel surya & baterai satelit", "space", "eksternal", 2, 40, 0.3, 0.75, None),
    SupplierItem("Desain chiplet & firmware", "internal", "internal", 1, 0, 1.0, 0.1, 0),
    SupplierItem("Pengujian akhir & burn-in", "test", "internal", 1, 0, 0.9, 0.2, 1),
]


def risk_score(item: SupplierItem) -> float:
    """0 (rendah) .. 100 (kritis)."""
    concentration = 40.0 if item.suppliers_count == 1 else (22.0 if item.suppliers_count == 2 else 10.0)
    lead = min(item.lead_time_weeks / 120.0, 1.0) * 25.0
    subst = (1.0 - item.substitutability) * 20.0
    dep = item.external_dependency * 15.0
    return round(min(100.0, concentration + lead + subst + dep), 1)


def _mitigation(item: SupplierItem) -> str:
    if item.source == "internal":
        return "Pertahankan internal; dokumentasikan proses agar tidak single-person."
    if item.suppliers_count == 1:
        base = "DUAL-SOURCE wajib: kualifikasi pemasok kedua + buffer stock kritis."
    elif item.lead_time_weeks >= 40:
        base = "Buffer stock 6-12 bulan + kontrak kapasitas jangka panjang."
    else:
        base = "Kualifikasi dua pemasok + safety stock 3 bulan."
    if item.phase_internal is not None:
        base += f" Jalur internalisasi Fase {item.phase_internal}."
    else:
        base += " Tetap eksternal terkelola (tidak realistis internalisasi penuh)."
    return base


def assess() -> list[dict]:
    rows = []
    for item in SUPPLIERS:
        rows.append({
            "component": item.component,
            "category": item.category,
            "source": item.source,
            "suppliers_count": item.suppliers_count,
            "lead_time_weeks": item.lead_time_weeks,
            "external_dependency": item.external_dependency,
            "risk_score": risk_score(item),
            "risk_level": "kritis" if risk_score(item) >= 70 else ("tinggi" if risk_score(item) >= 50 else ("sedang" if risk_score(item) >= 35 else "rendah")),
            "mitigation": _mitigation(item),
        })
    rows.sort(key=lambda r: r["risk_score"], reverse=True)
    return rows


def summary() -> dict:
    rows = assess()
    avg_dep = sum(r["external_dependency"] for r in rows) / len(rows)
    critical = [r for r in rows if r["risk_score"] >= 70]
    return {
        "items": len(rows),
        "avg_external_dependency": round(avg_dep, 3),
        "critical_count": len(critical),
        "critical_components": [r["component"] for r in critical],
        "top_risks": rows[:5],
    }
