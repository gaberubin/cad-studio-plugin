# Hierarchical & Vertical-Slice Patterns for CAD & CFD Projects

Never model an entire complex system horizontally ("detail all 20 parts -> assemble -> test -> discover coupled conflicts"). Map components and couplings first in `PROJECT_MAP.md`, resolve system frontiers, then execute vertical tracer-bullet slices with logged trials.

---

## Pattern 0: Multi-Subsystem Assembly (e.g., Single-Cylinder Combustion Engine)
- **Why you can't skip `PROJECT_MAP.md`:** Bore, stroke, compression ratio, RPM, and cooling architecture couple *every* subsystem (`block`, `cranktrain`, `valvetrain`, `head`, `intake_exhaust`, `cooling`).
- **Hierarchical flow:**
  1. **Project Map & System Frontier (`PROJECT_MAP.md`):** Decompose into subsystems (`components/block/`, `components/cranktrain/`, `components/head/`, `components/intake_exhaust/`), map coupling matrix (`bore_d`, `stroke`, `deck_height`, `stud_pitch`, `port_d`), grill system-level unknowns (displacement, 2-stroke vs 4-stroke, air vs liquid cooling, manufacturing process -> lock in `adrs/ADR-001`).
  2. **System Tracer Bullet (`TRIAL-001`):** Master kinematic skeleton & space-claim envelopes for Block + Crank + Conrod + Piston + Head in SolidCraft (`solidcraft-mechanisms`) — verify TDC/BDC clearance, swept volume, and zero conrod-to-skirt collision *before* detailing fins, bolt patterns, or ports!
  3. **Parallel Component Tracks (Once Couplings Lock):**
     - `components/intake_exhaust/`: `DESIGN_SPEC.md` -> S1 clean fluid port STL -> OpenFOAM `TRIAL-001` baseline flow coefficient & $\Delta P$ -> `TRIAL-002` port radius optimization (`Promoted` to `v0.2`) -> shell physical casting/machined manifold.
     - `components/block/` + `components/head/`: `DESIGN_SPEC.md` -> S1 deck + bore + stud pattern -> S2 cooling fins/jacket + OpenFOAM thermal convection trial -> S3 final machining features & 2D drawings.
     - `components/cranktrain/`: `DESIGN_SPEC.md` -> S1 crank/pin/conrod geometry + mass/balance check -> S2 bearing seats, oil passages, fillets.
  4. **System Integration Trials (`trials/TRIAL-NNN`):** Full assembly interference check, tolerance stack-up, weight budget, coupled thermal/flow verification, and `[HITL]` milestone reviews.

---

## Pattern 1: Electronics Enclosure + PCB Assembly
- **Vertical slices (after `PROJECT_MAP.md` locks PCB dimensions, connector planes, and cooling):**
  1. **`S1 [AFK]` Tracer Bullet — Envelope & PCB Keep-Out:** Parametric outer box + shell + PCB keep-out body; verify bbox, wall thickness, `check_parameters`, STEP/3MF export, and 4-view render.
  2. **`S2 [AFK]` Mounting Standoffs & Fastener Bosses:** Add parametric M3 standoffs / heat-set bosses; verify `body_topology` cylinder coordinates match PCB hole pitch to `±0.05 mm` + section render.
  3. **`S3 [AFK]` I/O Cutouts & Thermal Vents:** Add USB-C/header/vent cutouts with DFM clearances; optional OpenFOAM thermal trial (`TRIAL-001`) to verify max PCB temp.
  4. **`S4 [AFK]` Split Lid & Snap-Fit / Screw Closure:** Model mating lip + lid with FDM clearance (`+0.25 mm`); verify zero interference in section view.
  5. **`S5 [HITL]` Interactive 3D & Test-Fit Review:** Deliver interactive 3D HTML preview + fit-test coupon STL for user sign-off (`TRIAL-002` print-fit).
  6. **`S6 [AFK]` Fillets, Chamfers & Release Pack:** Add final ergonomic fillets, run full parametric sweep, tag `v1.0`, export STEP + 3MF + 2D drawing (`drawing.check`).

---

## Pattern 2: Aerodynamic / Internal Duct + OpenFOAM CFD
- **Vertical slices:**
  1. **`S1 [AFK]` Tracer Bullet — Baseline Fluid Path & Coarse CFD (`TRIAL-001`):** Clean parametric internal fluid volume (zero cosmetic ribs/flanges!), watertight binary STL, SI-scaled OpenFOAM case, pass `checkMesh`, run coarse solve -> establish baseline $\Delta P$ & residual/monitor plots.
  2. **`S2 [HITL]` Baseline Flow Review:** Review $\Delta P$, flow separation, and convergence plots with user; update `PROJECT_MAP.md` unknowns if target is tight.
  3. **`S3 [AFK]` Parametric Flow Optimization (`TRIAL-002`, `TRIAL-003`):** Sweep turn radius / diffuser angle / vanes until `DESIGN_SPEC.md` target passes on a refined mesh; promote winning trial to `v0.2`.
  4. **`S4 [AFK]` Physical Wall, Flanges & Mounting Hardware:** Shell validated fluid path into physical manufacturable duct; verify CAD DFM + parametric checks.
  5. **`S5 [AFK]` Final Validation & Release (`v1.0`):** Confirm internal fluid cavity unchanged, export `.sc`/`.py` + `.step` + `.3mf` + 2D drawing + final CFD plots.

---

## Pattern 3: 2D Laser Cutting / Sheet Metal Fabrication
- **Vertical slices:**
  1. **`S1 [AFK]` Tracer Bullet — Core Structural Profile & DXF Pipeline:** Parametric primary plate with master mounting pattern; verify closed contours, kerf offset, DXF/SVG export, and 2D render.
  2. **`S2 [AFK]` Tab-and-Slot / Bend Interfaces:** Interlocking tabs or sheet-metal flanges with bend relief; verify 3D folded assembly clearance + flat-pattern DXF.
  3. **`S3 [HITL]` Nesting & Shop Review (`TRIAL-001` test coupon):** Confirm sheet size, kerf spec, and bend radii.
  4. **`S4 [AFK]` Final Cut Sheet & Manufacturing Pack (`v1.0`):** Export single-layer cut DXF/SVG + reference assembly STEP + inspection renders.
