# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
"""CLI chip-meta-ai.

Contoh:
  python -m chipmeta catalog
  python -m chipmeta simulate --workload av-persepsi-l4 --chiplet ai-core-s8 --memory hbm3-16gb --package interposer-2.5d --safety-mcu
  python -m chipmeta optimize --workload satelit-leo --top 5
  python -m chipmeta terafab --demand 10000 --chiplet ai-core-s8 --phase 2
  python -m chipmeta supply
  python -m chipmeta security
  python -m chipmeta rtl --size 8 --out rtl/
  python -m chipmeta report --workload robot-humanoid --out output/report-robot.md
  python -m chipmeta verify
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .catalog import CHIPLETS, MEMORIES, PACKAGES, WORKLOADS
from .manufacturing import build_bom, lot_traveler, render_manufacturing_doc, sbom, test_plan
from .optimizer import optimize, sensitivity_sweep
from .report import workload_report
from .rtl import generate_all
from .security import DEFAULT_SECURE_CONFIG, HardwareFirewall, audit_config, release_allowed, score_audit
from .simulator import simulate
from .supplychain import assess, summary as supply_summary
from .terafab import plan_fab, roadmap
from .verify import run_checks


def _print_json(obj) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def _cmd_catalog(args) -> int:
    if args.json:
        _print_json({
            "chiplets": {k: vars(v) | {"array": list(v.array)} for k, v in CHIPLETS.items()},
            "memories": {k: vars(v) for k, v in MEMORIES.items()},
            "packages": {k: vars(v) for k, v in PACKAGES.items()},
            "workloads": {k: vars(v) for k, v in WORKLOADS.items()},
        })
        return 0
    print("CHIPLET AI")
    for c in CHIPLETS.values():
        print(f"  {c.id:22s} {c.name:28s} {c.array[0]}x{c.array[1]} {c.peak_int8_tops:6.0f} TOPS {c.peak_power_w:5.0f}W {c.node_nm}nm rad={c.radiation_krad:.0f}krad safety={c.safety}")
    print("\nMEMORI")
    for m in MEMORIES.values():
        print(f"  {m.id:22s} {m.capacity_gb:6.1f}GB {m.bandwidth_gbps:7.0f}GB/s {m.power_w:.0f}W pkg={m.requires_package or '-'}")
    print("\nPACKAGE")
    for p in PACKAGES.values():
        print(f"  {p.id:22s} Rth={p.thermal_resistance_c_per_w}C/W max={p.max_power_w}W ${p.cost_usd_est:.0f}")
    print("\nWORKLOAD")
    for w in WORKLOADS.values():
        print(f"  {w.id:20s} [{w.domain}] target {w.latency_target_ms:.0f}ms {w.power_budget_w:.0f}W rad={w.radiation_krad_required:.0f}krad {w.safety_required}")
    return 0


def _cmd_simulate(args) -> int:
    r = simulate(args.workload, args.chiplet, args.memory, args.package,
                 chiplet_count=args.count, memory_count=args.mem_count,
                 ambient_c=args.ambient, safety_mcu=args.safety_mcu)
    if args.json:
        _print_json(r.to_dict())
    else:
        print(f"{r.chiplet_id}x{r.chiplet_count} + {r.memory_id}x{r.memory_count} + {r.package_id}")
        print(f"  workload={r.workload_id} feasible={r.feasible}")
        print(f"  latensi={r.latency_ms:.2f}ms (komputasi {r.compute_ms:.2f} / memori {r.memory_ms:.2f}) throughput={r.throughput_per_s:.2f}/s")
        print(f"  efektif={r.effective_tops:.1f} TOPS dari puncak {r.peak_tops:.0f} (utilisasi {r.utilization*100:.0f}%, AI={r.arithmetic_intensity:.2f} op/B)")
        print(f"  daya={r.power_w:.1f}W junction={r.junction_c:.1f}C throttled={r.throttled} yield={r.estimated_yield*100:.1f}% biaya~${r.estimated_cost_usd:.0f}")
        for v in r.violations:
            print(f"  ! {v}")
    return 0 if r.feasible or args.json else 2


def _cmd_optimize(args) -> int:
    ranked = optimize(args.workload, top_n=args.top, max_power_w=args.max_power,
                      max_cost_usd=args.max_cost, prefer_mandiri=args.mandiri)
    if args.json:
        _print_json([{"score": c.score, "external_dependency": c.external_dependency,
                      "notes": c.notes, **c.result.to_dict()} for c in ranked])
    else:
        if not ranked:
            print("Tidak ada konfigurasi layak untuk batasan tersebut.")
            return 2
        for i, c in enumerate(ranked, 1):
            r = c.result
            print(f"#{i} skor={c.score:.1f} dep={c.external_dependency:.2f} {r.chiplet_id}x{r.chiplet_count} + {r.memory_id}x{r.memory_count} + {r.package_id}")
            print(f"    latensi {r.latency_ms:.1f}ms daya {r.power_w:.1f}W biaya ${r.estimated_cost_usd:.0f} yield {r.estimated_yield*100:.1f}% Tj {r.junction_c:.0f}C")
            for n in c.notes:
                print(f"    - {n}")
    return 0 if ranked else 2


def _cmd_terafab(args) -> int:
    chip = CHIPLETS[args.chiplet]
    plan = plan_fab(args.demand, chip.area_mm2, chip.node_nm, phase=args.phase,
                    wafers_per_month_capacity=args.capacity)
    if args.json:
        _print_json(plan)
    else:
        print(f"Terafab Fase {args.phase} — {chip.name} ({chip.node_nm}nm)")
        print(f"  demand={args.demand} dies/wafer(kotor)={plan['dies_per_wafer_gross']} yield total={plan['overall_yield_pct']}%")
        print(f"  wafer dibutuhkan={plan['wafers_needed']} (~{plan['months_at_capacity']} bulan @ {plan['capacity_wafers_per_month']}/bln)")
        print(f"  bottleneck={plan['bottleneck_step']} siklus~{plan['cycle_days_est']} hari")
        print(f"  kemandirian={plan['independence_score']:.2f} masih eksternal: {', '.join(plan['external_steps_remaining']) or 'tidak ada'}")
        print(f"  rekomendasi: {plan['recommendation']}")
    return 0


def _cmd_roadmap(args) -> int:
    if args.json:
        _print_json(roadmap())
    else:
        for p in roadmap():
            print(f"{p['name']}")
            print(f"  node={p['node_nm']} | kemasan={p['packaging']} | internal: {p['internal']}")
            print(f"  kemandirian={p['independence_score']:.2f} | {p['goal']}")
    return 0


def _cmd_supply(args) -> int:
    if args.json:
        _print_json({"summary": supply_summary(), "items": assess()})
    else:
        s = supply_summary()
        print(f"Komponen={s['items']} rata-rata dep. eksternal={s['avg_external_dependency']:.2f} kritis={s['critical_count']}")
        for r in assess()[:10]:
            print(f"  [{r['risk_level']:6s} {r['risk_score']:5.1f}] {r['component']} — {r['mitigation']}")
    return 0


def _cmd_security(args) -> int:
    config = dict(DEFAULT_SECURE_CONFIG)
    if getattr(args, "config", None):
        try:
            loaded = json.loads(Path(args.config).read_text(encoding="utf-8"))
        except Exception as e:
            print(f"error: tidak dapat membaca config {args.config}: {e}", file=sys.stderr)
            return 2
        if not isinstance(loaded, dict):
            print("error: config harus objek JSON", file=sys.stderr)
            return 2
        config = loaded
    # Probe dievaluasi terhadap ruleset nyata (DEFAULT_RULES bawaan; deployment
    # nyata meneruskan HardwareFirewall dari sistemnya sendiri).
    findings = audit_config(config, firewall=HardwareFirewall())
    gate = release_allowed(findings)
    if args.json:
        _print_json({"score": score_audit(findings), "release_allowed": gate, "findings": findings})
    else:
        print(f"Skor audit keamanan Terafab: {score_audit(findings)}/100 (informatif)")
        print(f"Gerbang rilis (semua critical+high lulus): {'BOLEH RILIS' if gate else 'DITAHAN (fail-closed)'}")
        for f in findings:
            print(f"  {'OK ' if f['ok'] else 'FAIL'} [{f['severity']}] {f['code']} {f['message']}")
        print("\nZona: internet | enterprise_it | engineering_eda | fab_ot | test_lab | telemetry_link | "
              "vendor_remote | vendor_bastion | mes_historian | ot_update_server | backup")
        print("Aturan kunci: internet->fab_ot DENY, vendor hanya via bastion, engineering_eda->fab_ot:443 ALLOW (mTLS), default DENY.")
    return 0 if gate else 1


def _cmd_rtl(args) -> int:
    files = generate_all(args.size, args.size, width=args.width)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for name, content in files.items():
        (out / name).write_text(content, encoding="utf-8")
        written.append(str(out / name))
    if getattr(args, "json", False):
        _print_json({"out_dir": str(out), "files": written, "size": args.size, "width": args.width})
    else:
        for p in written:
            print(f"  {p}")
    return 0


def _cmd_report(args) -> int:
    ranked = optimize(args.workload, top_n=5)
    text = workload_report(args.workload, ranked)
    if getattr(args, "json", False):
        if args.out:
            p = Path(args.out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
            _print_json({"workload": args.workload, "out": str(p), "bytes": len(text.encode("utf-8"))})
        else:
            _print_json({"workload": args.workload, "markdown": text})
        return 0
    if args.out:
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        print(f"Laporan ditulis: {p}")
    else:
        print(text)
    return 0


def _cmd_sensitivity(args) -> int:
    rows = sensitivity_sweep(args.workload)
    if args.json:
        _print_json(rows)
    else:
        print(f"Sapuan sensitivitas lalu lintas memori pada workload {args.workload} "
              f"(target {WORKLOADS[args.workload].latency_target_ms:.0f} ms):")
        for r in rows:
            if r["winner_chiplet"]:
                print(f"  {r['bytes_per_task_gb']:.0f} GB/task (AI {r['arithmetic_intensity']:.0f} op/B) -> "
                      f"{r['winner_chiplet']} + {r['winner_memory']} [{r['memory_kind']}] latensi {r['latency_ms']:.1f} ms")
            else:
                print(f"  {r['bytes_per_task_gb']:.0f} GB/task (AI {r['arithmetic_intensity']:.0f} op/B) -> TIDAK ADA konfigurasi layak")
    return 0


def _cmd_manufacturing(args) -> int:
    provided = [args.chiplet, args.memory, args.package]
    if any(provided) and not all(provided):
        print("error: --chiplet/--memory/--package harus diberikan sekaligus, atau biarkan optimizer memilih", file=sys.stderr)
        return 2
    if args.json:
        _print_json({
            "bom": build_bom(args.workload, args.phase, args.chiplet, args.memory, args.package),
            "traveler": lot_traveler(args.chiplet or build_bom(args.workload, args.phase)["config"]["chiplet"],
                                     args.phase, args.demand),
            "test_plan": test_plan(args.workload, args.chiplet, args.memory, args.package),
            "sbom": sbom(),
        })
        return 0
    text = render_manufacturing_doc(args.workload, args.phase, args.demand,
                                    args.chiplet, args.memory, args.package)
    if args.out:
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        print(f"Paket manufaktur ditulis: {p}")
    else:
        print(text)
    return 0


def _cmd_verify(args) -> int:
    score, checks = run_checks()
    if args.json:
        _print_json({"score": score, "checks": checks})
    else:
        for c in checks:
            print(f"  {'OK ' if c['ok'] else 'FAIL'} {c['name']} {c['detail']}")
        print(f"\nSkor verifikasi: {score}/100 ({sum(c['ok'] for c in checks)}/{len(checks)} cek lolos)")
    return 0 if score == 100.0 else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="chipmeta", description="chip-meta-ai: Terafab chip AI + memori + pengemasan mandiri")
    p.add_argument("--version", action="version", version=f"chip-meta-ai {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    def add(name, fn):
        sp = sub.add_parser(name)
        sp.add_argument("--json", action="store_true")
        sp.set_defaults(func=fn)
        return sp

    add("catalog", _cmd_catalog)

    sp = add("simulate", _cmd_simulate)
    sp.add_argument("--workload", required=True, choices=sorted(WORKLOADS))
    sp.add_argument("--chiplet", required=True, choices=sorted(CHIPLETS))
    sp.add_argument("--memory", required=True, choices=sorted(MEMORIES))
    sp.add_argument("--package", required=True, choices=sorted(PACKAGES))
    sp.add_argument("--count", type=int, default=1)
    sp.add_argument("--mem-count", type=int, default=1)
    sp.add_argument("--ambient", type=float, default=None)
    sp.add_argument("--safety-mcu", action="store_true")

    sp = add("optimize", _cmd_optimize)
    sp.add_argument("--workload", required=True, choices=sorted(WORKLOADS))
    sp.add_argument("--top", type=int, default=5)
    sp.add_argument("--max-power", type=float, default=None)
    sp.add_argument("--max-cost", type=float, default=None)
    sp.add_argument("--mandiri", action="store_true", help="prioritas kemandirian (dep. eksternal rendah)")

    sp = add("terafab", _cmd_terafab)
    sp.add_argument("--demand", type=int, default=10000)
    sp.add_argument("--chiplet", default="ai-core-s8", choices=sorted(CHIPLETS))
    sp.add_argument("--phase", type=int, default=2, choices=[0, 1, 2, 3, 4])
    sp.add_argument("--capacity", type=int, default=1000)

    sp = add("sensitivity", _cmd_sensitivity)
    sp.add_argument("--workload", default="av-persepsi-l4", choices=sorted(WORKLOADS))
    add("roadmap", _cmd_roadmap)
    add("supply", _cmd_supply)
    sp = add("security", _cmd_security)
    sp.add_argument("--config", default=None, help="path JSON konfigurasi keamanan deployment nyata (default: konfigurasi aman bawaan)")
    add("verify", _cmd_verify)

    sp = sub.add_parser("rtl", help="hasilkan RTL Verilog")
    sp.add_argument("--json", action="store_true")
    sp.add_argument("--size", type=int, default=4)
    sp.add_argument("--width", type=int, default=8)
    sp.add_argument("--out", default="rtl")
    sp.set_defaults(func=_cmd_rtl)

    sp = sub.add_parser("report", help="buat laporan Markdown")
    sp.add_argument("--json", action="store_true")
    sp.add_argument("--workload", required=True, choices=sorted(WORKLOADS))
    sp.add_argument("--out", default=None)
    sp.set_defaults(func=_cmd_report)

    sp = sub.add_parser("manufacturing", help="paket manufaktur: BOM + lot traveler + test plan + SBOM")
    sp.add_argument("--json", action="store_true")
    sp.add_argument("--workload", required=True, choices=sorted(WORKLOADS))
    sp.add_argument("--chiplet", default=None, choices=sorted(CHIPLETS),
                    help="default: chiplet konfigurasi optimizer terbaik workload")
    sp.add_argument("--memory", default=None, choices=sorted(MEMORIES))
    sp.add_argument("--package", default=None, choices=sorted(PACKAGES))
    sp.add_argument("--phase", type=int, default=2, choices=[0, 1, 2, 3, 4])
    sp.add_argument("--demand", type=int, default=10000)
    sp.add_argument("--out", default=None)
    sp.set_defaults(func=_cmd_manufacturing)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
