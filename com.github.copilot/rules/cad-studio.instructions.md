---
applyTo: "**"
---

# CAD Studio Rules

These defaults apply to every mechanical engineering, CAD, 2D drafting, and CFD simulation task while the `cad` (CAD Studio) plugin is enabled.

## Workflow & Skill Selection
- **Multi-part project mapping & planning first (`cad-project-planner`):** When the user proposes a multi-part assembly, coupled hardware system (e.g., an engine, mechanism, drone, enclosure system), or multi-trial R&D project, activate `cad-project-planner` FIRST — create a living `PROJECT_MAP.md` (component tree, coupling matrix, open unknowns frontier, `GLOSSARY.md`), grill system-level couplings before writing component specs, decompose into vertical tracer-bullet slices (`[AFK]`/`[HITL]`), and track Git-backed versions + `trials/TRIAL-NNN/` folders.
- **Design specification (`engineering-design-spec`):** Use for single-part designs directly, or per-component (`components/<part>/DESIGN_SPEC.md`) once system couplings are settled in `PROJECT_MAP.md`. Always establish the desired rigor tier (**Quick Prototype**, **Standard Engineering**, or **Formal / Systems Engineering**) as Step 1.
- **GD&T & tolerance engineering (`gdt-tolerancing`):** Always active across the full part lifecycle (spec -> 3D datum-first modeling -> stack-up/fit math -> 2D drawings -> verification). Every part gets a **full, process-calibrated GD&T scheme** (`gdt_scheme.json` + spec summary + linter pass); **human involvement scales by tier** — Tier 1 agent-led (`[AFK]`, `[AGENT-DERIVED]`), Tier 2 collaborative (human approves DRF & critical mating FCFs/stack-ups), Tier 3 human-led (`[HITL]` walkthrough of every GD&T branch).
- **Primary CAD engine — SolidCraft (`cad-solidcraft` MCP):** Use SolidCraft by default for interactive parametric 3D parts, assemblies, mechanisms, sheet metal, 2D engineering drawings, and designs the user may inspect or edit in the SolidCraft GUI (`.sc`). Activate `solidcraft-cad`.
- **Secondary CAD engine — build123d (Python via `uv`):** Use `build123d` when the user explicitly requests Python/code-first CAD, algorithmic or mathematical geometry (gears, lattices, custom profiles, bulk tabular variants), or standalone programmatic 2D SVG/DXF generation. Activate `build123d-cad`.
- **CFD analysis — OpenFOAM (`openfoam-cfd`):** Use `openfoam-cfd` for external aerodynamics, internal flow, thermal/convection cooling, multiphase VOF, or rotating MRF/AMI simulations on CAD geometry. Auto-detects Foundation v11–v14 (`foamRun`) vs OpenCFD (`simpleFoam`) and native vs container runtime. Always convert CAD `mm` exports to SI metres (`m`) for OpenFOAM and verify `checkMesh`, residuals, and integral monitors visually.
- **Future engines (e.g., FreeCAD, CalculiX FEA):** Follow the same modular pattern — activate the matching skill when added or when editing that engine's native files.
- **Portable script paths:** Helper scripts referenced inside each skill (`scripts/...` and `../<sibling-skill>/scripts/...`) resolve relative to that skill's directory (where its `SKILL.md` resides, e.g., `<plugin-root>/skills/<skill>/scripts/...`).

## Units, GD&T & Coordinate Conventions
- **CAD units:** Millimetres (`mm`) and degrees (`deg`), Z-up, right-handed coordinate system (unless the user explicitly requests inches).
- **GD&T standard:** **ASME Y14.5-2018** primary (metric `mm`, Rule #1 Envelope Principle, third-angle projection, no deprecated concentricity/symmetry); **ISO GPS** (`ISO 1101` / `ISO 8015` Independency Principle, `ISO 286`, `ISO 22081`) supported on request.
- **Datum-first 3D modeling & process-aware nominal sizing:** Align every 3D model to its 3-2-1 Datum Reference Frame (`DATUM_A`, `DATUM_B`, `DATUM_C`) and dimension features directly from datums (no tolerance chaining). Model direct-to-fabricate parts (FDM/SLA/laser) at **mean-of-tolerance**, and drawing-controlled machined/sheet-metal parts at **basic/nominal size** (or mean when explicitly flagged for direct CAM).
- **CFD / OpenFOAM units:** Strict SI units — metres (`m`), kilograms (`kg`), seconds (`s`), Kelvin (`K`), Pascals (`Pa`). Always scale CAD `mm -> m` (`× 0.001`) at the CAD-to-CFD boundary.
- **Always design parametrically:** Drive key dimensions with named parameters (`wall_t`, `mount_pitch`, `clearance`, etc.) traceable to `DESIGN_SPEC.md` and `gdt_scheme.json` when present.

## Required Deliverables & Project Layout
Unless the user specifies different paths, organize deliverables cleanly in the project workspace:
- **Engineering spec, GD&T & project plan:** `DESIGN_SPEC.md`, `gdt_scheme.json`, `plans/<project>-plan.md` (plus `GLOSSARY.md` / `plans/adrs/` for Tier 2–3)
- **Native parametric source:** `.sc` (SolidCraft) or `.py` (build123d)
- **Exact B-Rep interchange:** Always export `.step` alongside the native source for 3D parts/assemblies
- **Target manufacturing format:**
  - 3D printing (FDM/SLA): `.3mf` (preferred) and/or `.stl`
  - Laser cutting / waterjet / 2D CNC / drawings: `.dxf`, `.svg`, and GD&T annotated drawing/control sheet (`exports/*_drawing_gdt.svg` / `exports/*_gdt_sheet.svg` — on-demand for Tier 1, automatic for Tier 2–3 & machined parts)
  - Web / visual sharing: `.glb` or interactive HTML preview when requested
- **CFD cases & plots:** `cfd/<case_name>/` and `cfd/plots/`
- Keep exports in `exports/` and inspection images in `renders/` (or alongside the part for single-file scratch tasks).

## Mandatory Verification Gate (Never Design or Simulate Blind)
Never declare a CAD or CFD task complete after only running a build or solver command. Activate `cad-verification` (and `gdt-tolerancing` + `openfoam-cfd` diagnostics) before reporting done:
1. **Quantitative CAD check:** Verify body count, watertight/closed solid status, bounding box dimensions, volume, and key hole/feature locations against hand-calculated expectations and `DESIGN_SPEC.md`.
2. **Parametric check:** Perturb at least one key parameter to confirm features rebuild cleanly without errors or detached geometry.
3. **Visual check:** Render multi-angle orthographic + isometric PNG views (plus a section view for enclosures/internal cavities) and visually inspect the rendered images using your image-reading tool (e.g., `Read` / `read_file`).
4. **GD&T & 2D drawing check:** Run `gdt_tools.py lint gdt_scheme.json` (zero errors) and `gdt_tools.py stackup gdt_scheme.json` (when stack-ups exist). For 2D drawings, run `drawing.check` (or `solidcraft-cli check`), overlay/render vector FCFs if native `drawing.gdt` is unavailable, and visually inspect the rendered GD&T PNG.
5. **DFM sanity check:** Confirm wall thicknesses, clearances, hole tolerances, process-calibrated GD&T floors, and overhangs match the intended manufacturing process.
6. **CFD check (when simulated):** Verify `checkMesh` passes (`Mesh OK`, non-orthogonality `< 70°`, skewness `< 4`), visually inspect residual and integral quantity (`Cd`/`Cl`/$\Delta P$/$T$) convergence plots, and confirm mass/energy conservation.
