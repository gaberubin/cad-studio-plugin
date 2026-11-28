#!/usr/bin/env python3
"""Deterministic GD&T Rule Linter, Tolerance Calculators & Stack-Up Engine.

Supports ASME Y14.5-2018 (default) and ISO GPS (ISO 1101 / ISO 8015 / ISO 286).
Pure Python standard library — zero external dependencies.

Subcommands:
  lint      Validate gdt_scheme.json against ASME Y14.5-2018 / ISO GPS & process capability
  fastener  Floating / fixed fastener true-position calculator (T = H - F or (H - F)/2)
  fit       ISO 286-1 / 286-2 hole/shaft limits & fits calculator (e.g., H7/g6)
  vc        Virtual Condition, Resultant Condition & bonus tolerance calculator
  stackup   1D tolerance stack-up (Worst-Case, RSS, Modified RSS 1.5x, Monte Carlo)
  markdown  Export clean Markdown GD&T tables for DESIGN_SPEC.md
"""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# GD&T Characteristic Metadata
# ---------------------------------------------------------------------------

CHARACTERISTICS: dict[str, dict[str, Any]] = {
    "straightness": {
        "symbol": "⎯",
        "category": "form",
        "datums": "forbidden",
        "dia_zone": "axis_only",
        "mat_mod": "axis_fos_only",
        "iso_only": False,
    },
    "flatness": {
        "symbol": "⏥",
        "category": "form",
        "datums": "forbidden",
        "dia_zone": "forbidden",
        "mat_mod": "center_plane_only",
        "iso_only": False,
    },
    "circularity": {
        "symbol": "○",
        "category": "form",
        "datums": "forbidden",
        "dia_zone": "forbidden",
        "mat_mod": "forbidden",
        "iso_only": False,
    },
    "cylindricity": {
        "symbol": "⌭",
        "category": "form",
        "datums": "forbidden",
        "dia_zone": "forbidden",
        "mat_mod": "forbidden",
        "iso_only": False,
    },
    "profile_line": {
        "symbol": "⌒",
        "category": "profile",
        "datums": "optional",
        "dia_zone": "forbidden",
        "mat_mod": "forbidden",
        "iso_only": False,
    },
    "profile_surface": {
        "symbol": "⌓",
        "category": "profile",
        "datums": "optional",
        "dia_zone": "forbidden",
        "mat_mod": "forbidden",
        "iso_only": False,
    },
    "angularity": {
        "symbol": "∠",
        "category": "orientation",
        "datums": "required",
        "dia_zone": "optional",
        "mat_mod": "fos_only",
        "iso_only": False,
    },
    "perpendicularity": {
        "symbol": "⊥",
        "category": "orientation",
        "datums": "required",
        "dia_zone": "optional",
        "mat_mod": "fos_only",
        "iso_only": False,
    },
    "parallelism": {
        "symbol": "∥",
        "category": "orientation",
        "datums": "required",
        "dia_zone": "optional",
        "mat_mod": "fos_only",
        "iso_only": False,
    },
    "position": {
        "symbol": "⌖",
        "category": "location",
        "datums": "required",
        "dia_zone": "optional",
        "mat_mod": "fos_only",
        "iso_only": False,
    },
    "circular_runout": {
        "symbol": "↗",
        "category": "runout",
        "datums": "required",
        "dia_zone": "forbidden",
        "mat_mod": "forbidden",
        "iso_only": False,
    },
    "total_runout": {
        "symbol": "⌰",
        "category": "runout",
        "datums": "required",
        "dia_zone": "forbidden",
        "mat_mod": "forbidden",
        "iso_only": False,
    },
    "concentricity": {
        "symbol": "◎",
        "category": "location",
        "datums": "required",
        "dia_zone": "optional",
        "mat_mod": "forbidden",
        "iso_only": True,
    },
    "symmetry": {
        "symbol": "⌯",
        "category": "location",
        "datums": "required",
        "dia_zone": "forbidden",
        "mat_mod": "forbidden",
        "iso_only": True,
    },
}

MODIFIER_SYMBOLS = {
    "MMC": "Ⓜ",
    "LMC": "Ⓛ",
    "MMB": "Ⓜ",
    "LMB": "Ⓛ",
    "RFS": "",
    "RMB": "",
    None: "",
    "": "",
}

# Tight achievable floors (mm) without secondary operations (grinding/reaming/honing)
PROCESS_FLOORS_MM: dict[str, dict[str, float]] = {
    "fdm": {
        "form": 0.15,
        "profile": 0.30,
        "orientation": 0.20,
        "location": 0.25,
        "runout": 0.30,
    },
    "sla": {
        "form": 0.08,
        "profile": 0.15,
        "orientation": 0.10,
        "location": 0.12,
        "runout": 0.15,
    },
    "cnc_mill": {
        "form": 0.015,
        "profile": 0.05,
        "orientation": 0.025,
        "location": 0.025,
        "runout": 0.025,
    },
    "cnc_turn": {
        "form": 0.010,
        "profile": 0.03,
        "orientation": 0.015,
        "location": 0.020,
        "runout": 0.015,
    },
    "laser": {
        "form": 0.15,
        "profile": 0.15,
        "orientation": 0.15,
        "location": 0.15,
        "runout": 0.25,
    },
    "sheet_metal": {
        "form": 0.25,
        "profile": 0.25,
        "orientation": 0.30,
        "location": 0.25,
        "runout": 0.40,
    },
}

FORBIDDEN_DATUM_LETTERS = {"I", "O", "Q"}

# ---------------------------------------------------------------------------
# ISO 286-1 / 286-2 Exact Standard Tables (micrometres, 1..500 mm)
# ---------------------------------------------------------------------------

