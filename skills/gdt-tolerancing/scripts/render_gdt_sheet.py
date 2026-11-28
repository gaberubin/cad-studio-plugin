#!/usr/bin/env python3
"""Vector ASME Y14.5-2018 / ISO 1101 GD&T SVG Sheet Generator & SolidCraft Overlay.

Draws crisp, font-independent SVG vector paths for all 14 GD&T characteristic
symbols, circled material condition modifiers (M, L, P), diameter symbols,
filled Datum Feature triangles, third/first-angle projection symbols, and
boxed Feature Control Frames (single-segment & composite).

Every SVG primitive carries explicit fill/stroke/stroke-width attributes (no
reliance on <g> inheritance) so output renders identically across Chrome,
Inkscape, librsvg, and ImageMagick MSVG.

Pure Python stdlib. Optional PNG rasterization auto-detects rsvg-convert,
inkscape, magick, or convert.

Subcommands:
  sheet    Generate a standalone vector GD&T Control Sheet (SVG + optional PNG)
  overlay  Inject boxed vector FCFs, Datum triangles & GD&T banner onto a SolidCraft SVG drawing
"""

from __future__ import annotations

import argparse
import html
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
try:
    from gdt_tools import solve_stackup
except Exception:
    solve_stackup = None  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Explicit-Attribute SVG Helpers (100% portable across librsvg / magick / browsers)
# ---------------------------------------------------------------------------

