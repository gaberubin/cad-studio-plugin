---
name: openfoam-cfd
description: >-
  OpenFOAM computational fluid dynamics (CFD) workflow integrated with CAD
  models (SolidCraft / build123d). Supports external aerodynamics (drag/lift),
  internal flow (pressure drop, ducts/manifolds), thermal & convection cooling
  (heatsinks/enclosures), multiphase VOF (free-surface), and rotating machinery
  (MRF/AMI). Auto-detects native OpenFOAM or Docker/Podman containers, scales
  CAD mm to SI metres, checks mesh quality, and plots convergence & monitors.
---

# OpenFOAM CFD Workflow

Use this skill to run CFD analyses on CAD geometry produced by `solidcraft-cad`, `build123d-cad`, or external `.stl` / `.step` files.

**Critical Unit Rule:** OpenFOAM operates strictly in **SI units** (`m`, `kg`, `s`, `K`, `Pa`). CAD exports from SolidCraft and `build123d` are in **mm** (`× 0.001` to metres). Never mesh an unscaled mm STL directly!

## Step 1: Check OpenFOAM Runtime

Verify whether native OpenFOAM or a Docker/Podman container runtime is available (resolve `scripts/...` relative to this skill's directory):

```bash
python3 scripts/openfoam_exec.py --check
```

- **Native OpenFOAM:** Automatically sources `/opt/openfoam*/etc/bashrc` or `/usr/lib/openfoam/openfoam*/etc/bashrc` and auto-detects **Foundation v11–v14 (`foamRun`, `surfaceFeatures`)** vs **OpenCFD (`v23xx`/`v24xx`, `simpleFoam`, `surfaceFeatureExtract`)**. Note: if your agent runs in a filesystem sandbox where `/opt/openfoam*` is outside the sandbox mount, run `openfoam_exec.py` unsandboxed (e.g., `BypassSandbox: true` in Antigravity, or unsandboxed shell approval in Claude Code / Codex).
- **Container fallback:** Uses `docker` or `podman` with `OPENFOAM_IMAGE` (default `opencfd/openfoam-default`) when no native OpenFOAM installation is present.

## Step 2: Prepare CFD Geometry from CAD

1. Export a **clean, watertight binary STL** from SolidCraft or `build123d` (prefer medium-fine chord tolerance; suppress purely cosmetic micro-fillets, embossed logos, or tiny fastener threads that bloat `snappyHexMesh`).
2. **External aero:** Export the solid body surface.
3. **Internal flow / thermal enclosure:** Extract the **fluid volume** (or cap inlet/outlet openings as separate named STL surfaces: `inlet.stl`, `outlet.stl`, `walls.stl`, and `heatSource.stl` for thermal loads).
4. **Rotating MRF / AMI:** Export both the stationary housing/domain and a cylindrical `mrfZone.stl` enclosing the impeller/fan blades with clearance from stationary walls.

## Step 3: Physics Sizing & Case Scaffolding

Consult [solvers-and-bc.md](./references/solvers-and-bc.md) to confirm solver, turbulence model (`kOmegaSST` default, or `laminar` if $Re < 2300$ internal), and boundary conditions.

Scaffold a complete, SI-scaled case directly from your CAD STL:

```bash
python3 scripts/scaffold_case.py \
  exports/part.stl \
  --case-dir cfd/aero_run1 \
  --type external-aero \
  --velocity 15.0 \
  --fluid air \
  --units mm
```

Supported `--type` presets:
- `external-aero` — steady `simpleFoam` wind tunnel + `forceCoeffs` ($C_d, C_l, C_m$)
- `internal-flow` — steady `simpleFoam` duct/manifold + inlet/outlet $\Delta P$ & mass-flux monitors
- `thermal-convection` — `buoyantSimpleFoam` forced/natural convection with `T`, `p_rgh`, `alphat`, and gravity
- `rotating-mrf` — `simpleFoam` with `constant/MRFProperties` rotating frame (`--rpm 3000`) + torque/moment monitors
- `multiphase-vof` — transient `interFoam` water/air VOF with `setFieldsDict` & adjustable Courant timestep

Review the generated `0/*`, `constant/*`, and `system/*` dictionaries — especially `locationInMesh` in `snappyHexMeshDict`, patch names (`inlet`/`outlet`/`walls`), and thermal/MRF zone bounds — and tailor them to your geometry and `DESIGN_SPEC.md`.

## Step 4: Mesh & Pass the `checkMesh` Gate

Run meshing through `openfoam_exec.py`:

```bash
EXEC="python3 scripts/openfoam_exec.py --case cfd/aero_run1 --"
$EXEC blockMesh
$EXEC surfaceFeatures         # Foundation v11-v14 (or `surfaceFeatureExtract` for OpenCFD)
$EXEC snappyHexMesh -overwrite
$EXEC checkMesh -allGeometry -allTopology | tee cfd/aero_run1/log.checkMesh
```

Consult [mesh-and-convergence.md](./references/mesh-and-convergence.md). **Do not run the solver until `checkMesh` reports `Mesh OK`**, zero negative-volume cells, max non-orthogonality `< 70°` (ideally `< 65°`), and max skewness `< 4`.

## Step 5: Solve & Monitor

Run steady or transient solvers (single-core for quick tests, or parallel with `decomposePar` + `mpirun -np <N> <solver> -parallel` + `reconstructPar`):

```bash
$EXEC potentialFoam -writephi   # optional clean initial guess
$EXEC foamRun | tee cfd/aero_run1/log.foamRun   # Foundation v11-v14 (or `simpleFoam` for OpenCFD)
```

- Start with **first-order upwind** (`bounded Gauss upwind`) for 100–200 iterations if a complex geometry is unstable, then switch to **second-order** (`linearUpwind`) for final accuracy.
- For transient (`pimpleFoam`, `interFoam`), enforce `adjustTimeStep yes` and `maxCo <= 0.5` (and `maxAlphaCo <= 0.5` for VOF).

## Step 6: Post-Process, Plot & Inspect Visually (Mandatory)

Generate residual and integral monitor PNG plots and visually inspect them using your image-reading tool (e.g., `Read` / `read_file`):

```bash
uv run scripts/plot_cfd.py \
  --case cfd/aero_run1 \
  --log cfd/aero_run1/log.simpleFoam \
  --out-dir cfd/plots
```

1. **Visually inspect `cfd/plots/residuals.png` and `cfd/plots/monitors.png` (using your image-reading tool).**
2. Confirm:
   - Residuals dropped `>= 3–4` orders of magnitude (or plateaued at `< 1e-4` with steady monitors).
   - Integral quantities ($C_d$, $C_l$, $\Delta P$, $T_{\max}$, torque) have stabilized (variation `< 1%` over the final 10–20% of iterations).
   - Net mass imbalance (`inlet + outlet` flux) is `< 0.5%`.
3. Optionally export VTK (`foamToVTK -latestTime`) for 3D slice/contour inspection in ParaView or Python (`pyvista`), and compare final metrics directly against `DESIGN_SPEC.md`.
