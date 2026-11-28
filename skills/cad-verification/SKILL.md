---
name: cad-verification
description: >-
  Cross-engine CAD verification, DFM tolerance checks, multi-angle visual
  inspection, and zero-CDN interactive 3D HTML preview. Use before completing
  any CAD design (SolidCraft, build123d, or future engines) to verify geometry,
  parametric regeneration, manufacturing tolerances, and visual correctness.
---

# CAD Verification & Visual Inspection

Never sign off on a CAD model from a build exit code alone. Run every applicable gate below before delivering files to the user.

## Gate 1: Quantitative Geometry Check
Confirm numbers match your hand-calculated design intent:
- **SolidCraft:** Run `measure {"summary": true}` and `body_topology {"faces": "cylinders"}`. Verify expected body count, `closed: true`, bounding box, volume, and exact hole/boss axes and radii.
- **build123d:** Check the `run_build123d.py` JSON output: `is_valid: true`, `mesh.is_watertight: true`, `mesh.is_winding_consistent: true`, expected `solids`, `bbox_mm.size`, and `brep_volume_mm3`.
- **Red flags:** Unchanged volume after a cut (cut missed), extra body after a join (parts don't touch), negative or wildly off volume, non-watertight mesh.

## Gate 2: Parametric Regeneration Check
For parametric designs, perturb at least one driving dimension (e.g., `+20%` width or thickness) and verify zero feature/sketch errors and that dependent features (holes, fillets, cutouts) move with it:
- **SolidCraft:** `check_parameters {"set": {"width": "80"}, "report": ["measure", "errors", "cylinders"], "summary": true}` (non-destructive — restores original values automatically).
- **build123d:** Re-run `run_build123d.py <script.py> --param width=80 --no-render --out-dir /tmp/cad_param_check`.

## Gate 3: Multi-Angle Visual Inspection (Vision)
Always inspect rendered PNGs with `read_file`:
1. Render at least **Isometric, Front, Top, and Right** views.
   - For hollow parts, enclosures, or assemblies with internal hardware, also render a **cross-section** (`inspect.section` in SolidCraft) or translucent view.
2. When you have separate PNG view files (e.g., from SolidCraft `screenshot`), combine them into one labelled contact sheet:
   ```bash
   python3 ~/.gemini/config/plugins/cad/skills/cad-verification/scripts/make_contact_sheet.py \
     --out renders/part_sheet.png \
     --title "Part Inspection" \
     --view ISO=renders/iso.png --view FRONT=renders/front.png \
     --view TOP=renders/top.png --view RIGHT=renders/right.png
   ```
3. Open the PNG with `read_file` and check every item in [visual-checklist.md](./references/visual-checklist.md).

## Gate 4: DFM, GD&T & Tolerance Audit
Consult [dfm-tolerances.md](./references/dfm-tolerances.md) and `gdt-tolerancing` for the target process (FDM, SLA, CNC, laser cutting, sheet metal) and verify:
- **GD&T rule linter (Mandatory):** Run `python3 ~/.gemini/config/plugins/cad/skills/gdt-tolerancing/scripts/gdt_tools.py lint gdt_scheme.json` and confirm exit code `0` (`"valid": true`, zero errors). Review any process-capability warnings (`TIGHTER_THAN_PROCESS`).
- **Tolerance stack-up & fit verification:** When `gdt_scheme.json` defines stack-ups, run `gdt_tools.py stackup gdt_scheme.json` and confirm all critical gaps pass (`PASS_WC` for safety-critical/CNC, or approved statistical yield). Verify fastener true-position (`fastener`), ISO 286 fits (`fit`), and Virtual Condition (`vc`) where applicable.
- **Datum alignment & nominal mode:** Confirm 3D CAD `measure`/`body_topology` axes align with `DATUM_A`/`B`/`C` and match `nominal_mode` (`mean_of_tolerance` vs `basic_nominal`).
- **DFM sanity:** Minimum wall thickness & feature sizes, mating clearances, fastener hole sizes/counterbores/heat-set bosses, overhangs/inside corner radii/kerf.
- **2D GD&T drawings (when generated):** Run `drawing.check` / `solidcraft-cli check` with zero unresolved findings, overlay/render vector FCFs & Datum triangles via `render_gdt_sheet.py` (when native `drawing.gdt` is unavailable), and visually inspect the rendered GD&T PNG via `read_file`.

## Gate 5: Interactive 3D HTML Preview (Optional / On Request)
When the user wants to orbit, zoom, or cross-section a part interactively in Antigravity or a browser, generate a 100% self-contained, zero-CDN WebGL viewer from any exported `.stl`:

```bash
python3 ~/.gemini/config/plugins/cad/skills/cad-verification/scripts/stl_to_viewer_html.py \
  exports/part.stl \
  --out /path/to/preview.html \
  --title "Part 3D Preview" \
  --inline
```

- Pass `--inline` (~420px tall, transparent body) when embedding directly in Antigravity chat via `<agent-embed>` (save to the artifact directory using `write_file` with `ArtifactMetadata`, following the `generative_ui` skill).
- Omit `--inline` for a full-height standalone side-pane artifact or browser preview.
