#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = [
#   "matplotlib>=3.9.0",
#   "numpy>=1.26.0",
# ]
# ///
"""Parse OpenFOAM solver logs & postProcessing/ monitors and render PNG diagnostic plots."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "matplotlib"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

RE_TIME = re.compile(r"^Time\s*=\s*([0-9eE.+\-]+)")
RE_RESIDUAL = re.compile(
    r"Solving for ([A-Za-z0-9_.]+),\s+Initial residual\s*=\s*([0-9eE.+\-]+)"
)


def parse_solver_log(log_path: Path) -> dict[str, tuple[list[float], list[float]]]:
    series: dict[str, tuple[list[float], list[float]]] = defaultdict(lambda: ([], []))
    cur_t: float | None = None
    seen_in_step: set[str] = set()

    for line in log_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        m_t = RE_TIME.match(line.strip())
        if m_t:
            cur_t = float(m_t.group(1))
            seen_in_step.clear()
            continue
        m_r = RE_RESIDUAL.search(line)
        if m_r and cur_t is not None:
            field = m_r.group(1)
            val = float(m_r.group(2))
            if field not in seen_in_step and val > 0:
                series[field][0].append(cur_t)
                series[field][1].append(val)
                seen_in_step.add(field)
    return dict(series)


def plot_residuals(series: dict[str, tuple[list[float], list[float]]], out_png: Path, title: str) -> dict:
    fig, ax = plt.subplots(figsize=(10, 5.5), dpi=140, facecolor="#0f172a")
    ax.set_facecolor("#1e293b")
    colors = ["#38bdf8", "#f59e0b", "#34d399", "#f472b6", "#a78bfa", "#fb7185", "#facc15"]
    summary = {}

    for idx, (field, (ts, vals)) in enumerate(sorted(series.items())):
        ax.semilogy(ts, vals, label=field, color=colors[idx % len(colors)], linewidth=1.6)
        summary[field] = {
            "count": len(vals),
            "initial": vals[0],
            "final": vals[-1],
            "min": min(vals),
        }

    ax.axhline(1e-4, color="#94a3b8", linestyle="--", linewidth=0.9, label="1e-4 target")
    ax.set_title(title, color="#f8fafc", fontsize=12, fontweight="bold")
    ax.set_xlabel("Iteration / Time", color="#cbd5e1")
    ax.set_ylabel("Initial Residual (log scale)", color="#cbd5e1")
    ax.grid(True, which="both", color="#334155", linestyle=":", linewidth=0.6)
    ax.tick_params(colors="#94a3b8")
    for sp in ax.spines.values():
        sp.set_color("#475569")
    ax.legend(facecolor="#0f172a", edgecolor="#475569", labelcolor="#f8fafc", fontsize=9)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)
    return summary


def parse_dat_file(dat_path: Path) -> tuple[list[str], np.ndarray] | None:
    headers: list[str] = []
    rows: list[list[float]] = []
    for raw in dat_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            cand = line.lstrip("#").strip().split()
            if len(cand) >= 2 and cand[0].lower() == "time":
                headers = cand
            continue
        # Strip parentheses from vector values
        cleaned = line.replace("(", " ").replace(")", " ")
        try:
            vals = [float(x) for x in cleaned.split()]
            if len(vals) >= 2:
                rows.append(vals)
        except ValueError:
            continue
    if not rows:
        return None
    ncols = min(len(r) for r in rows)
    arr = np.array([r[:ncols] for r in rows], dtype=float)
    if not headers or len(headers) != ncols:
        headers = ["Time"] + [f"col{i}" for i in range(1, ncols)]
    return headers, arr


def plot_monitors(post_dir: Path, out_png: Path) -> dict:
    dat_files = sorted(post_dir.rglob("*.dat"))
    parsed: list[tuple[str, list[str], np.ndarray]] = []
    for df in dat_files:
        res = parse_dat_file(df)
        if res is not None:
            rel = str(df.relative_to(post_dir))
            parsed.append((rel, res[0], res[1]))

    if not parsed:
        return {}

    n = len(parsed)
    fig, axes = plt.subplots(n, 1, figsize=(10, max(3.6 * n, 4.5)), dpi=140, facecolor="#0f172a", squeeze=False)
    colors = ["#38bdf8", "#34d399", "#f59e0b", "#f472b6", "#a78bfa"]
    summary: dict[str, dict] = {}

    for idx, (label, headers, arr) in enumerate(parsed):
        ax = axes[idx, 0]
        ax.set_facecolor("#1e293b")
        t = arr[:, 0]
        tail_start = max(0, int(len(t) * 0.85))
        file_stats = {}

        # Plot up to first 4 non-time columns (prioritizing Cd/Cl/Cm if forceCoeffs)
        col_indices = list(range(1, min(arr.shape[1], 5)))
        if any(h in {"Cd", "Cl", "Cm"} for h in headers):
            col_indices = [i for i, h in enumerate(headers) if h in {"Cd", "Cl", "Cm", "Cd(f)", "Cd(r)"}][:4]

        for c_idx, col in enumerate(col_indices):
            name = headers[col]
            y = arr[:, col]
            ax.plot(t, y, label=name, color=colors[c_idx % len(colors)], linewidth=1.6)
            tail = y[tail_start:]
            file_stats[name] = {
                "final": round(float(y[-1]), 6),
                "tail_mean": round(float(np.mean(tail)), 6),
                "tail_std": round(float(np.std(tail)), 6),
            }

        summary[label] = file_stats
        ax.set_title(label, color="#f8fafc", fontsize=10.5, fontweight="bold")
        ax.set_xlabel("Iteration / Time", color="#cbd5e1")
        ax.grid(True, color="#334155", linestyle=":", linewidth=0.6)
        ax.tick_params(colors="#94a3b8")
        for sp in ax.spines.values():
            sp.set_color("#475569")
        ax.legend(facecolor="#0f172a", edgecolor="#475569", labelcolor="#f8fafc", fontsize=8.5)

    plt.tight_layout()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Plot OpenFOAM solver residuals and postProcessing monitors.")
    parser.add_argument("--case", type=Path, required=True, help="OpenFOAM case directory")
    parser.add_argument("--log", type=Path, default=None, help="Solver log file (auto-detected if omitted)")
    parser.add_argument("--out-dir", type=Path, default=Path("cfd/plots"), help="Output directory for PNG plots")
    args = parser.parse_args()

    case = args.case.resolve()
    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    log_path = args.log
    if log_path is None:
        for cand_name in ("log.simpleFoam", "log.pimpleFoam", "log.buoyantSimpleFoam", "log.interFoam", "log.foamRun"):
            cand = case / cand_name
            if cand.exists():
                log_path = cand
                break

    report: dict = {"case": str(case), "plots": {}}

    if log_path and log_path.exists():
        series = parse_solver_log(log_path)
        if series:
            res_png = out_dir / f"{case.name}_residuals.png"
            report["residuals"] = plot_residuals(series, res_png, f"{case.name} — Solver Residuals ({log_path.name})")
            report["plots"]["residuals"] = str(res_png)
        else:
            report["residuals_warning"] = f"No residual lines found in {log_path}"

    post_dir = case / "postProcessing"
    if post_dir.exists():
        mon_png = out_dir / f"{case.name}_monitors.png"
        mon_stats = plot_monitors(post_dir, mon_png)
        if mon_stats:
            report["monitors"] = mon_stats
            report["plots"]["monitors"] = str(mon_png)

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