ISO_DIAMETER_STEPS = [
    (0.0, 3.0),
    (3.0, 6.0),
    (6.0, 10.0),
    (10.0, 18.0),
    (18.0, 30.0),
    (30.0, 50.0),
    (50.0, 80.0),
    (80.0, 120.0),
    (120.0, 180.0),
    (180.0, 250.0),
    (250.0, 315.0),
    (315.0, 400.0),
    (400.0, 500.0),
]

# Standard IT grades in micrometres across the 13 diameter bands above
ISO_IT_UM: dict[int, list[int]] = {
    5:  [4,   5,   6,   8,   9,  11,  13,  15,  18,  20,  23,  25,  27],
    6:  [6,   8,   9,  11,  13,  16,  19,  22,  25,  29,  32,  36,  40],
    7:  [10, 12,  15,  18,  21,  25,  30,  35,  40,  46,  52,  57,  63],
    8:  [14, 18,  22,  27,  33,  39,  46,  54,  63,  72,  81,  89,  97],
    9:  [25, 30,  36,  43,  52,  62,  74,  87, 100, 115, 130, 140, 155],
    10: [40, 48,  58,  70,  84, 100, 120, 140, 160, 185, 210, 230, 250],
    11: [60, 75,  90, 110, 130, 160, 190, 220, 250, 290, 320, 360, 400],
}

# Shaft upper deviations es (<=0) for clearance zones a..h in micrometres
ISO_SHAFT_ES_UM: dict[str, list[int]] = {
    "c": [-60, -70, -80, -95, -110, -120, -140, -170, -200, -240, -300, -360, -440],
    "d": [-20, -30, -40, -50,  -65,  -80, -100, -120, -145, -170, -190, -210, -230],
    "e": [-14, -20, -25, -32,  -40,  -50,  -60,  -72,  -85, -100, -110, -125, -135],
    "f": [ -6, -10, -13, -16,  -20,  -25,  -30,  -36,  -43,  -50,  -56,  -62,  -68],
    "g": [ -2,  -4,  -5,  -6,   -7,   -9,  -10,  -12,  -14,  -15,  -17,  -18,  -20],
    "h": [  0,   0,   0,   0,    0,    0,    0,    0,    0,    0,    0,    0,    0],
}

# Shaft lower deviations ei (>=0) for transition/interference zones k..s (IT4..IT7 standard)
ISO_SHAFT_EI_UM: dict[str, list[int]] = {
    "k": [  0,   1,   1,   1,    2,    2,    2,    3,    3,    4,    4,    4,    5],
    "m": [  2,   4,   6,   7,    8,    9,   11,   13,   15,   17,   20,   21,   23],
    "n": [  4,   8,  10,  12,   15,   17,   20,   23,   27,   31,   34,   37,   40],
    "p": [  6,  12,  15,  18,   22,   26,   32,   37,   43,   50,   56,   62,   68],
    "r": [ 10,  15,  19,  23,   28,   34,   41,   51,   63,   77,   94,  108,  126],
    "s": [ 14,  19,  23,  28,   35,   43,   53,   71,   92,  122,  158,  190,  232],
}

# Delta values (IT_n - IT_{n-1}) for holes K, M, N, P..S when IT <= 8 per ISO 286-1
def _iso_band_index(nominal_mm: float) -> int:
    if nominal_mm <= 0 or nominal_mm > 500:
        raise ValueError(f"Nominal size {nominal_mm} mm outside ISO 286 table range (0, 500].")
    for i, (lo, hi) in enumerate(ISO_DIAMETER_STEPS):
        if lo < nominal_mm <= hi:
            return i
    raise ValueError(f"Nominal size {nominal_mm} mm not found in ISO 286 bands.")


def compute_iso_zone(nominal_mm: float, zone_code: str) -> dict[str, Any]:
    """Compute upper/lower deviations (um & mm) for an ISO 286 hole or shaft zone."""
    m = re.fullmatch(r"([A-Za-z]{1,2})(\d{1,2})", zone_code.strip())
    if not m:
        raise ValueError(f"Invalid ISO 286 zone '{zone_code}'. Expected e.g. H7, g6, js6, p6.")
    letter, grade_s = m.group(1), m.group(2)
    grade = int(grade_s)
    if grade not in ISO_IT_UM:
        raise ValueError(f"Unsupported IT grade IT{grade}. Supported: {sorted(ISO_IT_UM.keys())}.")
    idx = _iso_band_index(nominal_mm)
    it_um = ISO_IT_UM[grade][idx]
    is_hole = letter[0].isupper()
    key = letter.lower()

    if is_hole:
        if key == "h":
            ei = 0
            es = it_um
        elif key == "js":
            es = it_um / 2.0
            ei = -it_um / 2.0
        elif key in ISO_SHAFT_ES_UM:
            # Mirror of shaft clearance zones: EI = -es_shaft
            ei = -ISO_SHAFT_ES_UM[key][idx]
            es = ei + it_um
        elif key in ISO_SHAFT_EI_UM:
            # Mirror with ISO 286 delta for K, M, N, P..S at grades <= 8
            delta = (it_um - ISO_IT_UM[grade - 1][idx]) if (grade >= 6 and grade <= 8) else 0
            if key == "k" and grade > 8:
                es = 0
            elif key == "m" and grade > 7:
                es = -ISO_SHAFT_EI_UM[key][idx]
            else:
                es = -ISO_SHAFT_EI_UM[key][idx] + delta
            ei = es - it_um
        else:
            raise ValueError(f"Unsupported hole zone '{letter}'. Supported: C, D, E, F, G, H, JS, K, M, N, P, R, S.")
    else:
        if key == "js":
            es = it_um / 2.0
            ei = -it_um / 2.0
        elif key in ISO_SHAFT_ES_UM:
            es = ISO_SHAFT_ES_UM[key][idx]
            ei = es - it_um
        elif key in ISO_SHAFT_EI_UM:
            ei = ISO_SHAFT_EI_UM[key][idx]
            es = ei + it_um
        else:
            raise ValueError(f"Unsupported shaft zone '{letter}'. Supported: c, d, e, f, g, h, js, k, m, n, p, r, s.")

    return {
        "zone": zone_code,
        "kind": "hole" if is_hole else "shaft",
        "nominal_mm": nominal_mm,
        "it_grade": f"IT{grade}",
        "it_um": it_um,
        "upper_um": round(es, 2),
        "lower_um": round(ei, 2),
        "upper_mm": round(es / 1000.0, 5),
        "lower_mm": round(ei / 1000.0, 5),
        "max_mm": round(nominal_mm + es / 1000.0, 5),
        "min_mm": round(nominal_mm + ei / 1000.0, 5),
    }


