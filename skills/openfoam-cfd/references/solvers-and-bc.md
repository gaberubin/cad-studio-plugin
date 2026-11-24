# OpenFOAM Solvers, Turbulence & Boundary Conditions

## 1. Solver Selection Matrix (OpenCFD v23xx/v24xx vs Foundation v11/v12)

| Analysis Type | OpenCFD (`v2312` / `v2406` / `v2412`) | Foundation (`v11` / `v12`) | Key Notes |
| :--- | :--- | :--- | :--- |
| **External Aero (Steady)** | `simpleFoam` | `foamRun -solver incompressibleFluid` | Default for $Ma < 0.3$ drag/lift sweeps (`kOmegaSST`) |
| **External Aero (Unsteady / Wake)** | `pimpleFoam` | `foamRun -solver incompressibleFluid` (transient) | Bluff bodies, vortex shedding, DES/LES (`maxCo < 1`) |
| **Internal Flow (Steady)** | `simpleFoam` | `foamRun -solver incompressibleFluid` | Ducts, nozzles, valves, manifolds; kinematic `p` (`m²/s²`) |
| **Thermal / Buoyant Single-Region** | `buoyantSimpleFoam` / `buoyantBoussinesqSimpleFoam` | `foamRun -solver fluid` | Forced/natural convection in enclosures & air channels |
| **Conjugate Heat Transfer (Solid + Fluid)** | `chtMultiRegionSimpleFoam` / `chtMultiRegionFoam` | `foamRun -solver multiRegion` | Heatsink conduction + airflow coupled across `solid/fluid` |
| **Multiphase Free-Surface (VOF)** | `interFoam` | `foamRun -solver incompressibleVoF` | Water/air tanks, spillways, sloshing (`alpha.water`, `maxAlphaCo <= 0.5`) |
| **Rotating Machinery (Steady MRF)** | `simpleFoam` + `constant/MRFProperties` | `foamRun -solver incompressibleFluid` + MRF | Fans, pumps, impellers; steady frozen-rotor approximation |
| **Rotating Machinery (Transient AMI)** | `pimpleFoam` + `dynamicMeshDict` (`cyclicAMI`) | `foamRun -solver incompressibleFluid` + `mover` | Time-accurate blade-pass interactions |

**Kinematic vs Static Pressure Trap:**
- Incompressible solvers (`simpleFoam`, `pimpleFoam`) solve for **kinematic pressure** $p/\rho$ in units `[0 2 -2 0 0 0 0]` ($\text{m}^2/\text{s}^2$). Multiply by $\rho$ to report Pascals ($\Delta P = \rho \cdot \Delta(p/\rho)$)!
- Buoyant/compressible/VOF solvers (`buoyantSimpleFoam`, `interFoam`, `chtMultiRegionFoam`) solve for **true pressure** `p_rgh` in Pascals `[1 -1 -2 0 0 0 0]` ($\text{Pa}$).

---

## 2. Turbulence Modeling & Inlet Values

- **Default model:** `kOmegaSST` — best general-purpose RANS model for adverse pressure gradients, flow separation, external aerodynamics, and internal bends.
- **Laminar regime:** Use `simulationType laminar;` when internal $Re < 2300$ or microfluidic/creeping flow.
- **Inlet turbulence formulas** (for freestream/inlet velocity $U$, intensity $I$, length scale $\ell$):
  - Turbulence intensity:
    - Low-turbulence wind tunnel: $I \approx 0.01$ (1%)
    - Internal duct/pipe: $I \approx 0.16 \cdot Re_{D_h}^{-1/8}$ (typically `3–5%`)
  - Turbulent length scale: $\ell \approx 0.07 D_h$ (internal) or $0.05\text{–}0.10 L_{\text{char}}$ (external).
  - Kinetic energy: $k = \frac{3}{2} (U I)^2$
  - Specific dissipation rate: $\omega = \frac{\sqrt{k}}{C_\mu^{1/4} \ell}$ where $C_\mu = 0.09$ ($C_\mu^{1/4} \approx 0.5477$).
  - Dissipation rate (if `kEpsilon`): $\varepsilon = \frac{C_\mu^{3/4} k^{3/2}}{\ell}$.

---

## 3. Wall Treatment & $y^+$ Rules

- **Wall-function mesh (recommended default for CAD engineering runs):** Target $30 \le y^+ \le 150$. Use:
  - `nut`: `nutkWallFunction` (or `nutUSpaldingWallFunction` for broad $y^+$ tolerance)
  - `k`: `kqRWallFunction`
  - `omega`: `omegaWallFunction`
- **Wall-resolved mesh (high-accuracy aero / heat transfer):** Target $y^+ \le 1$ with 10–20 prism layers (`expansionRatio 1.2`). `omegaWallFunction` in OpenFOAM blends smoothly down to $y^+ < 1$ when paired with `kLowReWallFunction` and `nutLowReWallFunction` / `nutUSpaldingWallFunction`.
- **Quick first-cell estimate** (flat plate correlation):
  - $C_f \approx [2 \log_{10}(Re) - 0.65]^{-2.3}$
  - $u_\tau = U \sqrt{C_f / 2}$, first cell **center** $y_1 = \frac{y^+ \nu}{u_\tau}$, first prism layer **thickness** $\Delta y_1 = 2 y_1$.

---

## 4. Standard Boundary Condition Cheatsheet

| Patch Role | `U` | `p` (or `p_rgh`) | `k` / `omega` | `T` (Thermal) |
| :--- | :--- | :--- | :--- | :--- |
| **Velocity Inlet** | `fixedValue` `(U 0 0)` | `zeroGradient` | `fixedValue` (computed $k, \omega$) | `fixedValue` ($T_{\text{in}}$) |
| **Pressure Outlet** | `inletOutlet` (`inletValue (0 0 0)`) | `fixedValue 0` (or `p_rgh = 0`) | `inletOutlet` | `inletOutlet` |
| **No-Slip Wall** | `noSlip` | `zeroGradient` (`fixedFluxPressure` for `p_rgh`) | `kqRWallFunction` / `omegaWallFunction` | `zeroGradient` (adiabatic), `fixedValue`, or `externalWallHeatFluxTemperature` |
| **Farfield / Slip Wall** | `slip` (or `symmetryPlane`) | `zeroGradient` | `zeroGradient` | `zeroGradient` |
| **Freestream (Aero)** | `freestreamVelocity` | `freestreamPressure` | `freestream` | `freestream` |
