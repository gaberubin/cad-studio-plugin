---
name: build123d-cad
description: >-
  Code-first parametric 3D B-Rep and 2D SVG/DXF CAD workflow in Python using
  `build123d` via `uv`. Use when the user asks for Python CAD, algorithmic or
  mathematical geometry (gears, lattices, custom sweeps, parametric tables),
  git-native code-as-CAD, or programmatic 2D DXF/SVG generation.
---

# build123d CAD Workflow

`build123d` is the secondary code-first Python B-Rep CAD engine (OpenCASCADE kernel). Units are millimetres (`mm`) and degrees (`deg`), Z-up.

Dependencies run inside an isolated `uv` environment using PEP 723 inline script metadata — no global Python packages need to be installed.

## Step 1: Structure Every Design Script Cleanly

Follow the convention in [parametric_bracket.py](./examples/parametric_bracket.py):
1. Define a top-level `PARAMS: dict[str, float | int | str]` dictionary with clear metric (`mm` / `deg`) names and comments (traceable to `DESIGN_SPEC.md` and `gdt_scheme.json`).
2. Expose a `build(params: dict | None = None)` function that merges overrides onto `PARAMS` and returns a `build123d` `Part`, `Compound`, `Solid`, or `Sketch` (for pure 2D designs).
3. Keep all dimensions derived from `p = {**PARAMS, **(params or {})}` — never scatter magic numbers inside features.
4. **Datum-first & process-aware nominal alignment:** Align `DATUM_A` to `Plane.XY` (`Z = 0`), `DATUM_B` to primary axis/face (`X = 0` or `(0, 0, Z)`), and `DATUM_C` to clocking plane/hole, dimensioning features directly from those datums. Model direct-to-fabricate parts (FDM/SLA/laser) at **mean-of-tolerance** and drawing-controlled machined parts at **basic/nominal size** (consistent with `gdt_scheme.json`).

### Idiomatic build123d Guidelines
- **Builder mode** (`with BuildPart() as part:`, `with BuildSketch(Plane.XY) as sk:`, `with BuildLine() as ln:`) is ideal for feature-tree style parts; **Algebra mode** (`Box(...) - Cylinder(...)`) is great for concise CSG or procedural loops.
- **Stable selectors:** Prefer topological/geometric filters (`part.edges().filter_by(Axis.Z)`, `part.faces().sort_by(Axis.Z)[-1]`, `group_by`) over raw list indices where possible.
- **Fillet order:** Apply outer fillets/chamfers carefully — always guard fillet radii against wall thickness (`min(r, wall_t * 0.45)`) so parametric sweeps don't invert edges.
- **2D / laser fabrication:** Return a `BuildSketch` (`.sketch`) or `Compound` of wires/faces. Use `ExportDXF` and `ExportSVG` for laser/CNC cutting profiles, or `project_to_viewport` for hidden-line 2D technical projections from 3D parts.
- **Assemblies:** Return a `Compound(children=[...], label="assembly")` with distinct `.label` and `.color` on each child part so STEP AP214/AP242 and 3MF preserve component hierarchy.

## Step 2: Run, Validate, Export & Render via the Bundled Runner

Run the bundled `uv` runner to execute `build()`, validate B-Rep & mesh geometry, export deliverables, and render a 4-view shaded PNG contact sheet headlessly (resolve `scripts/...` relative to this skill's directory):

```bash
uv run scripts/run_build123d.py <design.py> \
  --out-dir exports \
  --render-dir renders \
  --formats step,3mf,stl
```

Useful runner flags:
- `--formats step,3mf,stl,dxf,svg` — choose export formats (`step` + `3mf`/`stl` for 3D; `dxf,svg` for 2D or projected 3D top view)
- `--param width=80 --param wall_t=4` — override entries in `PARAMS` to test parametric regeneration or export variants
- `--name my_part` — base filename for exports and renders (defaults to script stem)
- `--no-render` — skip PNG contact sheet rendering during rapid inner-loop sweeps

The runner prints a JSON report containing:
- `is_valid` (OCCT B-Rep check), `solids`, `faces`, `edges`, `brep_volume_mm3`, `bbox_mm` (`size_x`, `size_y`, `size_z`)
- Mesh validation via `trimesh`: `is_watertight`, `is_winding_consistent`, `mesh_volume_mm3`, `triangle_count`
- Paths to all exported files and the rendered PNG contact sheet (`renders/<name>_sheet.png`)

## Step 3: Mandatory Verification & Visual Inspection

Activate `cad-verification` before declaring done:
1. Check the runner JSON report: verify `is_valid: true`, `is_watertight: true` (for 3D solids), expected `bbox_mm`, and `brep_volume_mm3` against your hand calculations.
2. Run a parametric perturbation check using `--param <key>=<new_val> --no-render` (into `/tmp`) to verify the script rebuilds cleanly across parameter changes.
3. **Visually inspect `renders/<name>_sheet.png` using your image-reading tool (e.g., `Read` / `read_file`)** (plus any high-res SolidCraft GPU render if you want photorealistic or section views — SolidCraft can directly open the exported `.step`!).
4. If the user wants an interactive 3D preview, generate a self-contained zero-CDN HTML viewer from the exported `.stl` using `../cad-verification/scripts/stl_to_viewer_html.py`.