# ---------------------------------------------------------------------------
# Linter
# ---------------------------------------------------------------------------

def _fmt_fcf(fcf: dict[str, Any]) -> str:
    ch = fcf.get("characteristic", "?")
    sym = CHARACTERISTICS.get(ch, {}).get("symbol", ch)
    dia = "Ø" if fcf.get("diameter_zone") else ""
    tol = fcf.get("tolerance", "?")
    tol_s = f"{tol:.3f}".rstrip("0").rstrip(".") if isinstance(tol, (int, float)) else str(tol)
    if "." not in tol_s and isinstance(tol, (int, float)):
        tol_s = f"{tol:.2f}"
    mod = MODIFIER_SYMBOLS.get(fcf.get("modifier"), "")
    proj = ""
    if fcf.get("projected_height"):
        proj = f" Ⓟ{fcf['projected_height']}"
    segs = [sym, f"{dia}{tol_s}{mod}{proj}".strip()]
    for d in fcf.get("datums", []):
        if isinstance(d, str):
            segs.append(d)
        else:
            dmod = MODIFIER_SYMBOLS.get(d.get("modifier"), "")
            segs.append(f"{d.get('label', '?')}{dmod}")
    top_str = "[" + " | ".join(segs) + "]"
    lower = fcf.get("lower_segment")
    if isinstance(lower, dict):
        l_copy = dict(lower)
        l_copy.setdefault("characteristic", ch)
        return f"{top_str} / {_fmt_fcf(l_copy)}"
    return top_str


