#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = [
#   "build123d>=0.8.0",
#   "trimesh>=4.4.0",
#   "matplotlib>=3.9.0",
#   "Pillow>=10.0.0",
#   "numpy>=1.26.0",
# ]
# ///
"""Run, validate, export, and headlessly render a build123d CAD script.

The target script should define `build(params=None)` returning a build123d
Part, Solid, Compound, Sketch, or Shape (or assign a top-level `part` / `result`).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "matplotlib"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from build123d import (
    BuildPart,
    BuildSketch,
    Compound,
    ExportDXF,
    ExportSVG,
    Mesher,
    Shape,
    export_step,
    export_stl,
)


def parse_value(raw: str) -> Any:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def load_module(script_path: Path):
    spec = importlib.util.spec_from_file_location(script_path.stem, script_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load Python module from {script_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(script_path.parent))
    spec.loader.exec_module(mod)
    return mod


def unwrap_shape(obj: Any) -> Shape:
    if isinstance(obj, BuildPart):
        return obj.part
    if isinstance(obj, BuildSketch):
        return obj.sketch
    if isinstance(obj, Shape):
        return obj
    raise TypeError(f"Expected a build123d Shape/Part/Sketch, got {type(obj).__name__}")


def render_mesh_contact_sheet(
    mesh: trimesh.Trimesh,
    out_png: Path,
    title: str,
    bbox_size: tuple[float, float, float],
    volume_mm3: float | None,
) -> None:
    verts = np.asarray(mesh.vertices, dtype=float)
    faces = np.asarray(mesh.faces, dtype=int)
    if len(faces) == 0:
        raise RuntimeError("Mesh has zero faces; cannot render.")

    # Subsample faces only if extremely dense so matplotlib stays fast and sharp
    max_faces = 12000
    if len(faces) > max_faces:
        idx = np.linspace(0, len(faces) - 1, max_faces, dtype=int)
        faces_draw = faces[idx]
    else:
        faces_draw = faces

    tris = verts[faces_draw]
    v0, v1, v2 = tris[:, 0], tris[:, 1], tris[:, 2]
    normals = np.cross(v1 - v0, v2 - v0)
    norms = np.linalg.norm(normals, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1.0, norms)
    normals = normals / norms

    center = (verts.min(axis=0) + verts.max(axis=0)) / 2.0
    span = max(float(np.max(verts.max(axis=0) - verts.min(axis=0))), 1e-3)
    half = span * 0.62

    views = [
        ("ISOMETRIC", 28, -52),
        ("FRONT (-Y)", 0, -90),
        ("TOP (+Z)", 90, -90),
        ("RIGHT (+X)", 0, 0),
    ]

    fig = plt.figure(figsize=(12, 9.6), dpi=140, facecolor="#0f172a")
    vol_str = f"  |  Vol: {volume_mm3:,.1f} mm³" if volume_mm3 is not None else ""
    fig.suptitle(
        f"{title}   —   BBox: {bbox_size[0]:.2f} × {bbox_size[1]:.2f} × {bbox_size[2]:.2f} mm{vol_str}",
        color="#f8fafc",
        fontsize=12,
        fontweight="bold",
        y=0.97,
    )

    base_rgb = np.array([0.22, 0.72, 0.96])

    for i, (label, elev, azim) in enumerate(views, start=1):
        ax = fig.add_subplot(2, 2, i, projection="3d", facecolor="#1e293b")
        # Light direction relative to camera view
        el_r, az_r = math.radians(elev + 22), math.radians(azim + 28)
        light = np.array(
            [
                math.cos(el_r) * math.cos(az_r),
                math.cos(el_r) * math.sin(az_r),
                math.sin(el_r),
            ]
        )
        light /= np.linalg.norm(light)
        diffuse = np.clip(np.abs(normals @ light), 0.18, 1.0)
        shade = 0.25 + 0.75 * diffuse
        colors = np.clip(shade[:, None] * base_rgb[None, :], 0.0, 1.0)
        rgba = np.hstack([colors, np.ones((len(colors), 1))])

        poly = Poly3DCollection(tris, facecolors=rgba, edgecolors=(0.06, 0.12, 0.20, 0.18), linewidths=0.25)
        ax.add_collection3d(poly)
        ax.set_xlim(center[0] - half, center[0] + half)
        ax.set_ylim(center[1] - half, center[1] + half)
        ax.set_zlim(center[2] - half, center[2] + half)
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(elev=elev, azim=azim)
        ax.set_title(label, color="#38bdf8", fontsize=10.5, fontweight="bold", pad=6)
        ax.set_xlabel("X (mm)", color="#94a3b8", fontsize=8, labelpad=2)
        ax.set_ylabel("Y (mm)", color="#94a3b8", fontsize=8, labelpad=2)
        ax.set_zlabel("Z (mm)", color="#94a3b8", fontsize=8, labelpad=2)
        ax.tick_params(colors="#94a3b8", labelsize=7)
        for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
            axis.pane.set_facecolor((0.12, 0.16, 0.24, 0.5))
            axis.pane.set_edgecolor((0.25, 0.33, 0.45, 0.4))

    plt.tight_layout(rect=(0.0, 0.0, 1.0, 0.94))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, facecolor=fig.get_facecolor())
    plt.close(fig)


def render_2d_preview(shape: Shape, out_png: Path, title: str, bbox_size: tuple[float, float, float]) -> None:
    fig, ax = plt.subplots(figsize=(8, 6.5), dpi=150, facecolor="#0f172a")
    ax.set_facecolor("#1e293b")
    for edge in shape.edges():
        pts = [edge.position_at(t) for t in np.linspace(0.0, 1.0, 48)]
        xs = [p.X for p in pts]
        ys = [p.Y for p in pts]
        ax.plot(xs, ys, color="#38bdf8", linewidth=1.4)
    ax.set_aspect("equal", adjustable="datalim")
    ax.grid(True, color="#334155", linestyle="--", linewidth=0.5)
    ax.set_title(
        f"{title} (2D) — {bbox_size[0]:.2f} × {bbox_size[1]:.2f} mm",
        color="#f8fafc",
        fontsize=11,
        fontweight="bold",
    )
    ax.set_xlabel("X (mm)", color="#94a3b8")
    ax.set_ylabel("Y (mm)", color="#94a3b8")
    ax.tick_params(colors="#94a3b8")
    for spine in ax.spines.values():
        spine.set_color("#475569")
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build, validate, export, and render a build123d design script.")
    parser.add_argument("script", type=Path, help="Path to build123d Python script")
    parser.add_argument("--out-dir", type=Path, default=Path("exports"), help="Directory for exported CAD files")
    parser.add_argument("--render-dir", type=Path, default=Path("renders"), help="Directory for PNG renders")
    parser.add_argument("--name", type=str, default=None, help="Output base filename (defaults to script stem)")
    parser.add_argument("--formats", type=str, default="step,3mf,stl", help="Comma-separated formats: step,3mf,stl,dxf,svg")
    parser.add_argument("--param", action="append", default=[], help="Override PARAMS entry as key=value (repeatable)")
    parser.add_argument("--no-render", action="store_true", help="Skip rendering PNG preview")
    args = parser.parse_args()

    script_path = args.script.resolve()
    if not script_path.exists():
        print(f"Error: script not found: {script_path}", file=sys.stderr)
        return 1

    overrides: dict[str, Any] = {}
    for item in args.param:
        if "=" not in item:
            print(f"Error: --param must be key=value, got: {item}", file=sys.stderr)
            return 2
        k, v = item.split("=", 1)
        overrides[k.strip()] = parse_value(v.strip())

    mod = load_module(script_path)
    if hasattr(mod, "build") and callable(mod.build):
        raw_obj = mod.build(overrides or None)
    elif hasattr(mod, "part"):
        raw_obj = mod.part
    elif hasattr(mod, "result"):
        raw_obj = mod.result
    else:
        print("Error: script must define build(params=None), `part`, or `result`.", file=sys.stderr)
        return 1

    shape = unwrap_shape(raw_obj)
    solids = list(shape.solids())
    is_3d = len(solids) > 0
    bb = shape.bounding_box()
    bbox_size = (float(bb.size.X), float(bb.size.Y), float(bb.size.Z))
    base_name = args.name or script_path.stem

    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    formats = [f.strip().lower() for f in args.formats.split(",") if f.strip()]
    exported: dict[str, str] = {}

    if "step" in formats and is_3d:
        p = out_dir / f"{base_name}.step"
        export_step(shape, str(p))
        exported["step"] = str(p)

    stl_path: Path | None = None
    if "stl" in formats and is_3d:
        stl_path = out_dir / f"{base_name}.stl"
        export_stl(shape, str(stl_path))
        exported["stl"] = str(stl_path)

    if "3mf" in formats and is_3d:
        p = out_dir / f"{base_name}.3mf"
        mesher = Mesher()
        mesher.add_shape(shape)
        mesher.write(str(p))
        exported["3mf"] = str(p)

    if "dxf" in formats:
        p = out_dir / f"{base_name}.dxf"
        dxf = ExportDXF()
        dxf.add_shape(shape)
        dxf.write(str(p))
        exported["dxf"] = str(p)

    if "svg" in formats:
        p = out_dir / f"{base_name}.svg"
        svg = ExportSVG(scale=1)
        svg.add_shape(shape)
        svg.write(str(p))
        exported["svg"] = str(p)

    mesh_report: dict[str, Any] | None = None
    render_path: Path | None = None

    if is_3d:
        tmp_stl: Path | None = None
        if stl_path is None:
            tmp_file = tempfile.NamedTemporaryFile(suffix=".stl", delete=False)
            tmp_file.close()
            tmp_stl = Path(tmp_file.name)
            export_stl(shape, str(tmp_stl))
            check_stl = tmp_stl
        else:
            check_stl = stl_path

        try:
            loaded = trimesh.load_mesh(str(check_stl), force="mesh")
            mesh_report = {
                "is_watertight": bool(loaded.is_watertight),
                "is_winding_consistent": bool(loaded.is_winding_consistent),
                "is_volume": bool(loaded.is_volume),
                "euler_number": int(loaded.euler_number),
                "triangle_count": int(len(loaded.faces)),
                "mesh_volume_mm3": round(float(loaded.volume), 3),
                "extents_mm": [round(float(x), 3) for x in loaded.extents],
            }
            if not args.no_render:
                render_path = args.render_dir.resolve() / f"{base_name}_sheet.png"
                render_mesh_contact_sheet(
                    loaded,
                    render_path,
                    base_name,
                    bbox_size,
                    float(shape.volume) if is_3d else None,
                )
        finally:
            if tmp_stl and tmp_stl.exists():
                tmp_stl.unlink(missing_ok=True)
    elif not args.no_render:
        render_path = args.render_dir.resolve() / f"{base_name}_2d.png"
        render_2d_preview(shape, render_path, base_name, bbox_size)

    valid_attr = getattr(shape, "is_valid", True)
    is_valid = bool(valid_attr() if callable(valid_attr) else valid_attr)
    report = {
        "script": str(script_path),
        "params_used": {**(getattr(mod, "PARAMS", {}) or {}), **overrides},
        "is_3d": is_3d,
        "is_valid": is_valid,
        "solids": len(solids),
        "faces": len(shape.faces()),
        "edges": len(shape.edges()),
        "brep_volume_mm3": round(float(shape.volume), 3) if is_3d else None,
        "bbox_mm": {
            "min": [round(float(bb.min.X), 3), round(float(bb.min.Y), 3), round(float(bb.min.Z), 3)],
            "max": [round(float(bb.max.X), 3), round(float(bb.max.Y), 3), round(float(bb.max.Z), 3)],
            "size": [round(bbox_size[0], 3), round(bbox_size[1], 3), round(bbox_size[2], 3)],
        },
        "mesh": mesh_report,
        "exports": exported,
        "render": str(render_path) if render_path else None,
    }
    print(json.dumps(report, indent=2))
    return 0 if report["is_valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
