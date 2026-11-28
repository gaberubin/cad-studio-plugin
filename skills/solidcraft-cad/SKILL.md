---
name: solidcraft-cad
description: >-
  Primary 3D & 2D parametric CAD workflow using the SolidCraft MCP server
  (`cad-solidcraft`) and `solidcraft-cli`. Use by default when designing,
  editing, assembling, drafting, checking, or exporting 3D mechanical parts,
  enclosures, brackets, mechanisms, sheet metal, or 2D engineering drawings
  (`.sc`, `.solidcraft`, `.step`, `.3mf`, `.stl`, `.dxf`, `.glb`).
---

# SolidCraft CAD Workflow

SolidCraft is the primary parametric B-Rep CAD engine in this plugin. Units are millimetres (`mm`) and degrees (`deg`), Z-up.

## Step 1: Load SolidCraft's Live Version-Matched Reference

SolidCraft embeds version-matched documentation inside the MCP server itself. Before anything beyond a trivial primitive, call `skill_reference` on `cad-solidcraft` for the task type:

| Task | Call `skill_reference` with |
| :--- | :--- |
| New 3D part, enclosure, bracket, flange | `{"skill": "solidcraft-modeling", "file": "SKILL.md"}` (and `"reference.md"` for command shapes/traps) |
| Assemblies, components, joints, motion | `{"skill": "solidcraft-mechanisms", "file": "SKILL.md"}` |
| Modifying/fixing an existing `.sc` design | `{"skill": "solidcraft-editing", "file": "SKILL.md"}` |
| Rigorous validation, STEP comparison, git, porting | `{"skill": "solidcraft-checking", "file": "SKILL.md"}` |

Use `list_commands` **only with filters** (`filter`, `prefix`, `panel`, `compact: true`, `limit`) — never unfiltered (~350 KB). Use `describe_command` to inspect the exact JSON Schema for any command before using it.

## Step 2: Plan Numerically & Datum-First Before Modeling

Before sending geometry commands:
1. Check current state with `inspect_design {"measure": false, "sketches": false}` (or start clean with `new_design`).
2. Align the part to its 3-2-1 Datum Reference Frame from `gdt_scheme.json` (`DATUM_A` on `Z = 0` / primary seating plane, `DATUM_B` secondary face/bore axis, `DATUM_C` tertiary clock/stop). Dimension functional features directly from datums — never chain sketch dimensions off arbitrary outer edges.
3. Follow CAD Studio's **process-aware nominal sizing**: model direct-to-fabricate parts (FDM/SLA/laser) at **mean-of-tolerance**, and drawing-controlled CNC/sheet-metal parts at **basic/nominal size** (unless explicitly flagged for direct CAM).
4. List named user parameters (`wall_t`, `length`, `width`, `hole_d`, `clearance`, etc.) in `mm` / `deg`.
5. Hand-calculate expected bounding box, body count, and approximate volume after each major stage.
6. Plan exact world `[x, y, z]` pick coordinates for edges (fillets/chamfers) and faces (shell/sketch-on-face).

## Step 3: Build Parametrically in Batches

- Prefer **`batch`** (atomic, all-or-nothing rollback on error) with `verbose: false` and `expect: {volume_mm3, tol, bodies, bbox}` to catch missed cuts or floating joins immediately.
- **Primitives first:** Use `solid.box`, `solid.cylinder`, `solid.hole`, `solid.fillet`, `solid.chamfer`, `solid.shell`, patterns, and mirror with expression strings (`"length / 2 - 8"`) whenever a sketch isn't needed.
- **Sketches:** When a non-primitive profile is needed, fully constrain every sketch to `dof == 0` (`sketch.solve`) using dimensions tied to `"origin"` or existing edges.
- **Feature order:** Outer envelope -> outer fillets -> `solid.shell` -> internal bosses/ribs/standoffs -> holes and wall cutouts -> final chamfers.
- **Name every feature** clearly so timeline inspection and later edits stay clean.
- **Fix, don't rebuild:** Use `set_parameter`, `timeline.edit`, `edit.checkpoint` / `edit.restore_checkpoint`, or `undo` instead of starting over.