def lint_scheme(scheme: dict[str, Any]) -> dict[str, Any]:
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    def err(code: str, msg: str, ref: str = "scheme") -> None:
        errors.append({"severity": "ERROR", "code": code, "ref": ref, "message": msg})

    def warn(code: str, msg: str, ref: str = "scheme") -> None:
        warnings.append({"severity": "WARNING", "code": code, "ref": ref, "message": msg})

    standard = scheme.get("standard", "ASME_Y14_5_2018")
    if standard not in ("ASME_Y14_5_2018", "ISO_GPS_1101"):
        err("STANDARD_UNKNOWN", f"Unsupported standard '{standard}'. Use ASME_Y14_5_2018 or ISO_GPS_1101.")

    units = scheme.get("units", "mm")
    if units not in ("mm", "in"):
        err("UNITS_INVALID", f"Unsupported units '{units}'. Use 'mm' or 'in'.")

    process = scheme.get("process", "cnc_mill")
    if process not in PROCESS_FLOORS_MM:
        warn("PROCESS_UNKNOWN", f"Process '{process}' not in capability table; skipping process floor checks.")

    rule1 = scheme.get("rule1_envelope", standard == "ASME_Y14_5_2018")
    if standard == "ASME_Y14_5_2018" and rule1 is False:
        warn("RULE1_OVERRIDDEN", "ASME Y14.5-2018 defaults to Rule #1 (Envelope Principle); ensure Independency (I) note is shown on drawing.")
    if standard == "ISO_GPS_1101" and rule1 is True:
        warn("ISO_ENVELOPE_NOTE", "ISO 8015 defaults to Independency; ensure Envelope (E) modifier or ISO 8015 override note is shown.")

    nominal_mode = scheme.get("nominal_mode")
    if nominal_mode not in ("mean_of_tolerance", "basic_nominal"):
        err("NOMINAL_MODE_INVALID", f"nominal_mode must be 'mean_of_tolerance' or 'basic_nominal' (got '{nominal_mode}').")

    if not scheme.get("general_tolerance"):
        warn("MISSING_GENERAL_TOL", "No general_tolerance specified; ASME Y14.5-2018 recommends a general surface profile note.")

    # --- Datums ---
    datums_list = scheme.get("datums", [])
    datum_map: dict[str, dict[str, Any]] = {}
    if not datums_list:
        err("NO_DATUMS", "Datum Reference Frame is empty. Define at least Primary Datum A.")
    for idx, d in enumerate(datums_list):
        lbl = str(d.get("label", "")).strip()
        ref = f"datum:{lbl or idx}"
        if not lbl or not re.fullmatch(r"[A-Z]{1,2}", lbl):
            err("DATUM_LABEL_INVALID", f"Datum label '{lbl}' must be 1-2 uppercase letters.", ref)
        if any(ch in FORBIDDEN_DATUM_LETTERS for ch in lbl):
            err("DATUM_LETTER_FORBIDDEN", f"Datum label '{lbl}' uses I, O, or Q (prohibited by ASME Y14.5-2018).", ref)
        if lbl in datum_map:
            err("DATUM_DUPLICATE", f"Duplicate datum label '{lbl}'.", ref)
        datum_map[lbl] = d
        if not d.get("cad_ref"):
            warn("DATUM_NO_CAD_REF", f"Datum '{lbl}' has no cad_ref mapping it to a 3D plane/axis.", ref)

    if len(datum_map) < 3:
        warn("INCOMPLETE_DRF", f"Only {len(datum_map)} datum(s) defined; verify whether a full 3-2-1 DRF (A|B|C) is needed.")

    # --- Features & FCFs ---
    features = scheme.get("features", [])
    if not features:
        warn("NO_FEATURES", "No controlled features defined in gdt_scheme.json.")

    unit_scale = 25.4 if units == "in" else 1.0

    for feat in features:
        fid = feat.get("id", feat.get("name", "unknown"))
        ftype = feat.get("feature_type", "surface")
        is_fos = bool(feat.get("is_fos", ftype in ("hole", "pin", "slot", "tab", "shaft", "boss")))
        size = feat.get("size")
        size_tol_band: float | None = None
        if isinstance(size, dict):
            tp = float(size.get("tol_plus", 0.0))
            tm = float(size.get("tol_minus", 0.0))
            if tp < 0 or tm < 0:
                err("SIZE_TOL_SIGN", "tol_plus and tol_minus should be non-negative magnitudes (e.g., +0.05 / -0.02 -> tol_plus=0.05, tol_minus=0.02).", f"feature:{fid}")
            size_tol_band = abs(tp) + abs(tm)
            if process in ("fdm", "sla", "laser") and nominal_mode == "basic_nominal" and abs(tp - tm) > 1e-6:
                warn("DIRECT_FAB_ASYMMETRIC", f"Direct-to-fabricate process '{process}' uses basic_nominal with asymmetric size tolerance; consider mean_of_tolerance.", f"feature:{fid}")

        fcfs = feat.get("fcfs", [])
        # Collect tolerances by category for refinement hierarchy checks
        pos_by_primary: dict[str, float] = {}
        ori_by_primary: dict[str, list[tuple[str, float]]] = {}
        form_tols: list[tuple[str, float]] = []

        for f_idx, fcf in enumerate(fcfs):
            ref = f"feature:{fid}.fcf[{f_idx}]"
            ch = fcf.get("characteristic", "")
            if ch not in CHARACTERISTICS:
                err("FCF_UNKNOWN_CHAR", f"Unknown geometric characteristic '{ch}'.", ref)
                continue
            meta = CHARACTERISTICS[ch]
            cat = meta["category"]

            # 2018 deprecation check
            if standard == "ASME_Y14_5_2018" and meta["iso_only"]:
                err(
                    "ASME_2018_DEPRECATED",
                    f"'{ch}' was removed in ASME Y14.5-2018. Replace with 'position' (for FOS coaxiality/symmetry) or 'circular_runout'/'total_runout'/'profile_surface'.",
                    ref,
                )

            # Tolerance value check
            tol = fcf.get("tolerance")
            mod = fcf.get("modifier")
            if not isinstance(tol, (int, float)) or tol < 0:
                err("FCF_TOL_INVALID", f"FCF tolerance must be a non-negative number (got {tol}).", ref)
                continue
            if tol == 0 and mod not in ("MMC", "LMC"):
                err("FCF_ZERO_TOL_NEEDS_MMC", "Zero geometric tolerance (0.0) is only valid with MMC or LMC modifier.", ref)

            # Diameter zone check
            dia = bool(fcf.get("diameter_zone", False))
            if dia and meta["dia_zone"] == "forbidden":
                err("FCF_DIA_FORBIDDEN", f"Diameter zone (Ø) is not allowed on '{ch}'.", ref)
            if not dia and ch == "position" and ftype in ("hole", "pin", "shaft", "cylinder", "boss"):
                warn("FCF_DIA_RECOMMENDED", f"Cylindrical feature '{fid}' position callout has diameter_zone=false; circular Ø zone is standard.", ref)

            # Feature material condition modifier check
            if mod not in (None, "", "RFS", "MMC", "LMC"):
                err("FCF_MOD_INVALID", f"Invalid feature modifier '{mod}'. Use null/RFS, MMC, or LMC.", ref)
            if mod in ("MMC", "LMC"):
                if meta["mat_mod"] == "forbidden":
                    err("FCF_MOD_FORBIDDEN", f"Material condition modifier '{mod}' is prohibited on '{ch}'.", ref)
                elif not is_fos:
                    err("FCF_MOD_NON_FOS", f"Material condition modifier '{mod}' applies ONLY to Features of Size (is_fos=true), not '{ftype}'.", ref)

            # Projected tolerance zone check
            proj_h = fcf.get("projected_height")
            if proj_h is not None:
                if not isinstance(proj_h, (int, float)) or proj_h <= 0:
                    err("FCF_PROJ_INVALID", f"projected_height must be > 0 (got {proj_h}).", ref)
                if ch not in ("position", "perpendicularity", "angularity"):
                    err("FCF_PROJ_FORBIDDEN", f"Projected tolerance zone (P) is only valid on position, perpendicularity, or angularity (not '{ch}').", ref)

            # Datums check
            raw_datums = fcf.get("datums", [])
            if meta["datums"] == "forbidden" and len(raw_datums) > 0:
                err("FORM_WITH_DATUM", f"Form control '{ch}' cannot reference datums ({raw_datums}).", ref)
            if meta["datums"] == "required" and len(raw_datums) == 0:
                err("MISSING_DATUM", f"'{ch}' requires at least one datum reference.", ref)

            seen_d: set[str] = set()
            datum_labels: list[str] = []
            for d_entry in raw_datums:
                if isinstance(d_entry, str):
                    dlbl, dmod = d_entry, None
                else:
                    dlbl, dmod = d_entry.get("label", ""), d_entry.get("modifier")
                datum_labels.append(dlbl)
                if dlbl not in datum_map:
                    err("DATUM_UNDEFINED", f"FCF references undefined datum '{dlbl}'.", ref)
                if dlbl in seen_d:
                    err("DATUM_DUPLICATE_IN_FCF", f"Datum '{dlbl}' is repeated in the same FCF segment.", ref)
                seen_d.add(dlbl)
                if dmod not in (None, "", "RMB", "MMB", "LMB"):
                    err("DATUM_MOD_INVALID", f"Invalid datum modifier '{dmod}'. Use null/RMB, MMB, or LMB.", ref)
                if dmod in ("MMB", "LMB") and dlbl in datum_map:
                    d_is_fos = bool(datum_map[dlbl].get("is_fos", False))
                    if not d_is_fos:
                        err("DATUM_MOD_NON_FOS", f"Datum modifier '{dmod}' applied to non-FOS datum '{dlbl}' (plane surfaces cannot take MMB/LMB).", ref)

            # Composite / lower segment validation
            lower = fcf.get("lower_segment")
            if isinstance(lower, dict):
                ltol = lower.get("tolerance")
                if not isinstance(ltol, (int, float)) or ltol <= 0 or ltol >= tol:
                    err("COMPOSITE_TOL_ORDER", f"Lower segment tolerance ({ltol}) must be > 0 and strictly less than upper segment ({tol}).", ref)
                ldatums = [x if isinstance(x, str) else x.get("label", "") for x in lower.get("datums", [])]
                if len(ldatums) > len(datum_labels) or datum_labels[: len(ldatums)] != ldatums:
                    err("COMPOSITE_DATUM_ORDER", f"Lower segment datums {ldatums} must be a leading subset of upper segment datums {datum_labels}.", ref)

            # Track for refinement hierarchy checks
            if cat == "form":
                form_tols.append((ch, float(tol)))
            elif cat == "orientation" and datum_labels:
                ori_by_primary.setdefault(datum_labels[0], []).append((ch, float(tol)))
            elif ch == "position" and datum_labels:
                p = datum_labels[0]
                pos_by_primary[p] = min(pos_by_primary.get(p, float("inf")), float(tol))

            # Process capability floor check
            if process in PROCESS_FLOORS_MM and not fcf.get("secondary_op", False) and tol > 0:
                floor_mm = PROCESS_FLOORS_MM[process].get(cat, 0.0)
                tol_mm = float(tol) * unit_scale
                if tol_mm < floor_mm - 1e-9:
                    warn(
                        "TIGHTER_THAN_PROCESS",
                        f"{_fmt_fcf(fcf)} ({tol_mm:.3f} mm) is tighter than '{process}' baseline floor ({floor_mm:.3f} mm) for {cat}. Relax tolerance or mark 'secondary_op': true (e.g., reaming/grinding).",
                        ref,
                    )

        # Refinement hierarchy checks on this feature
        if rule1 and is_fos and size_tol_band is not None and size_tol_band > 0:
            for ch, ftol in form_tols:
                if ftol >= size_tol_band - 1e-9:
                    err(
                        "FORM_EXCEEDS_RULE1",
                        f"Form control '{ch}' ({ftol}) >= size tolerance band ({size_tol_band:.4f}); under Rule #1, form is already bounded by size limits so a form refinement must be strictly smaller.",
                        f"feature:{fid}",
                    )
        for prim, oris in ori_by_primary.items():
            if prim in pos_by_primary:
                ptol = pos_by_primary[prim]
                for ch, otol in oris:
                    if otol >= ptol - 1e-9:
                        err(
                            "ORIENTATION_EXCEEDS_LOCATION",
                            f"Orientation '{ch}' ({otol}) to Datum '{prim}' must be strictly tighter than Position ({ptol}) to the same datum.",
                            f"feature:{fid}",
                        )

    return {
        "valid": len(errors) == 0,
        "standard": standard,
        "process": process,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Fastener True Position Calculator
# ---------------------------------------------------------------------------

def calc_fastener(
    mode: str,
    hole_mmc: float,
    fastener_mmc: float,
    hole_lmc: float | None = None,
    projected_h: float | None = None,
    split: float = 0.5,
) -> dict[str, Any]:
    clearance = hole_mmc - fastener_mmc
    if clearance < 0:
        raise ValueError(f"Interference at MMC: hole_mmc ({hole_mmc}) < fastener_mmc ({fastener_mmc}).")
    bonus_max = (hole_lmc - hole_mmc) if hole_lmc is not None else None
    if bonus_max is not None and bonus_max < 0:
        raise ValueError(f"hole_lmc ({hole_lmc}) must be >= hole_mmc ({hole_mmc}).")

    if mode == "floating":
        t_pos = clearance
        res: dict[str, Any] = {
            "mode": "floating",
            "formula": "T = H_MMC - F_MMC",
            "hole_mmc_mm": round(hole_mmc, 4),
            "fastener_mmc_mm": round(fastener_mmc, 4),
            "position_tol_mmc_mm": round(t_pos, 4),
            "virtual_condition_mm": round(hole_mmc - t_pos, 4),
            "fcf_example": f"[⌖ | Ø{t_pos:.3f}Ⓜ | A | B | C]",
        }
        if bonus_max is not None:
            res["max_bonus_mm"] = round(bonus_max, 4)
            res["total_tol_at_lmc_mm"] = round(t_pos + bonus_max, 4)
        return res

    # Fixed fastener
    if not (0.0 < split < 1.0):
        raise ValueError("split must be strictly between 0 and 1 (default 0.5).")
    t_clear = clearance * split
    t_thread = clearance * (1.0 - split)
    proj_note = f" Ⓟ{projected_h:g}" if projected_h else " (ADD Ⓟ >= max mating part thickness!)"
    res = {
        "mode": "fixed",
        "formula": "T_clearance + T_threaded = H_MMC - F_MMC",
        "hole_mmc_mm": round(hole_mmc, 4),
        "fastener_mmc_mm": round(fastener_mmc, 4),
        "total_clearance_mm": round(clearance, 4),
        "clearance_hole_pos_tol_mmc_mm": round(t_clear, 4),
        "threaded_hole_pos_tol_mmc_mm": round(t_thread, 4),
        "clearance_hole_vc_mm": round(hole_mmc - t_clear, 4),
        "threaded_hole_vc_mm": round(fastener_mmc + t_thread, 4),
        "fcf_clearance_part": f"[⌖ | Ø{t_clear:.3f}Ⓜ | A | B | C]",
        "fcf_threaded_part": f"[⌖ | Ø{t_thread:.3f}Ⓜ{proj_note} | A | B | C]",
    }
    if bonus_max is not None:
        res["clearance_hole_max_bonus_mm"] = round(bonus_max, 4)
        res["clearance_hole_total_at_lmc_mm"] = round(t_clear + bonus_max, 4)
    return res


# ---------------------------------------------------------------------------
# Virtual Condition / Resultant Condition / Bonus Calculator
# ---------------------------------------------------------------------------

def calc_vc(
    fos_type: str,
    nominal: float,
    tol_plus: float,
    tol_minus: float,
    geo_tol: float,
    modifier: str,
    actual_size: float | None = None,
) -> dict[str, Any]:
    s_max = nominal + abs(tol_plus)
    s_min = nominal - abs(tol_minus)
    if fos_type == "internal":
        mmc, lmc = s_min, s_max
        if modifier == "MMC":
            vc = mmc - geo_tol
            rc = lmc + geo_tol + (lmc - mmc)
            inner_b, outer_b = vc, rc
        elif modifier == "LMC":
            vc = lmc + geo_tol
            rc = mmc - geo_tol - (lmc - mmc)
            inner_b, outer_b = rc, vc
        else:  # RFS
            vc = mmc - geo_tol
            rc = lmc + geo_tol
            inner_b, outer_b = vc, rc
    else:  # external
        mmc, lmc = s_max, s_min
        if modifier == "MMC":
            vc = mmc + geo_tol
            rc = lmc - geo_tol - (mmc - lmc)
            inner_b, outer_b = rc, vc
        elif modifier == "LMC":
            vc = lmc - geo_tol
            rc = mmc + geo_tol + (mmc - lmc)
            inner_b, outer_b = vc, rc
        else:  # RFS
            vc = mmc + geo_tol
            rc = lmc - geo_tol
            inner_b, outer_b = rc, vc

    max_bonus = abs(lmc - mmc) if modifier in ("MMC", "LMC") else 0.0
    out: dict[str, Any] = {
        "fos_type": fos_type,
        "modifier": modifier,
        "nominal_mm": round(nominal, 5),
        "size_min_mm": round(s_min, 5),
        "size_max_mm": round(s_max, 5),
        "mmc_mm": round(mmc, 5),
        "lmc_mm": round(lmc, 5),
        "geo_tol_mm": round(geo_tol, 5),
        "virtual_condition_mm": round(vc, 5),
        "resultant_condition_mm": round(rc, 5),
        "inner_boundary_mm": round(inner_b, 5),
        "outer_boundary_mm": round(outer_b, 5),
        "max_bonus_tol_mm": round(max_bonus, 5),
    }
    if actual_size is not None:
        in_size_spec = (s_min - 1e-9) <= actual_size <= (s_max + 1e-9)
        if modifier == "MMC":
            bonus = abs(actual_size - mmc)
        elif modifier == "LMC":
            bonus = abs(lmc - actual_size)
        else:
            bonus = 0.0
        out["actual_size_mm"] = round(actual_size, 5)
        out["actual_in_size_spec"] = in_size_spec
        out["bonus_at_actual_mm"] = round(bonus, 5)
        out["total_allowable_geo_tol_mm"] = round(geo_tol + bonus, 5)
    return out


# ---------------------------------------------------------------------------
# 1D Tolerance Stack-Up Solver (WC, RSS, Modified RSS, Monte Carlo)
# ---------------------------------------------------------------------------

def solve_stackup(su: dict[str, Any], mc_samples: int = 50000, seed: int = 42) -> dict[str, Any]:
    contributors = su.get("contributors", [])
    if not contributors:
        raise ValueError(f"Stack-up '{su.get('name', '?')}' has no contributors.")

    nom_gap = 0.0
    wc_tol = 0.0
    sum_var_rss = 0.0
    items = []
    for c in contributors:
        sign = 1 if float(c.get("sign", 1)) >= 0 else -1
        nom = float(c["nominal"])
        # Support either symmetric tol or asymmetric (tol_plus, tol_minus)
        if "tol" in c:
            half_tol = abs(float(c["tol"]))
            mean_val = nom
        else:
            tp = abs(float(c.get("tol_plus", 0.0)))
            tm = abs(float(c.get("tol_minus", 0.0)))
            mean_val = nom + (tp - tm) / 2.0
            half_tol = (tp + tm) / 2.0
        dist = str(c.get("distribution", "normal")).lower()
        nom_gap += sign * mean_val
        wc_tol += half_tol
        sum_var_rss += half_tol ** 2
        items.append({
            "name": c.get("name", "unnamed"),
            "sign": sign,
            "mean": mean_val,
            "half_tol": half_tol,
            "distribution": dist,
        })

    rss_tol = math.sqrt(sum_var_rss)
    mrss_tol = 1.5 * rss_tol

    # Variance sensitivity %
    sens = []
    for it in items:
        pct = (100.0 * (it["half_tol"] ** 2) / sum_var_rss) if sum_var_rss > 0 else 0.0
        sens.append({
            "name": it["name"],
            "sign": "+" if it["sign"] > 0 else "-",
            "mean": round(it["mean"], 4),
            "half_tol": round(it["half_tol"], 4),
            "rss_variance_pct": round(pct, 1),
        })

    # Seeded Monte Carlo
    rng = random.Random(seed)
    t_min = su.get("target_min")
    t_max = su.get("target_max")
    samples: list[float] = []
    out_of_spec = 0
    for _ in range(mc_samples):
        g = 0.0
        for it in items:
            ht = it["half_tol"]
            if ht == 0:
                delta = 0.0
            elif it["distribution"] == "uniform":
                delta = rng.uniform(-ht, ht)
            else:
                delta = rng.gauss(0.0, ht / 3.0)
            g += it["sign"] * (it["mean"] + delta)
        samples.append(g)
        if (t_min is not None and g < t_min) or (t_max is not None and g > t_max):
            out_of_spec += 1

    samples.sort()
    mc_mean = sum(samples) / mc_samples
    mc_p0135 = samples[int(0.00135 * mc_samples)]
    mc_p99865 = samples[int(0.99865 * mc_samples)]
    mc_yield_pct = 100.0 * (1.0 - out_of_spec / mc_samples)

    wc_min, wc_max = nom_gap - wc_tol, nom_gap + wc_tol
    rss_min, rss_max = nom_gap - rss_tol, nom_gap + rss_tol
    mrss_min, mrss_max = nom_gap - mrss_tol, nom_gap + mrss_tol

    def _check(lo: float, hi: float) -> bool:
        ok_lo = True if t_min is None else (lo >= t_min - 1e-9)
        ok_hi = True if t_max is None else (hi <= t_max + 1e-9)
        return ok_lo and ok_hi

    wc_pass = _check(wc_min, wc_max)
    rss_pass = _check(rss_min, rss_max)
    mrss_pass = _check(mrss_min, mrss_max)

    if wc_pass:
        verdict = "PASS_WC"
    elif mrss_pass:
        verdict = "PASS_MRSS_ONLY"
    elif rss_pass:
        verdict = "PASS_RSS_ONLY"
    else:
        verdict = "FAIL"

    return {
        "id": su.get("id", "SU-01"),
        "name": su.get("name", "Stack-Up"),
        "units": su.get("units", "mm"),
        "target_min": t_min,
        "target_max": t_max,
        "nominal": round(nom_gap, 4),
        "worst_case": {"tol": round(wc_tol, 4), "min": round(wc_min, 4), "max": round(wc_max, 4), "pass": wc_pass},
        "rss_3sigma": {"tol": round(rss_tol, 4), "min": round(rss_min, 4), "max": round(rss_max, 4), "pass": rss_pass},
        "modified_rss_1_5x": {"tol": round(mrss_tol, 4), "min": round(mrss_min, 4), "max": round(mrss_max, 4), "pass": mrss_pass},
        "monte_carlo": {
            "samples": mc_samples,
            "mean": round(mc_mean, 4),
            "p0_135": round(mc_p0135, 4),
            "p99_865": round(mc_p99865, 4),
            "yield_pct": round(mc_yield_pct, 3),
        },
        "verdict": verdict,
        "contributors": sens,
    }


# ---------------------------------------------------------------------------
# Markdown Generator
# ---------------------------------------------------------------------------

def render_markdown(scheme: dict[str, Any]) -> str:
    lines: list[str] = []
    std = scheme.get("standard", "ASME_Y14_5_2018")
    units = scheme.get("units", "mm")
    tier = scheme.get("rigor_tier", 2)
    gov = scheme.get("governance", "collaborative")
    proc = scheme.get("process", "cnc_mill")
    nom_mode = scheme.get("nominal_mode", "basic_nominal")
    gt = scheme.get("general_tolerance", {})

    lines.append(f"### GD&T Specification — {scheme.get('part_name', 'Part')}")
    lines.append(
        f"- **Standard:** `{std}` | **Units:** `{units}` | **Projection:** `{scheme.get('projection', 'third_angle')}` | "
        f"**Tier {tier}** (`{gov}`) | **Process:** `{proc}` | **3D Nominal Mode:** `{nom_mode}`"
    )
    if gt:
        lines.append(f"- **General Tolerance:** {gt.get('note', json.dumps(gt))}")
    lines.append("")

    lines.append("#### Datum Reference Frame (3-2-1)")
    lines.append("| Datum | Precedence | Feature Description | 3D CAD Reference | DOF Constrained |")
    lines.append("| :---: | :---: | :--- | :--- | :--- |")
    for d in scheme.get("datums", []):
        lines.append(
            f"| **{d.get('label', '?')}** | {d.get('precedence', '')} | {d.get('feature', '')} | "
            f"`{d.get('cad_ref', '')}` | {d.get('dof_constrained', '')} |"
        )
    lines.append("")

    lines.append("#### Feature Control Frame (FCF) Register")
    lines.append("| ID | Feature | Size & Limits | Basic Dims | Feature Control Frame(s) |")
    lines.append("| :--- | :--- | :--- | :--- | :--- |")
    for feat in scheme.get("features", []):
        sz = feat.get("size")
        if isinstance(sz, dict):
            qty = f"{sz['qty']}× " if sz.get("qty", 1) > 1 else ""
            pref = sz.get("prefix", "")
            nom = sz.get("nominal", "")
            tp = sz.get("tol_plus", 0.0)
            tm = sz.get("tol_minus", 0.0)
            iso = f" ({sz['iso_fit']})" if sz.get("iso_fit") else ""
            if abs(tp - tm) < 1e-9:
                sz_s = f"`{qty}{pref}{nom:g} ±{tp:g}{iso}`"
            else:
                sz_s = f"`{qty}{pref}{nom:g} +{tp:g}/-{tm:g}{iso}`"
        else:
            sz_s = "—"
        bdims = ", ".join(f"`[{b}]`" for b in feat.get("basic_dims", [])) or "—"
        fcfs_s = "<br>".join(f"`{_fmt_fcf(f)}`" for f in feat.get("fcfs", [])) or "General Profile"
        lines.append(f"| {feat.get('id', '')} | {feat.get('name', '')} | {sz_s} | {bdims} | {fcfs_s} |")
    lines.append("")

    stackups = scheme.get("stackups", [])
    if stackups:
        lines.append("#### 1D Tolerance Stack-Up Summary")
        lines.append("| ID | Stack-Up | Target | Nominal | Worst-Case | RSS (3σ) | Mod. RSS (1.5×) | MC Yield | Verdict |")
        lines.append("| :--- | :--- | :--- | ---: | :--- | :--- | :--- | ---: | :---: |")
        for su in stackups:
            r = solve_stackup(su)
            tgt = f"[{r['target_min']}, {r['target_max']}]"
            wc = f"{r['worst_case']['min']}..{r['worst_case']['max']}"
            rss = f"{r['rss_3sigma']['min']}..{r['rss_3sigma']['max']}"
            mrss = f"{r['modified_rss_1_5x']['min']}..{r['modified_rss_1_5x']['max']}"
            lines.append(
                f"| {r['id']} | {r['name']} | `{tgt}` | `{r['nominal']}` | `{wc}` | `{rss}` | `{mrss}` | "
                f"`{r['monte_carlo']['yield_pct']:.2f}%` | **{r['verdict']}** |"
            )
        lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="CAD Studio GD&T Linter, Calculators & Stack-Up Engine")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_lint = sub.add_parser("lint", help="Lint gdt_scheme.json against ASME Y14.5-2018 / ISO GPS rules")
    p_lint.add_argument("scheme", type=Path, help="Path to gdt_scheme.json")
    p_lint.add_argument("--json", action="store_true", help="Output JSON only")

    p_fast = sub.add_parser("fastener", help="Floating or fixed fastener true-position calculator")
    p_fast.add_argument("--mode", choices=("floating", "fixed"), required=True)
    p_fast.add_argument("--hole-mmc", type=float, required=True)
    p_fast.add_argument("--fastener-mmc", type=float, required=True)
    p_fast.add_argument("--hole-lmc", type=float, default=None)
    p_fast.add_argument("--projected", type=float, default=None, help="Mating thickness for fixed-fastener (P)")
    p_fast.add_argument("--split", type=float, default=0.5, help="Fraction of clearance to clearance hole (fixed mode)")

    p_fit = sub.add_parser("fit", help="ISO 286 hole/shaft limits & fits calculator")
    p_fit.add_argument("--nominal", type=float, required=True, help="Nominal diameter in mm (0 < D <= 500)")
    p_fit.add_argument("--hole", type=str, required=True, help="Hole tolerance zone (e.g. H7, H8)")
    p_fit.add_argument("--shaft", type=str, required=True, help="Shaft tolerance zone (e.g. g6, h6, p6)")

    p_vc = sub.add_parser("vc", help="Virtual Condition, Resultant Condition & bonus tolerance")
    p_vc.add_argument("--type", dest="fos_type", choices=("internal", "external"), required=True)
    p_vc.add_argument("--nominal", type=float, required=True)
    p_vc.add_argument("--tol-plus", type=float, required=True)
    p_vc.add_argument("--tol-minus", type=float, required=True)
    p_vc.add_argument("--geo-tol", type=float, required=True)
    p_vc.add_argument("--modifier", choices=("MMC", "LMC", "RFS"), default="MMC")
    p_vc.add_argument("--actual-size", type=float, default=None)

    p_su = sub.add_parser("stackup", help="Solve 1D tolerance stack-ups from gdt_scheme.json")
    p_su.add_argument("scheme", type=Path, help="Path to gdt_scheme.json (or standalone stackup JSON)")
    p_su.add_argument("--samples", type=int, default=50000)
    p_su.add_argument("--seed", type=int, default=42)

    p_md = sub.add_parser("markdown", help="Generate Markdown GD&T tables for DESIGN_SPEC.md")
    p_md.add_argument("scheme", type=Path, help="Path to gdt_scheme.json")
    p_md.add_argument("--out", type=Path, default=None, help="Optional output markdown file")

    args = parser.parse_args()

    if args.cmd == "lint":
        data = json.loads(args.scheme.read_text(encoding="utf-8"))
        res = lint_scheme(data)
        print(json.dumps(res, indent=2))
        return 0 if res["valid"] else 1

    if args.cmd == "fastener":
        res = calc_fastener(args.mode, args.hole_mmc, args.fastener_mmc, args.hole_lmc, args.projected, args.split)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "fit":
        hole = compute_iso_zone(args.nominal, args.hole)
        shaft = compute_iso_zone(args.nominal, args.shaft)
        if hole["kind"] != "hole" or shaft["kind"] != "shaft":
            raise ValueError("--hole must be uppercase (e.g., H7) and --shaft lowercase (e.g., g6).")
        min_clear_um = round(hole["lower_um"] - shaft["upper_um"], 2)
        max_clear_um = round(hole["upper_um"] - shaft["lower_um"], 2)
        if min_clear_um >= 0:
            fit_class = "Clearance Fit"
        elif max_clear_um <= 0:
            fit_class = "Interference Fit"
        else:
            fit_class = "Transition Fit"
        res = {
            "fit": f"Ø{args.nominal:g} {args.hole}/{args.shaft}",
            "classification": fit_class,
            "hole": hole,
            "shaft": shaft,
            "min_clearance_um": min_clear_um,
            "max_clearance_um": max_clear_um,
            "min_clearance_mm": round(min_clear_um / 1000.0, 5),
            "max_clearance_mm": round(max_clear_um / 1000.0, 5),
        }
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "vc":
        res = calc_vc(
            args.fos_type, args.nominal, args.tol_plus, args.tol_minus, args.geo_tol, args.modifier, args.actual_size
        )
        print(json.dumps(res, indent=2))
        return 0

    if args.cmd == "stackup":
        data = json.loads(args.scheme.read_text(encoding="utf-8"))
        sus = data.get("stackups", [data] if "contributors" in data else [])
        results = [solve_stackup(s, mc_samples=args.samples, seed=args.seed) for s in sus]
        print(json.dumps({"stackups": results}, indent=2))
        any_fail = any(r["verdict"] == "FAIL" for r in results)
        return 1 if any_fail else 0

    if args.cmd == "markdown":
        data = json.loads(args.scheme.read_text(encoding="utf-8"))
        md = render_markdown(data)
        if args.out:
            args.out.write_text(md, encoding="utf-8")
        else:
            print(md)
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
