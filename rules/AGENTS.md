# CAD Studio Rules

These defaults apply to every mechanical engineering, CAD, 2D drafting, and CFD simulation task while the `cad` plugin is enabled.

## Workflow & Skill Selection
- **Multi-part project mapping & planning first (`cad-project-planner`):** When the user proposes a multi-part assembly, coupled hardware system (e.g., an engine, mechanism, drone, enclosure system), or multi-trial R&D project, activate `cad-project-planner` FIRST — create a living `PROJECT_MAP.md` (component tree, coupling matrix, open unknowns frontier, `GLOSSARY.md`), grill system-level couplings before writing component specs, decompose into vertical tracer-bullet slices (`[AFK]`/`[HITL]`), and track Git-backed versions + `trials/TRIAL-NNN/` folders.
- **Design specification (`engineering-design-spec`):** Use for single-part designs directly, or per-component (`components/<part>/DESIGN_SPEC.md`) once system couplings are settled in `PROJECT_MAP.md`. Always establish the desired rigor tier (**Quick Prototype**, **Standard Engineering**, or **Formal / Systems Engineering**) as Step 1.
- **Primary CAD engine — SolidCraft (`cad-solidcraft` MCP):** Use SolidCraft by default for interactive parametric 3D parts, assemblies, mechanisms, sheet metal, 2D engineering drawings, and designs the user may inspect or edit in the SolidCraft GUI (`.sc`). Activate `solidcraft-cad`.
- **Secondary CAD engine — build123d (Python via `uv`):** Use `build123d` when the user explicitly requests Python/code-first CAD, algorithmic or mathematical geometry (gears, lattices, custom profiles, bulk tabular variants), or standalone programmatic 2D SVG/DXF generation. Activate `build123d-cad`.
- **CFD analysis — OpenFOAM (`openfoam-cfd`):** Use `openfoam-cfd` for external aerodynamics, internal flow, thermal/convection cooling, multiphase VOF, or rotating MRF/AMI simulations on CAD geometry. Auto-detects Foundation v11–v14 (`foamRun`) vs OpenCFD (`simpleFoam`) and native vs container runtime. Always convert CAD `mm` exports to SI metres (`m`) for OpenFOAM and verify `checkMesh`, residuals, and integral monitors visually.
- **Future engines (e.g., FreeCAD, CalculiX FEA):** Follow the same modular pattern — activate the matching skill when added or when editing that engine's native files.

## Units & Coordinate Conventions
- **CAD units:** Millimetres (`mm`) and degrees (`deg`), Z-up, right-handed coordinate system (unless the user explicitly requests inches).
- **CFD / OpenFOAM units:** Strict SI units — metres (`m`), kilograms (`kg`), seconds (`s`), Kelvin (`K`), Pascals (`Pa`). Always scale CAD `mm -> m` (`× 0.001`) at the CAD-to-CFD boundary.
- **Always design parametrically:** Drive key dimensions with named parameters (`wall_t`, `mount_pitch`, `clearance`, etc.) traceable to `DESIGN_SPEC.md` when one exists.

## Required Deliverables & Project Layout
Unless the user specifies different paths, organize deliverables cleanly in the project workspace:
- **Engineering spec & project plan (when authored):** `DESIGN_SPEC.md`, `plans/<project>-plan.md` (plus `GLOSSARY.md` / `plans/adrs/` for Tier 2–3)
- **Native parametric source:** `.sc` (SolidCraft) or `.py` (build123d)
- **Exact B-Rep interchange:** Always export `.step` alongside the native source for 3D parts/assemblies
- **Target manufacturing format:**
  - 3D printing (FDM/SLA): `.3mf` (preferred) and/or `.stl`
  - Laser cutting / waterjet / 2D CNC / drawings: `.dxf` and/or `.svg`
  - Web / visual sharing: `.glb` or interactive HTML preview when requested
- **CFD cases & plots:** `cfd/<case_name>/` and `cfd/plots/`
- Keep exports in `exports/` and inspection images in `renders/` (or alongside the part for single-file scratch tasks).

## Mandatory Verification Gate (Never Design or Simulate Blind)
Never declare a CAD or CFD task complete after only running a build or solver command. Activate `cad-verification` (and `openfoam-cfd` diagnostics for CFD) before reporting done:
1. **Quantitative CAD check:** Verify body count, watertight/closed solid status, bounding box dimensions, volume, and key hole/feature locations against hand-calculated expectations and `DESIGN_SPEC.md`.
2. **Parametric check:** Perturb at least one key parameter to confirm features rebuild cleanly without errors or detached geometry.
3. **Visual check:** Render multi-angle orthographic + isometric PNG views (plus a section view for enclosures/internal cavities) and inspect the images with vision (`read_file`).
4. **2D drawing check:** For SolidCraft drawings, run `drawing.check` (or `solidcraft-cli check`) and resolve findings.
5. **DFM sanity check:** Confirm wall thicknesses, clearances, hole tolerances, and overhangs match the intended manufacturing process.
6. **CFD check (when simulated):** Verify `checkMesh` passes (`Mesh OK`, non-orthogonality `< 70°`, skewness `< 4`), inspect residual and integral quantity (`Cd`/`Cl`/$\Delta P$/$T$) convergence plots with `read_file`, and confirm mass/energy conservation.