def _box(x: float, y: float, w: float, h: float, fill: str | None = None, stroke: str | None = None, sw: float = 0.45) -> str:
    els: list[str] = []
    if fill and fill != "none":
        els.append(f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" fill="{fill}" stroke="none" />')
    if stroke and stroke != "none":
        d = f"M{x:.3f} {y:.3f} L{x + w:.3f} {y:.3f} L{x + w:.3f} {y + h:.3f} L{x:.3f} {y + h:.3f} Z"
        els.append(f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{sw:.3f}" stroke-linejoin="miter" />')
    return "".join(els)


def _line(x1: float, y1: float, x2: float, y2: float, stroke: str, sw: float, dash: str | None = None) -> str:
    da = f' stroke-dasharray="{dash}"' if dash else ""
    return (
        f'<path d="M{x1:.3f} {y1:.3f} L{x2:.3f} {y2:.3f}" fill="none" '
        f'stroke="{stroke}" stroke-width="{sw:.3f}" stroke-linecap="round"{da} />'
    )


def _circle_path(cx: float, cy: float, r: float, stroke: str, sw: float, fill: str = "none") -> str:
    # Draw circle as 2-arc <path> so every rasterizer strokes it reliably at any scale
    d = (
        f"M{cx - r:.3f} {cy:.3f} "
        f"A{r:.3f} {r:.3f} 0 1 0 {cx + r:.3f} {cy:.3f} "
        f"A{r:.3f} {r:.3f} 0 1 0 {cx - r:.3f} {cy:.3f} Z"
    )
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw:.3f}" />'


def _poly_path(pts: list[tuple[float, float]], stroke: str, sw: float, closed: bool = False, fill: str = "none") -> str:
    cmds = [f"M{pts[0][0]:.3f} {pts[0][1]:.3f}"] + [f"L{px:.3f} {py:.3f}" for px, py in pts[1:]]
    if closed:
        cmds.append("Z")
    return (
        f'<path d="{" ".join(cmds)}" fill="{fill}" stroke="{stroke}" '
        f'stroke-width="{sw:.3f}" stroke-linecap="round" stroke-linejoin="round" />'
    )


# ---------------------------------------------------------------------------
# Crisp Vector GD&T Characteristic Glyphs (normalized 0..10 x 0..10 box)
# ---------------------------------------------------------------------------

def svg_char_glyph(char_name: str, x: float, y: float, size: float, stroke: str = "#111827", sw: float = 0.5) -> str:
    s = size / 10.0

    def pt(px: float, py: float) -> tuple[float, float]:
        return (x + px * s, y + py * s)

    els: list[str] = []
    if char_name == "straightness":
        els.append(_line(*pt(1.2, 5.0), *pt(8.8, 5.0), stroke, sw))
    elif char_name == "flatness":
        els.append(_poly_path([pt(1.2, 7.6), pt(3.4, 2.4), pt(8.8, 2.4), pt(6.6, 7.6)], stroke, sw, closed=True))
    elif char_name == "circularity":
        els.append(_circle_path(*pt(5.0, 5.0), 3.4 * s, stroke, sw))
    elif char_name == "cylindricity":
        els.append(_circle_path(*pt(5.0, 5.0), 2.6 * s, stroke, sw))
        els.append(_line(*pt(1.2, 8.6), *pt(3.8, 1.4), stroke, sw))
        els.append(_line(*pt(6.2, 8.6), *pt(8.8, 1.4), stroke, sw))
    elif char_name == "profile_line":
        r = 3.6 * s
        d = f"M{x + 1.4*s:.3f} {y + 6.8*s:.3f} A{r:.3f} {r:.3f} 0 0 1 {x + 8.6*s:.3f} {y + 6.8*s:.3f}"
        els.append(f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{sw:.3f}" stroke-linecap="round" />')
    elif char_name == "profile_surface":
        r = 3.6 * s
        d = f"M{x + 1.4*s:.3f} {y + 6.8*s:.3f} A{r:.3f} {r:.3f} 0 0 1 {x + 8.6*s:.3f} {y + 6.8*s:.3f} Z"
        els.append(f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{sw:.3f}" stroke-linecap="round" stroke-linejoin="round" />')
    elif char_name == "angularity":
        els.append(_poly_path([pt(8.4, 2.2), pt(1.6, 7.8), pt(8.6, 7.8)], stroke, sw, closed=False))
    elif char_name == "perpendicularity":
        els.append(_line(*pt(1.5, 8.2), *pt(8.5, 8.2), stroke, sw))
        els.append(_line(*pt(5.0, 8.2), *pt(5.0, 1.8), stroke, sw))
    elif char_name == "parallelism":
        els.append(_line(*pt(2.2, 8.4), *pt(5.2, 1.6), stroke, sw))
        els.append(_line(*pt(5.0, 8.4), *pt(8.0, 1.6), stroke, sw))
    elif char_name == "position":
        els.append(_circle_path(*pt(5.0, 5.0), 2.6 * s, stroke, sw))
        els.append(_line(*pt(5.0, 1.0), *pt(5.0, 9.0), stroke, sw))
        els.append(_line(*pt(1.0, 5.0), *pt(9.0, 5.0), stroke, sw))
    elif char_name == "circular_runout":
        els.append(_line(*pt(2.0, 8.2), *pt(7.4, 2.0), stroke, sw))
        els.append(_poly_path([pt(5.2, 2.5), pt(7.4, 2.0), pt(7.1, 4.3)], stroke, sw, closed=False))
    elif char_name == "total_runout":
        els.append(_line(*pt(1.4, 8.2), *pt(8.6, 8.2), stroke, sw))
        els.append(_line(*pt(2.2, 8.2), *pt(5.4, 2.0), stroke, sw))
        els.append(_poly_path([pt(3.8, 3.0), pt(5.4, 2.0), pt(5.6, 3.9)], stroke, sw, closed=False))
        els.append(_line(*pt(5.2, 8.2), *pt(8.4, 2.0), stroke, sw))
        els.append(_poly_path([pt(6.8, 3.0), pt(8.4, 2.0), pt(8.6, 3.9)], stroke, sw, closed=False))
    elif char_name == "concentricity":
        els.append(_circle_path(*pt(5.0, 5.0), 3.5 * s, stroke, sw))
        els.append(_circle_path(*pt(5.0, 5.0), 1.8 * s, stroke, sw))
    elif char_name == "symmetry":
        els.append(_line(*pt(1.2, 5.0), *pt(8.8, 5.0), stroke, sw))
        els.append(_line(*pt(2.6, 2.6), *pt(7.4, 2.6), stroke, sw))
        els.append(_line(*pt(2.6, 7.4), *pt(7.4, 7.4), stroke, sw))
    else:
        els.append(f'<text x="{x + 5*s:.3f}" y="{y + 7.2*s:.3f}" font-size="{size*0.65:.3f}" text-anchor="middle" stroke="none" fill="{stroke}">?</text>')

    return f'<g class="gdt-glyph-{html.escape(char_name)}">{"".join(els)}</g>'


def svg_diameter_symbol(x: float, y_mid: float, h: float, stroke: str = "#111827", sw: float = 0.45) -> tuple[str, float]:
    r = h * 0.27
    cx = x + r * 1.15
    dx = r * 1.08
    dy = r * 1.32
    g = (
        f'<g class="gdt-dia">'
        f'{_circle_path(cx, y_mid, r, stroke, sw)}'
        f'{_line(cx - dx, y_mid + dy, cx + dx, y_mid - dy, stroke, sw)}'
        f"</g>"
    )
    return g, r * 2.55


def svg_circled_mod(letter: str, x: float, y_mid: float, h: float, stroke: str = "#111827", sw: float = 0.42) -> tuple[str, float]:
    r = h * 0.34
    cx = x + r * 1.12
    fs = h * 0.44
    g = (
        f'<g class="gdt-mod">'
        f'{_circle_path(cx, y_mid, r, stroke, sw)}'
        f'<text x="{cx:.3f}" y="{y_mid + fs * 0.35:.3f}" font-family="DejaVu Sans, Arial, sans-serif" '
        f'font-size="{fs:.3f}" font-weight="700" text-anchor="middle" stroke="none" fill="{stroke}">{html.escape(letter)}</text>'
        f"</g>"
    )
    return g, r * 2.45


def _fmt_num(val: Any) -> str:
    if isinstance(val, (int, float)):
        s = f"{val:.3f}".rstrip("0").rstrip(".")
        if "." not in s:
            return f"{val:.2f}"
        if len(s.split(".")[1]) < 2:
            return f"{val:.2f}"
        return s
    return str(val)


def svg_fcf(
    fcf: dict[str, Any],
    x: float,
    y: float,
    box_h: float = 7.4,
    stroke: str = "#111827",
    bg: str = "#FFFFFF",
    sw: float = 0.45,
) -> tuple[str, float, float]:
    """Render a complete vector ASME/ISO Feature Control Frame at (x, y) top-left.

    Returns (svg_group, total_width, total_height).
    """
    parts: list[str] = []
    fs = box_h * 0.48
    char_w = fs * 0.62
    pad = box_h * 0.28

    def render_segment(seg_data: dict[str, Any], sx: float, sy: float, include_char: bool = True) -> tuple[str, float]:
        seg_els: list[str] = []
        cx = sx
        if include_char:
            cw = box_h * 1.14
            seg_els.append(_box(cx, sy, cw, box_h, fill=bg, stroke=stroke, sw=sw))
            seg_els.append(svg_char_glyph(seg_data.get("characteristic", ""), cx + (cw - box_h * 0.72) / 2.0, sy + box_h * 0.14, box_h * 0.72, stroke=stroke, sw=sw * 1.05))
            cx += cw

        tol_x = cx
        inner_x = tol_x + pad
        ym = sy + box_h / 2.0
        tol_els: list[str] = []
        if seg_data.get("diameter_zone"):
            dg, dw = svg_diameter_symbol(inner_x, ym, box_h, stroke=stroke, sw=sw * 0.95)
            tol_els.append(dg)
            inner_x += dw + pad * 0.25

        tol_txt = _fmt_num(seg_data.get("tolerance", 0))
        tol_w = len(tol_txt) * char_w
        tol_els.append(
            f'<text x="{inner_x:.3f}" y="{ym + fs * 0.35:.3f}" font-family="DejaVu Sans, Arial, sans-serif" '
            f'font-size="{fs:.3f}" stroke="none" fill="{stroke}">{html.escape(tol_txt)}</text>'
        )
        inner_x += tol_w

        mod = seg_data.get("modifier")
        if mod in ("MMC", "LMC"):
            inner_x += pad * 0.35
            mg, mw = svg_circled_mod(mod[0], inner_x, ym, box_h, stroke=stroke, sw=sw * 0.9)
            tol_els.append(mg)
            inner_x += mw

        if seg_data.get("projected_height"):
            inner_x += pad * 0.35
            pg, pw = svg_circled_mod("P", inner_x, ym, box_h, stroke=stroke, sw=sw * 0.9)
            tol_els.append(pg)
            inner_x += pw + pad * 0.2
            ptxt = _fmt_num(seg_data["projected_height"])
            tol_els.append(
                f'<text x="{inner_x:.3f}" y="{ym + fs * 0.35:.3f}" font-family="DejaVu Sans, Arial, sans-serif" '
                f'font-size="{fs:.3f}" stroke="none" fill="{stroke}">{html.escape(ptxt)}</text>'
            )
            inner_x += len(ptxt) * char_w

        tol_box_w = max(box_h * 1.45, (inner_x - tol_x) + pad)
        seg_els.append(_box(tol_x, sy, tol_box_w, box_h, fill=bg, stroke=stroke, sw=sw))
        seg_els.extend(tol_els)
        cx = tol_x + tol_box_w

        for d in seg_data.get("datums", []):
            dlbl = d if isinstance(d, str) else str(d.get("label", "?"))
            dmod = None if isinstance(d, str) else d.get("modifier")
            dx = cx
            ix = dx + pad
            d_els: list[str] = []
            d_els.append(
                f'<text x="{ix:.3f}" y="{ym + fs * 0.35:.3f}" font-family="DejaVu Sans, Arial, sans-serif" '
                f'font-size="{fs:.3f}" font-weight="700" stroke="none" fill="{stroke}">{html.escape(dlbl)}</text>'
            )
            ix += len(dlbl) * char_w * 1.05
            if dmod in ("MMB", "LMB", "MMC", "LMC"):
                ix += pad * 0.3
                mg, mw = svg_circled_mod(dmod[0], ix, ym, box_h, stroke=stroke, sw=sw * 0.9)
                d_els.append(mg)
                ix += mw
            dw = max(box_h * 0.96, (ix - dx) + pad)
            seg_els.append(_box(dx, sy, dw, box_h, fill=bg, stroke=stroke, sw=sw))
            seg_els.extend(d_els)
            cx = dx + dw

        return "".join(seg_els), cx - sx

    lower = fcf.get("lower_segment")
    if isinstance(lower, dict):
        cw = box_h * 1.14
        parts.append(_box(x, y, cw, box_h * 2.0, fill=bg, stroke=stroke, sw=sw))
        parts.append(svg_char_glyph(fcf.get("characteristic", ""), x + (cw - box_h * 0.72) / 2.0, y + box_h - box_h * 0.36, box_h * 0.72, stroke=stroke, sw=sw * 1.05))
        top_svg, top_w = render_segment(fcf, x + cw, y, include_char=False)
        bot_svg, bot_w = render_segment(lower, x + cw, y + box_h, include_char=False)
        parts.extend([top_svg, bot_svg])
        return f'<g class="gdt-fcf">{"".join(parts)}</g>', cw + max(top_w, bot_w), box_h * 2.0

    seg_svg, seg_w = render_segment(fcf, x, y, include_char=True)
    return f'<g class="gdt-fcf">{seg_svg}</g>', seg_w, box_h


def svg_datum_symbol(
    label: str,
    anchor_x: float,
    anchor_y: float,
    box_cx: float,
    box_cy: float,
    box_size: float = 6.8,
    stroke: str = "#111827",
    bg: str = "#FFFFFF",
    sw: float = 0.45,
) -> str:
    """Draw ASME Y14.5 Datum Feature symbol: filled equilateral triangle at anchor + stem + boxed letter."""
    dx = box_cx - anchor_x
    dy = box_cy - anchor_y
    dist = math.hypot(dx, dy) or 1.0
    ux, uy = dx / dist, dy / dist
    px, py = -uy, ux

    tri_h = box_size * 0.52
    tri_half_b = tri_h * 0.60
    b1 = (anchor_x + px * tri_half_b, anchor_y + py * tri_half_b)
    b2 = (anchor_x - px * tri_half_b, anchor_y - py * tri_half_b)
    apex = (anchor_x + ux * tri_h, anchor_y + uy * tri_h)

    bx = box_cx - box_size / 2.0
    by = box_cy - box_size / 2.0
    fs = box_size * 0.56

    return (
        f'<g class="gdt-datum">'
        f'{_poly_path([b1, b2, apex], stroke, 0.2, closed=True, fill=stroke)}'
        f'{_line(apex[0], apex[1], box_cx, box_cy, stroke, sw)}'
        f'{_box(bx, by, box_size, box_size, fill=bg, stroke=stroke, sw=sw)}'
        f'<text x="{box_cx:.3f}" y="{box_cy + fs * 0.35:.3f}" font-family="DejaVu Sans, Arial, sans-serif" '
        f'font-size="{fs:.3f}" font-weight="700" text-anchor="middle" stroke="none" fill="{stroke}">{html.escape(label)}</text>'
        f"</g>"
    )


def svg_projection_symbol(projection: str, x: float, y: float, h: float = 9.0, stroke: str = "#111827", sw: float = 0.42) -> str:
    r_out = h * 0.42
    r_in = h * 0.21
    ym = y + h / 2.0
    if projection == "first_angle":
        cx_circ = x + h * 1.85
        cone_x1, cone_x2 = x + h * 0.15, x + h * 1.10
        cone_pts = [(cone_x1, ym - r_out), (cone_x2, ym - r_in), (cone_x2, ym + r_in), (cone_x1, ym + r_out)]
    else:
        cx_circ = x + h * 0.50
        cone_x1, cone_x2 = x + h * 1.25, x + h * 2.20
        cone_pts = [(cone_x1, ym - r_in), (cone_x2, ym - r_out), (cone_x2, ym + r_out), (cone_x1, ym + r_in)]

    return (
        f'<g class="gdt-projection">'
        f'{_circle_path(cx_circ, ym, r_out, stroke, sw)}'
        f'{_circle_path(cx_circ, ym, r_in, stroke, sw)}'
        f'{_line(x, ym, x + h * 2.35, ym, stroke, sw * 0.65, dash="2.2,1.0,0.6,1.0")}'
        f'{_line(cx_circ, y, cx_circ, y + h, stroke, sw * 0.65, dash="2.2,1.0,0.6,1.0")}'
        f'{_poly_path(cone_pts, stroke, sw, closed=True)}'
        f"</g>"
    )


def svg_leader(x1: float, y1: float, x2: float, y2: float, stroke: str = "#111827", sw: float = 0.42) -> str:
    dx, dy = x2 - x1, y2 - y1
    dist = math.hypot(dx, dy) or 1.0
    ux, uy = dx / dist, dy / dist
    px, py = -uy, ux
    ah_len = 2.8
    ah_w = 0.95
    p1 = (x1 + ux * ah_len + px * ah_w, y1 + uy * ah_len + py * ah_w)
    p2 = (x1 + ux * ah_len - px * ah_w, y1 + uy * ah_len - py * ah_w)
    return (
        f'<g class="gdt-leader">'
        f'{_line(x1, y1, x2, y2, stroke, sw)}'
        f'{_poly_path([(x1, y1), p1, p2], stroke, 0.2, closed=True, fill=stroke)}'
        f"</g>"
    )


# ---------------------------------------------------------------------------
# Mode 1: Standalone GD&T Control Sheet (A3 Landscape, 420 x 297 mm)
# ---------------------------------------------------------------------------

def _fmt_std(raw: str) -> str:
    return {"ASME_Y14_5_2018": "ASME Y14.5-2018", "ISO_GPS_1101": "ISO GPS (ISO 1101/8015)"}.get(raw, raw.replace("_", " "))


def generate_control_sheet_svg(scheme: dict[str, Any]) -> str:
    W, H = 420.0, 297.0
    M = 12.0
    ink = "#111827"
    muted = "#4B5563"
    border = "#1F2937"
    accent = "#0F766E"
    soft_bg = "#F8FAFC"

    els: list[str] = []
    els.append(_box(0, 0, W, H, fill="#FFFFFF"))
    els.append(_box(M, M, W - 2 * M, H - 2 * M, stroke=border, sw=0.8))

    # Header bar
    hx, hy, hw, hh = M, M, W - 2 * M, 25.0
    els.append(_box(hx, hy, hw, hh, fill=soft_bg, stroke=border, sw=0.55))
    part_name = scheme.get("part_name", "Untitled Part")
    part_no = scheme.get("part_number", "—")
    rev = scheme.get("revision", "0.1")
    std = _fmt_std(scheme.get("standard", "ASME_Y14_5_2018"))
    proj = scheme.get("projection", "third_angle")
    proc = scheme.get("process", "cnc_mill")
    mat = scheme.get("material", "—")
    tier = scheme.get("rigor_tier", 2)
    gov = scheme.get("governance", "collaborative")
    nom_mode = scheme.get("nominal_mode", "basic_nominal")

    els.append(
        f'<text x="{hx + 5}" y="{hy + 9.5}" font-family="DejaVu Sans, Arial, sans-serif" '
        f'font-size="6.2" font-weight="700" stroke="none" fill="{ink}">GD&amp;T ENGINEERING CONTROL SHEET — {html.escape(part_name)}</text>'
    )
    els.append(
        f'<text x="{hx + 5}" y="{hy + 16.5}" font-family="DejaVu Sans, Arial, sans-serif" '
        f'font-size="3.5" stroke="none" fill="{muted}">P/N: {html.escape(str(part_no))}  |  REV: {html.escape(str(rev))}  |  '
        f'STANDARD: {html.escape(std)}  |  UNITS: {html.escape(str(scheme.get("units", "mm")).upper())}  |  '
        f'PROCESS: {html.escape(str(proc))}  |  MATERIAL: {html.escape(str(mat))}</text>'
    )
    els.append(
        f'<text x="{hx + 5}" y="{hy + 22.0}" font-family="DejaVu Sans, Arial, sans-serif" '
        f'font-size="3.3" stroke="none" fill="{accent}">TIER {tier} ({html.escape(gov)})  |  3D NOMINAL MODE: {html.escape(nom_mode)}  |  '
        f'{"RULE #1 ENVELOPE PRINCIPLE" if scheme.get("rule1_envelope", True) else "ISO 8015 INDEPENDENCY PRINCIPLE"}</text>'
    )
    els.append(svg_projection_symbol(proj, hx + hw - 29, hy + 5.0, h=9.8, stroke=ink, sw=0.45))
    proj_lbl = "FIRST ANGLE" if proj == "first_angle" else "THIRD ANGLE"
    els.append(
        f'<text x="{hx + hw - 17.5}" y="{hy + 21.0}" font-family="DejaVu Sans, Arial, sans-serif" '
        f'font-size="2.7" text-anchor="middle" stroke="none" fill="{muted}">{proj_lbl}</text>'
    )

    # General Tolerance Banner
    cy = hy + hh + 5.0
    gt = scheme.get("general_tolerance", {})
    gt_h = 16.5
    els.append(_box(M + 4, cy, W - 2 * M - 8, gt_h, fill="#F0FDFA", stroke=accent, sw=0.5))
    els.append(
        f'<text x="{M + 8}" y="{cy + 6.5}" font-family="DejaVu Sans, Arial, sans-serif" '
        f'font-size="3.4" font-weight="700" stroke="none" fill="{accent}">GENERAL TOLERANCE / ALL-OVER PROFILE:</text>'
    )
    if gt.get("type") in ("profile_surface", "profile_line") and "value" in gt:
        gt_fcf = {"characteristic": gt["type"], "tolerance": gt["value"], "datums": gt.get("datums", [])}
        gt_svg, _, _ = svg_fcf(gt_fcf, M + 96, cy + 1.8, box_h=6.8, stroke=ink, bg="#FFFFFF", sw=0.42)
        els.append(gt_svg)
    gt_note = str(gt.get("note", ""))
    if len(gt_note) > 110:
        gt_note = gt_note[:107] + "..."
    els.append(
        f'<text x="{M + 8}" y="{cy + 13.8}" font-family="DejaVu Sans, Arial, sans-serif" '
        f'font-size="3.1" stroke="none" fill="{ink}">{html.escape(gt_note)}</text>'
    )

    # Section 1: 3-2-1 Datum Reference Frame Table
    cy += gt_h + 7.5
    els.append(
        f'<text x="{M + 4}" y="{cy}" font-family="DejaVu Sans, Arial, sans-serif" '
        f'font-size="4.2" font-weight="700" stroke="none" fill="{ink}">1. DATUM REFERENCE FRAME (3-2-1)</text>'
    )
    cy += 3.0
    tx, tw = M + 4, W - 2 * M - 8
    cols_d = [28, 24, 128, 120, tw - 300]
    hdrs_d = ["DATUM", "ORDER", "FEATURE DESCRIPTION", "3D CAD ALIGNMENT", "DOF CONSTRAINED"]
    rh_hdr = 7.5
    els.append(_box(tx, cy, tw, rh_hdr, fill="#E2E8F0", stroke=border, sw=0.45))
    cx = tx
    for cw_i, hdr in zip(cols_d, hdrs_d):
        els.append(_line(cx, cy, cx, cy + rh_hdr, border, 0.35))
        els.append(
            f'<text x="{cx + 2.5}" y="{cy + 5.0}" font-family="DejaVu Sans, Arial, sans-serif" '
            f'font-size="3.1" font-weight="700" stroke="none" fill="{ink}">{html.escape(hdr)}</text>'
        )
        cx += cw_i
    cy += rh_hdr

    for d in scheme.get("datums", []):
        rh = 12.0
        els.append(_box(tx, cy, tw, rh, fill="#FFFFFF", stroke=border, sw=0.38))
        cx = tx
        lbl = str(d.get("label", "?"))
        els.append(svg_datum_symbol(lbl, cx + 6.5, cy + rh - 2.0, cx + 17.5, cy + rh / 2.0, box_size=6.2, stroke=ink, sw=0.42))
        vals = [
            "",
            f"#{d.get('precedence', '')}",
            str(d.get("feature", "")),
            str(d.get("cad_ref", "")),
            str(d.get("dof_constrained", "")),
        ]
        for j, (cw_i, val) in enumerate(zip(cols_d, vals)):
            if j > 0:
                els.append(_line(cx, cy, cx, cy + rh, border, 0.35))
                els.append(
                    f'<text x="{cx + 2.5}" y="{cy + 7.2}" font-family="DejaVu Sans, Arial, sans-serif" '
                    f'font-size="3.3" stroke="none" fill="{ink}">{html.escape(val[:58])}</text>'
                )
            cx += cw_i
        cy += rh

    # Section 2: Feature Control Frame Register
    cy += 8.0
    els.append(
        f'<text x="{M + 4}" y="{cy}" font-family="DejaVu Sans, Arial, sans-serif" '
        f'font-size="4.2" font-weight="700" stroke="none" fill="{ink}">2. FEATURE CONTROL FRAME (FCF) REGISTER</text>'
    )
    cy += 3.0
    cols_f = [18, 86, 68, 56, tw - 228]
    hdrs_f = ["ID", "FEATURE", "SIZE & LIMITS", "BASIC DIMS", "FEATURE CONTROL FRAME(S)"]
    els.append(_box(tx, cy, tw, rh_hdr, fill="#E2E8F0", stroke=border, sw=0.45))
    cx = tx
    for cw_i, hdr in zip(cols_f, hdrs_f):
        els.append(_line(cx, cy, cx, cy + rh_hdr, border, 0.35))
        els.append(
            f'<text x="{cx + 2.5}" y="{cy + 5.0}" font-family="DejaVu Sans, Arial, sans-serif" '
            f'font-size="3.1" font-weight="700" stroke="none" fill="{ink}">{html.escape(hdr)}</text>'
        )
        cx += cw_i
    cy += rh_hdr

    for feat in scheme.get("features", []):
        fcfs = feat.get("fcfs", [])
        n_rows_fcf = sum(2 if isinstance(f.get("lower_segment"), dict) else 1 for f in fcfs)
        rh = max(13.0, n_rows_fcf * 9.8 + 4.5)
        if cy + rh > H - 50:
            break
        els.append(_box(tx, cy, tw, rh, fill="#FFFFFF", stroke=border, sw=0.38))

        sz = feat.get("size")
        if isinstance(sz, dict):
            qty = f"{sz['qty']}x " if sz.get("qty", 1) > 1 else ""
            pref = "Ø" if sz.get("prefix") in ("Ø", "DIA") else str(sz.get("prefix", ""))
            nom = sz.get("nominal", 0)
            tp, tm = sz.get("tol_plus", 0.0), sz.get("tol_minus", 0.0)
            iso = f" {sz['iso_fit']}" if sz.get("iso_fit") else ""
            sz_s = f"{qty}{pref}{nom:g} +/-{tp:g}{iso}" if abs(tp - tm) < 1e-9 else f"{qty}{pref}{nom:g} +{tp:g}/-{tm:g}{iso}"
        else:
            sz_s = "Surface / Plane"
        bdims = ", ".join(f"[{b}]" for b in feat.get("basic_dims", [])) or "—"

        cx = tx
        texts = [str(feat.get("id", "")), str(feat.get("name", ""))[:36], sz_s[:28], bdims[:24]]
        for j, (cw_i, txt) in enumerate(zip(cols_f[:4], texts)):
            if j > 0:
                els.append(_line(cx, cy, cx, cy + rh, border, 0.35))
            els.append(
                f'<text x="{cx + 2.5}" y="{cy + rh / 2.0 + 1.2:.2f}" font-family="DejaVu Sans, Arial, sans-serif" '
                f'font-size="3.3" stroke="none" fill="{ink}">{html.escape(txt)}</text>'
            )
            cx += cw_i

        els.append(_line(cx, cy, cx, cy + rh, border, 0.35))
        fy = cy + (rh - n_rows_fcf * 7.6) / 2.0
        if not fcfs:
            els.append(
                f'<text x="{cx + 3}" y="{cy + rh / 2.0 + 1.2:.2f}" font-family="DejaVu Sans, Arial, sans-serif" '
                f'font-size="3.1" stroke="none" fill="{muted}">Controlled by General Profile</text>'
            )
        for fcf in fcfs:
            f_svg, _, fh = svg_fcf(fcf, cx + 3.5, fy, box_h=7.4, stroke=ink, bg="#FFFFFF", sw=0.45)
            els.append(f_svg)
            fy += fh + 2.0
        cy += rh

    # Section 3: Stack-Up Verification & General Notes
    cy += 9.0
    stackups = scheme.get("stackups", [])
    notes = scheme.get("notes", [])
    foot_y = min(cy, H - 56.0)

    if stackups and solve_stackup is not None and foot_y < H - 30:
        els.append(
            f'<text x="{M + 4}" y="{foot_y}" font-family="DejaVu Sans, Arial, sans-serif" '
            f'font-size="4.0" font-weight="700" stroke="none" fill="{ink}">3. 1D TOLERANCE STACK-UP VERIFICATION</text>'
        )
        foot_y += 3.5
        for su in stackups[:3]:
            r = solve_stackup(su)
            v_col = "#047857" if "PASS" in r["verdict"] else "#B91C1C"
            els.append(_box(M + 4, foot_y, tw, 7.2, fill="#F8FAFC", stroke="#CBD5E1", sw=0.35))
            line_txt = (
                f"{r['id']}: {r['name']}  |  Target [{r['target_min']}, {r['target_max']}] mm  |  "
                f"Nom {r['nominal']}  |  WC [{r['worst_case']['min']}, {r['worst_case']['max']}]  |  "
                f"RSS [{r['rss_3sigma']['min']}, {r['rss_3sigma']['max']}]  |  "
                f"MC Yield {r['monte_carlo']['yield_pct']:.2f}%"
            )
            els.append(
                f'<text x="{M + 7}" y="{foot_y + 4.8}" font-family="DejaVu Sans, Arial, sans-serif" '
                f'font-size="3.1" stroke="none" fill="{ink}">{html.escape(line_txt)}</text>'
            )
            els.append(
                f'<text x="{W - M - 7}" y="{foot_y + 4.8}" font-family="DejaVu Sans, Arial, sans-serif" '
                f'font-size="3.2" font-weight="700" text-anchor="end" stroke="none" fill="{v_col}">{r["verdict"]}</text>'
            )
            foot_y += 8.5

    if notes and foot_y < H - 16:
        foot_y += 4.5
        els.append(
            f'<text x="{M + 4}" y="{foot_y}" font-family="DejaVu Sans, Arial, sans-serif" '
            f'font-size="3.8" font-weight="700" stroke="none" fill="{ink}">GENERAL NOTES:</text>'
        )
        foot_y += 5.0
        for idx, n in enumerate(notes[:4], 1):
            els.append(
                f'<text x="{M + 6}" y="{foot_y}" font-family="DejaVu Sans, Arial, sans-serif" '
                f'font-size="3.0" stroke="none" fill="{muted}">{idx}. {html.escape(str(n))}</text>'
            )
            foot_y += 4.6

    return (
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}mm" height="{H}mm" viewBox="0 0 {W} {H}">\n'
        + "\n".join(els)
        + "\n</svg>\n"
    )


# ---------------------------------------------------------------------------
# Mode 2: Overlay Vector GD&T onto an Exported SolidCraft 2D Drawing SVG
# ---------------------------------------------------------------------------

def _parse_svg_dims(svg_text: str) -> tuple[float, float]:
    m_vb = re.search(r'viewBox\s*=\s*"([^"]+)"', svg_text)
    if m_vb:
        nums = [float(x) for x in re.split(r"[\s,]+", m_vb.group(1).strip()) if x]
        if len(nums) == 4:
            return nums[2], nums[3]
    mw = re.search(r'width\s*=\s*"([0-9.]+)', svg_text)
    mh = re.search(r'height\s*=\s*"([0-9.]+)', svg_text)
    if mw and mh:
        return float(mw.group(1)), float(mh.group(1))
    return 420.0, 297.0


def overlay_gdt_on_svg(base_svg: str, scheme: dict[str, Any], flip_y: bool = True) -> str:
    """Inject vector GD&T FCFs, Datum triangles, and GD&T legend into a SolidCraft SVG."""
    W, H = _parse_svg_dims(base_svg)

    def to_svg_xy(pt: list[float]) -> tuple[float, float]:
        x, y = float(pt[0]), float(pt[1])
        return (x, H - y) if flip_y else (x, y)

    ink = "#0F172A"
    accent = "#0F766E"
    overlay_els: list[str] = ['<g id="cad-studio-gdt-overlay">']

    placed_any = False
    for d in scheme.get("datums", []):
        ov = d.get("overlay")
        if isinstance(ov, dict) and "anchor_mm" in ov and "symbol_mm" in ov:
            ax, ay = to_svg_xy(ov["anchor_mm"])
            sx, sy = to_svg_xy(ov["symbol_mm"])
            overlay_els.append(svg_datum_symbol(str(d.get("label", "?")), ax, ay, sx, sy, box_size=6.6, stroke=ink, bg="#FFFFFF", sw=0.45))
            placed_any = True

    unplaced_fcfs: list[tuple[str, dict[str, Any]]] = []
    for feat in scheme.get("features", []):
        fname = f"{feat.get('id', '')} {feat.get('name', '')}".strip()
        for fcf in feat.get("fcfs", []):
            ov = fcf.get("overlay")
            if isinstance(ov, dict) and "anchor_mm" in ov and "box_mm" in ov:
                ax, ay = to_svg_xy(ov["anchor_mm"])
                bx, by = to_svg_xy(ov["box_mm"])
                f_svg, fw, fh = svg_fcf(fcf, bx, by - 3.6, box_h=7.2, stroke=ink, bg="#FFFFFF", sw=0.44)
                lx = bx if ax <= bx + fw / 2.0 else bx + fw
                ly = by
                overlay_els.append(svg_leader(ax, ay, lx, ly, stroke=ink, sw=0.40))
                overlay_els.append(f_svg)
                placed_any = True
            else:
                unplaced_fcfs.append((fname, fcf))

    # GD&T Standard & General Profile Block (top-left inside drawing border)
    bx0, by0 = 16.0, 14.0
    std = _fmt_std(scheme.get("standard", "ASME_Y14_5_2018"))
    gt = scheme.get("general_tolerance", {})
    gt_txt = str(gt.get("note", ""))[:96]
    block_w = min(162.0, W * 0.42)
    extra_h = len(unplaced_fcfs) * 8.8 if (unplaced_fcfs and not placed_any) else 0.0
    block_h = 20.5 + extra_h
    overlay_els.append(_box(bx0, by0, block_w, block_h, fill="#FFFFFF", stroke=accent, sw=0.5))
    overlay_els.append(
        f'<text x="{bx0 + 3.5:.2f}" y="{by0 + 5.2:.2f}" font-family="DejaVu Sans, Arial, sans-serif" '
        f'font-size="3.1" font-weight="700" stroke="none" fill="{accent}">GD&amp;T STANDARD: {html.escape(std)} '
        f'({"RULE #1" if scheme.get("rule1_envelope", True) else "ISO 8015"})</text>'
    )
    if gt.get("type") in ("profile_surface", "profile_line") and "value" in gt:
        g_svg, gw, _ = svg_fcf(
            {"characteristic": gt["type"], "tolerance": gt["value"], "datums": gt.get("datums", [])},
            bx0 + 3.5,
            by0 + 7.0,
            box_h=6.2,
            stroke=ink,
            bg="#FFFFFF",
            sw=0.40,
        )
        overlay_els.append(g_svg)
        overlay_els.append(
            f'<text x="{bx0 + 6.0 + gw:.2f}" y="{by0 + 11.4:.2f}" font-family="DejaVu Sans, Arial, sans-serif" '
            f'font-size="2.7" stroke="none" fill="{ink}">ALL OVER UNLESS OTHERWISE SPECIFIED</text>'
        )
    overlay_els.append(
        f'<text x="{bx0 + 3.5:.2f}" y="{by0 + 17.8:.2f}" font-family="DejaVu Sans, Arial, sans-serif" '
        f'font-size="2.4" stroke="none" fill="#334155">{html.escape(gt_txt)}</text>'
    )

    if unplaced_fcfs and not placed_any:
        uy = by0 + 21.0
        for fname, fcf in unplaced_fcfs:
            overlay_els.append(
                f'<text x="{bx0 + 3.5:.2f}" y="{uy + 4.5:.2f}" font-family="DejaVu Sans, Arial, sans-serif" '
                f'font-size="2.6" stroke="none" fill="{ink}">{html.escape(fname[:26])}:</text>'
            )
            f_svg, _, _ = svg_fcf(fcf, bx0 + 54.0, uy + 0.5, box_h=6.2, stroke=ink, bg="#FFFFFF", sw=0.40)
            overlay_els.append(f_svg)
            uy += 8.6

    overlay_els.append("</g>")
    snippet = "\n" + "\n".join(overlay_els) + "\n"
    idx = base_svg.rfind("</svg>")
    if idx == -1:
        raise ValueError("Input base SVG does not contain a closing </svg> tag.")
    return base_svg[:idx] + snippet + base_svg[idx:]


# ---------------------------------------------------------------------------
# SVG -> PNG Rasterization Helper
# ---------------------------------------------------------------------------

def rasterize_svg_to_png(svg_path: Path, png_path: Path, dpi: int = 180) -> str:
    png_path.parent.mkdir(parents=True, exist_ok=True)
    # 1. Prefer native librsvg via PyGObject + Cairo (100% W3C SVG accurate, avoids ImageMagick MSVG stroke bugs)
    try:
        import gi  # type: ignore[import-not-found]
        gi.require_version("Rsvg", "2.0")
        from gi.repository import Rsvg  # type: ignore[import-not-found]
        import cairo  # type: ignore[import-not-found]

        svg_text = svg_path.read_text(encoding="utf-8")
        w_mm, h_mm = _parse_svg_dims(svg_text)
        px_w = max(1, int(round(w_mm / 25.4 * dpi)))
        px_h = max(1, int(round(h_mm / 25.4 * dpi)))

        handle = Rsvg.Handle.new_from_file(str(svg_path))
        handle.set_dpi(float(dpi))
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, px_w, px_h)
        ctx = cairo.Context(surface)
        ctx.set_source_rgb(1.0, 1.0, 1.0)
        ctx.paint()
        viewport = Rsvg.Rectangle()
        viewport.x = 0.0
        viewport.y = 0.0
        viewport.width = float(px_w)
        viewport.height = float(px_h)
        handle.render_document(ctx, viewport)
        surface.write_to_png(str(png_path))
        return "librsvg-cairo"
    except Exception:
        pass

    if shutil.which("rsvg-convert"):
        cmd = ["rsvg-convert", "-d", str(dpi), "-p", str(dpi), "-o", str(png_path), str(svg_path)]
    elif shutil.which("inkscape"):
        cmd = ["inkscape", str(svg_path), "--export-type=png", f"--export-dpi={dpi}", f"--export-filename={png_path}"]
    elif shutil.which("magick"):
        cmd = ["magick", "-density", str(dpi), str(svg_path), "-background", "white", "-flatten", str(png_path)]
    elif shutil.which("convert"):
        cmd = ["convert", "-density", str(dpi), str(svg_path), "-background", "white", "-flatten", str(png_path)]
    else:
        raise RuntimeError("No SVG rasterizer found (checked librsvg-cairo, rsvg-convert, inkscape, magick, convert).")
    subprocess.run(cmd, check=True)
    return cmd[0]


def main() -> int:
    parser = argparse.ArgumentParser(description="Render vector ASME/ISO GD&T Control Sheets and SolidCraft SVG Overlays")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_sh = sub.add_parser("sheet", help="Render standalone vector GD&T Control Sheet")
    p_sh.add_argument("--scheme", type=Path, required=True)
    p_sh.add_argument("--out-svg", type=Path, required=True)
    p_sh.add_argument("--out-png", type=Path, default=None)
    p_sh.add_argument("--dpi", type=int, default=150)

    p_ov = sub.add_parser("overlay", help="Overlay vector GD&T symbols onto a SolidCraft SVG drawing")
    p_ov.add_argument("--scheme", type=Path, required=True)
    p_ov.add_argument("--base-svg", type=Path, required=True)
    p_ov.add_argument("--out-svg", type=Path, required=True)
    p_ov.add_argument("--out-png", type=Path, default=None)
    p_ov.add_argument("--dpi", type=int, default=150)
    p_ov.add_argument("--no-flip-y", action="store_true", help="Treat overlay coords as top-left SVG mm instead of lower-left paper mm")

    args = parser.parse_args()
    scheme = json.loads(args.scheme.read_text(encoding="utf-8"))

    if args.cmd == "sheet":
        svg = generate_control_sheet_svg(scheme)
    else:
        base_svg = args.base_svg.read_text(encoding="utf-8")
        svg = overlay_gdt_on_svg(base_svg, scheme, flip_y=not args.no_flip_y)

    args.out_svg.parent.mkdir(parents=True, exist_ok=True)
    args.out_svg.write_text(svg, encoding="utf-8")
    report: dict[str, Any] = {"svg": str(args.out_svg), "bytes": len(svg.encode("utf-8"))}

    if args.out_png:
        tool = rasterize_svg_to_png(args.out_svg, args.out_png, dpi=args.dpi)
        report["png"] = str(args.out_png)
        report["rasterizer"] = tool

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
