---
name: gdt-tolerancing
description: >-
  Full-lifecycle Geometric Dimensioning and Tolerancing (GD&T) workflow
  following ASME Y14.5-2018 (primary, metric mm, Rule #1 Envelope Principle) and
  ISO GPS (ISO 1101/8015, supported on request). Covers 3-2-1 Datum Reference
  Frames, process-calibrated Feature Control Frames, deterministic tolerance
  stack-ups (WC/RSS/Monte Carlo), ISO 286 fits, fastener true-position, MMC/LMC
  virtual condition math, FCF rule linting, datum-first 3D CAD conventions, and
  vector 2D GD&T drawing generation/overlays.
---

# GD&T & Tolerance Engineering Workflow

Every part designed in CAD Studio carries a **full, process-calibrated GD&T scheme** from day one so prototypes mature seamlessly into production hardware without re-datuming. What scales across rigor tiers is **human involvement**, not GD&T validity.

- **Primary Standard:** **ASME Y14.5-2018** (metric `mm` / `deg`, Rule #1 Envelope Principle, RFS default, third-angle projection).
- **Secondary Standard (on request):** **ISO GPS** (`ISO 1101`, `ISO 8015` Independency Principle, `ISO 286`, `ISO 22081` / `ISO 2768`, first-angle or specified projection).
- Consult [asme-y14-5-and-iso-gps.md](./references/asme-y14-5-and-iso-gps.md) for standard rules and process-capability calibration, and [schema-and-examples.md](./references/schema-and-examples.md) for the exact `gdt_scheme.json` format.

---

## Step 1: Match Human Involvement to Rigor Tier

Every tier produces a validated `gdt_scheme.json`, a readable GD&T summary in `DESIGN_SPEC.md`, and a datum-aligned 3D model. Governance scales as follows:

| Rigor Tier | GD&T Depth | Human Involvement | 2D GD&T Drawing Sheet |
| :--- | :--- | :--- | :--- |
| **Tier 1 — Quick Prototype** | Full, process-calibrated DRF (`A\|B\|C`), FCFs, general profile note, fastener/fit math, linter pass | **Agent-led `[AFK]`:** Agent derives all GD&T automatically, tags `[AGENT-DERIVED]`, and presents a concise summary for optional override | **On-demand** (always generate `gdt_scheme.json`; render 2D sheet if requested) |
| **Tier 2 — Standard Engineering** | Full DRF, critical mating FCFs, general profile note, fastener/fit math, 1D stack-ups on critical gaps, linter pass | **Collaborative:** Agent proposes complete scheme; human reviews & approves **DRF (`A\|B\|C`) and critical mating FCFs/stack-ups** while agent handles secondary/general callouts | **Automatic** for machined, fabricated, or assembly releases (optional for quick FDM checks) |
| **Tier 3 — Formal / Systems** | Complete Y14.5-2018 or ISO GPS scheme: full FCF register, datum precedence & Datum Feature Simulators, MMB/LMB datum shift, composite vs multi-segment frames, WC + RSS + Monte Carlo stack-ups, VC/RC audit, CMM/functional-gage plan | **Human-led `[HITL]`:** Walk human through every GD&T branch (using your interactive question tool or structured prompts) and lock sign-off in `DESIGN_SPEC.md` / `gdt_scheme.json` | **Automatic** (full annotated 2D drawing + standalone GD&T Control Sheet) |

> **Process Calibration Rule (Never Fake CNC Precision on FDM):** Never slap `0.05 mm` CNC tolerances onto a 3D-printed prototype. Always calibrate auto-derived FCFs to the manufacturing process capability table in [asme-y14-5-and-iso-gps.md](./references/asme-y14-5-and-iso-gps.md) unless a secondary machining operation is explicitly specified (`"secondary_op": true`).

---

## Step 2: Establish the 3-2-1 Datum Reference Frame (DRF)

Define datums strictly from **functional assembly intent** (how the part actually locates and seats in the assembly), NOT arbitrary CAD box edges:
1. **Primary Datum `A`** (constrains **3 DOF**: 1 translation, 2 rotations): Largest/stiffest primary seating plane (or primary axis for cylindrical/rotational parts). Add a **Flatness** (`⏥`) control to Datum `A` (or Cylindricity/Runout for an axis datum).
2. **Secondary Datum `B`** (constrains **2 DOF**: 1 translation, 1 rotation): Secondary locating face or primary precision bore/pin perpendicular to `A`. Control `B` relative to `A` (e.g., **Perpendicularity** `⊥ | t | A`).
3. **Tertiary Datum `C`** (constrains **1 DOF**: final translation or clock/anti-rotation): Third locating stop, dowel pin, or slot. Control `C` relative to `A|B` (e.g., **Perpendicularity** or **Position** `⌖ | Øt Ⓜ | A | B`).
4. **Record in `GLOSSARY.md` / `PROJECT_MAP.md` (multi-part):** Ensure mating parts share aligned master datums so assembly stack-ups don't introduce unnecessary datum transformations.

---

## Step 3: Author `gdt_scheme.json` & Run Deterministic Math

Write `gdt_scheme.json` in the part/project directory (see [schema-and-examples.md](./references/schema-and-examples.md)). Never rely on mental arithmetic for tolerance math — run the bundled pure-Python CLI `scripts/gdt_tools.py` (resolve `scripts/...` relative to this skill's directory):

```bash
GDT=scripts/gdt_tools.py

# 1. Lint all ASME Y14.5-2018 / ISO GPS rules + process-capability bounds
python3 "$GDT" lint gdt_scheme.json

# 2. Fastener true-position calculator (floating or fixed)
python3 "$GDT" fastener --mode floating --hole-mmc 4.4 --fastener-mmc 4.0
python3 "$GDT" fastener --mode fixed --hole-mmc 4.5 --fastener-mmc 4.0 --projected 12.0

# 3. ISO 286 limits & fits lookup (hole-basis or shaft-basis)
python3 "$GDT" fit --nominal 22.0 --hole H7 --shaft g6

# 4. Virtual Condition / Resultant Condition / Bonus Tolerance
python3 "$GDT" vc --type internal --nominal 10.0 --tol-plus 0.05 --tol-minus 0.00 --geo-tol 0.15 --modifier MMC

# 5. 1D Tolerance Stack-Up (WC, RSS, Modified RSS 1.5×, Monte Carlo N=50k)
python3 "$GDT" stackup gdt_scheme.json

# 6. Export clean Markdown tables directly into DESIGN_SPEC.md
python3 "$GDT" markdown gdt_scheme.json
```

**Zero-Error Linter Gate:** Fix every `ERROR` from `gdt_tools.py lint` before moving to CAD modeling or 2D drawings. Review every `WARNING` (e.g., tolerance tighter than process baseline) and either adjust the tolerance or explicitly justify `"secondary_op": true` / `"override_reason"`.

---

## Step 4: Enforce Datum-First 3D CAD Modeling

Carry the GD&T scheme directly into `solidcraft-cad` or `build123d-cad`:
1. **Coordinate Alignment:** Map `DATUM_A` to `Z = 0` (XY plane) whenever geometrically practical, `DATUM_B` to `X = 0` or primary axis `(0, 0, Z)`, and `DATUM_C` to `Y = 0` or the clocking plane. Name construction planes/reference features `DATUM_A`, `DATUM_B`, `DATUM_C`.
2. **No Chained Dimensions:** Dimension all functional features and hole patterns directly from the Datum Reference Frame (`A`, `B`, `C`) in sketches and expressions — matching Basic Dimension (`[50.00]`) intent and preventing hidden tolerance accumulation.
3. **Process-Aware Nominal Sizing Convention:**
   - **Direct-to-fabricate processes (FDM, SLA, laser without secondary machining):** Model 3D geometry at **mean-of-tolerance** (the exact target fabricated size including clearances), because slicers/CAM cut the mesh directly. Record `"nominal_mode": "mean_of_tolerance"` in `gdt_scheme.json`.
   - **Drawing-controlled machined/fabricated parts (CNC milling/turning, sheet metal):** Model 3D geometry at **basic / nominal size** (e.g., `Ø10.00` for `Ø10 H7 +0.015/-0.000`) and communicate asymmetric limits via `gdt_scheme.json` and the 2D engineering drawing (`"nominal_mode": "basic_nominal"`). Switch to `"mean_of_tolerance"` only if the user explicitly requests direct-to-CAM MBD mid-limit geometry.

---

## Step 5: Produce 2D GD&T Drawings (Hybrid Dual-Path)

Before generating 2D GD&T annotations in SolidCraft, **check whether native GD&T commands are enabled** in the installed SolidCraft version:

```json
list_commands {"prefix": "drawing.gdt", "fields": ["id", "enabled", "planned"]}
```

- **Path A (Future Native SolidCraft GD&T — when `drawing.gdt` reports `enabled: true`):**
  Use SolidCraft's native `drawing.datum` and `drawing.gdt` commands alongside `drawing.dimension.add` and `drawing.check`.
- **Path B (Current SolidCraft `0.47.0` Hybrid Dual-Path — when `drawing.gdt` is `planned`):**
  1. Create the associative 2D drawing in SolidCraft (`drawing.create`, `drawing.view.standard` / `section` / `detail`, `drawing.dimension.add` with `override_text` for basic dims like `[{value}]` and bilateral size limits like `{value} +0.05/-0.00`, general GD&T notes via `drawing.note.add`).
  2. Run `drawing.check` and resolve all findings (`lost`, `ambiguous`, `outside_sheet`, `empty_field`).
  3. Export the base drawing SVG: `drawing.export {"sheet": "<sheet>", "format": "svg", "path": "exports/<part>_base.svg"}`.
  4. Run the bundled vector GD&T renderer (`scripts/render_gdt_sheet.py`, resolved relative to this skill's directory) to **overlay true boxed vector ASME/ISO Feature Control Frames, filled Datum Feature triangles, and a GD&T notes/legend strip** onto the SolidCraft SVG (and rasterize a PNG for visual verification):
     ```bash
     RENDER=scripts/render_gdt_sheet.py

     # Overlay crisp vector FCFs & datum triangles onto SolidCraft's exported SVG
     python3 "$RENDER" overlay \
       --scheme gdt_scheme.json \
       --base-svg exports/<part>_base.svg \
       --out-svg exports/<part>_drawing_gdt.svg \
       --out-png renders/<part>_drawing_gdt.png

     # Generate standalone GD&T Control Sheet (always useful for Tier 1–3 review & CMM handoff)
     python3 "$RENDER" sheet \
       --scheme gdt_scheme.json \
       --out-svg exports/<part>_gdt_sheet.svg \
       --out-png renders/<part>_gdt_sheet.png
     ```
  5. **Visually inspect the rendered PNG (`renders/<part>_drawing_gdt.png` and/or `renders/<part>_gdt_sheet.png`) using your image-reading tool (e.g., `Read` / `read_file`)** — verify zero overlapping callouts, readable leaders, accurate FCF symbols, and correct datum triangles!

---

## Step 6: Close the Loop in `cad-verification`

Before signing off on any CAD deliverable, verify:
- [ ] `gdt_tools.py lint gdt_scheme.json` exits `0` with zero errors
- [ ] `gdt_tools.py stackup gdt_scheme.json` passes all declared critical gaps/interferences (when stack-ups exist)
- [ ] 3D CAD `measure` & `body_topology` agree with `gdt_scheme.json` datum axes and nominal sizing convention
- [ ] 2D GD&T drawing / control sheet PNG visually inspected (when generated)
