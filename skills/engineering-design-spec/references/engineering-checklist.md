# First-Principles Engineering Sizing Checklist

Run fast order-of-magnitude checks during specification to catch impossible geometry *before* spending time modeling or meshing.

## 1. Structural & Stiffness Sanity Checks
- **Cantilever bending stress:** $\sigma = \frac{M c}{I} = \frac{6 F L}{b h^2}$ (rectangular section width $b$, height $h$). Check $\sigma \le \sigma_y / \text{FoS}$.
- **Cantilever tip deflection:** $\delta = \frac{F L^3}{3 E I}$ where $I = \frac{b h^3}{12}$. Note $h^3$ dominance — increasing rib depth beats thickening width.
- **Typical baseline material properties:**
  - PLA (FDM, XY / Z): $\sigma_y \approx 45 / 20\text{ MPa}$, $E \approx 2.8\text{ GPa}$, $T_{\text{max}} \approx 50^\circ\text{C}$
  - PETG (FDM, XY / Z): $\sigma_y \approx 40 / 22\text{ MPa}$, $E \approx 2.0\text{ GPa}$, $T_{\text{max}} \approx 70^\circ\text{C}$
  - ABS/ASA (FDM, XY / Z): $\sigma_y \approx 35 / 18\text{ MPa}$, $E \approx 2.1\text{ GPa}$, $T_{\text{max}} \approx 90^\circ\text{C}$
  - 6061-T6 Aluminum: $\sigma_y \approx 275\text{ MPa}$, $E \approx 69\text{ GPa}$, $\rho = 2700\text{ kg/m}^3$, $k = 167\text{ W/(m}\cdot\text{K)}$
  - 304 Stainless Steel: $\sigma_y \approx 215\text{ MPa}$, $E \approx 193\text{ GPa}$, $\rho = 8000\text{ kg/m}^3$
- **FDM anisotropy rule:** Always check Z-layer tensile loads against the weaker interlayer strength ($\sim 40\text{–}55\%$ of XY) or reorient the part/add gussets or through-bolts.

## 2. Fluid Mechanics & CFD Regime Checks (SI Units)
- **Air at 20 °C (1 atm):** $\rho = 1.204\text{ kg/m}^3$, $\mu = 1.825 \times 10^{-5}\text{ Pa}\cdot\text{s}$, $\nu = 1.516 \times 10^{-5}\text{ m}^2/\text{s}$, $c_p = 1007\text{ J/(kg}\cdot\text{K)}$, $k = 0.0257\text{ W/(m}\cdot\text{K)}$.
- **Water at 20 °C:** $\rho = 998.2\text{ kg/m}^3$, $\mu = 1.002 \times 10^{-3}\text{ Pa}\cdot\text{s}$, $\nu = 1.004 \times 10^{-6}\text{ m}^2/\text{s}$, $c_p = 4184\text{ J/(kg}\cdot\text{K)}$.
- **Hydraulic diameter:** $D_h = \frac{4 A}{P}$ (for a rectangle $a \times b$, $D_h = \frac{2ab}{a+b}$).
- **Reynolds number:** $Re = \frac{U L}{\nu}$.
  - Internal pipe/duct: laminar if $Re < 2300$, transitional $2300\text{–}4000$, turbulent if $Re > 4000$.
  - External bluff body / plate: laminar boundary layer if $Re < 5 \times 10^5$ (bluff bodies shed wakes much earlier, $Re > 100$).
- **Mach number compressibility check:** $Ma = U / c$ ($c_{\text{air},20^\circ\text{C}} \approx 343\text{ m/s}$). If $Ma < 0.3$ ($U < 100\text{ m/s}$ in air) and $\Delta T$ is small, incompressible solvers apply cleanly; above $Ma = 0.3$ or large $\Delta T / T > 0.1$, use compressible/buoyant solvers.
- **Dynamic pressure & rough $\Delta P$ check:** $q = \frac{1}{2} \rho U^2$. Sharp 90° bend loss $K \approx 1.1$, smooth bend ($R/D \ge 1.5$) $K \approx 0.25$, sudden expansion $K = (1 - A_1/A_2)^2$.

## 3. Thermal Sanity Checks
- **Convective cooling estimate:** $Q = h A \Delta T$.
  - Natural convection in air: $h \approx 5\text{–}10\text{ W/(m}^2\cdot\text{K)}$
  - Forced air (moderate fan): $h \approx 25\text{–}80\text{ W/(m}^2\cdot\text{K)}$
  - Forced water: $h \approx 500\text{–}5000\text{ W/(m}^2\cdot\text{K)}$
- **Airflow temperature rise:** $\Delta T_{\text{air}} = \frac{Q}{\dot{m} c_p} = \frac{Q}{\rho \dot{V} c_p}$. (Rule of thumb at sea level: $\dot{V}_{\text{CFM}} \approx 1.76 \times Q_{\text{W}} / \Delta T_{^\circ\text{C}}$.)
- **Natural vs forced convection check:** Richardson number $Ri = \frac{Gr}{Re^2}$. If $Ri \ll 0.1$, forced convection dominates (buoyancy negligible); if $Ri \gg 10$, natural convection dominates; in between, mixed convection requires gravity + buoyancy (`buoyantSimpleFoam` / `chtMultiRegionFoam`).

## 4. Common Design Traps to Surface Early
- Unspecified assembly order or tool clearance (hex key/socket swing radius).
- Missing cable/connector bend radius inside electronics enclosures.
- Fan intake/exhaust area smaller than fan sweep area (chokes airflow and spikes $\Delta P$).
- Confusing CAD `mm` with CFD `m` (always verify $Re$ and domain dimensions in SI!).