## Step 4: 2D Engineering Drawings, GD&T & Flat Fabrication

- **2D GD&T engineering drawings (Hybrid Dual-Path):**
  1. Check native GD&T availability first (`list_commands {"prefix": "drawing.gdt", "fields": ["id", "enabled", "planned"]}`). If `drawing.gdt` / `drawing.datum` are enabled, use them natively.
  2. Otherwise (SolidCraft `0.47.0`, where `drawing.gdt` is `planned`), create associative views and basic/limit dimensions (`drawing.create`, `drawing.view.standard` / `section` / `detail`, `drawing.dimension.add` with `override_text` using `{value}` such as `[{value}]` for basic dims or `{value} +0.05/-0.00`), run **`drawing.check`** and resolve every finding, export SVG via `drawing.export`, and run `../gdt-tolerancing/scripts/render_gdt_sheet.py overlay` (and/or `sheet`) to inject crisp vector ASME/ISO Feature Control Frames and Datum Feature triangles. Visually inspect the rasterized PNG using your image-reading tool (e.g., `Read` / `read_file`).
- **Laser / CNC flat patterns & 2D views:** Export 2D geometry via `file.export_view_dxf` (or sheet-metal flat pattern workflows in SolidCraft). For pure programmatic 2D SVG/DXF patterns, `build123d-cad` is also available.

## Step 5: Mandatory Verification & Visual Inspection

Activate `cad-verification` and run all checks before declaring done:
1. **Quantitative check:** `measure {"summary": true}` and `body_topology {"faces": "cylinders"}` to confirm body count, closed solids, bbox, volume, and exact hole/boss axes and radii.
2. **Parametric robustness:** Run `check_parameters {"set": {"<param>": "<perturbed_val>"}, "report": ["measure", "errors", "cylinders"], "summary": true}` — tests regeneration non-destructively and restores the design.
3. **Visual check:** Capture multi-angle PNG renders with `screenshot` (`view: "iso"`, `"front"`, `"top"`, `"right"`, plus an active `inspect.section` cut or translucent `appearance.assign` for enclosures/internal geometry). Optionally stitch them with `../cad-verification/scripts/make_contact_sheet.py` and **visually inspect the PNGs using your image-reading tool (e.g., `Read` / `read_file`)**.
4. **Reference comparison (if matching an image):** Use `compare_picture` to check silhouette overlap and dimensional deviations against a reference photo or sketch.

Alternatively, for batch CLI auditing of an existing `.sc` or `.step` file, run (resolving `scripts/...` relative to this skill's directory):
```bash
python3 scripts/inspect_solidcraft.py <path/to/design.sc> --out-dir renders
```

## Step 6: Save & Export Deliverables

Always save and export cleanly (default folders: project root for `.sc`, `exports/` for interchange & manufacturing outputs):
- **Native source:** `save {"path": "<design>.sc", "overwrite": true}`
- **Exact B-Rep interchange:** `export {"path": "exports/<name>.step"}`
- **Manufacturing target:**
  - 3D printing: `export {"path": "exports/<name>.3mf"}` and/or `.stl`
  - 2D / laser / drawings: `file.export_view_dxf` (`.dxf`)
  - Web / 3D preview: `export {"path": "exports/<name>.glb"}` or convert `.stl` to a zero-CDN interactive viewer with `../cad-verification/scripts/stl_to_viewer_html.py`

## Live Desktop Bridge & CLI Utilities

- By default `cad-solidcraft` runs headlessly (`--headless --compact --allow-any-path`). See the plugin `README.md` if the user wants to switch to or add a live desktop bridge (`--connect 127.0.0.1:7878`).
- Useful CLI commands for automation and git:
  - `solidcraft-cli eval <design.sc>` — headless geometry/timeline check
  - `solidcraft-cli check <design.sc>` — run drawing checks (exits non-zero on findings)
  - `solidcraft-cli run <design.sc> --param W=80 --out exports/variant_80.step` — batch parametric variant export
  - `solidcraft-cli textconv <design.sc>` — human-readable git diff driver
